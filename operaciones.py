from datetime import date, datetime, time, timedelta
from decimal import Decimal
from catalogos import catalogos


def exigir(condicion, mensaje="Operación no disponible. Revise el estado y los datos."):
    if not condicion:
        raise ValueError(mensaje)


def en_jornada(q, medico, fecha, hora, minutos):
    # El intervalo completo debe caber dentro de una jornada vigente.
    jornadas = q(
        """
        SELECT hora_inicio, hora_fin
        FROM horario
        WHERE id_medico = %s AND dia_semana = %s
          AND fecha_inicio_vigencia <= %s
          AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= %s)
    """,
        (medico, fecha.isoweekday(), fecha, fecha),
    )
    inicio = datetime.combine(fecha, hora)
    if minutos > (datetime.max - inicio).total_seconds() / 60:
        return False
    fin = inicio + timedelta(minutes=minutos)
    for j in jornadas:
        entrada = datetime.combine(fecha, j["hora_inicio"])
        salida = datetime.combine(fecha, j["hora_fin"])
        if entrada <= inicio < fin <= salida:
            return True
    return False


def disponible(q, medico, paciente, f):
    fecha = date.fromisoformat(f["fecha"])
    hora = time.fromisoformat(f["hora"])
    minutos = int(f["minutos"])
    if not 1 <= minutos <= 1440 or not en_jornada(q, medico, fecha, hora, minutos):
        return False
    citas = q(
        """
        SELECT hora_consulta, duracion_minutos FROM consulta
        WHERE fecha_consulta = %s AND estado_consulta <> 'cancelada'
          AND (id_medico = %s OR id_paciente = %s)
    """,
        (fecha, medico, paciente),
    )
    inicio = datetime.combine(fecha, hora)
    fin = inicio + timedelta(minutes=minutos)
    for cita in citas:
        desde = datetime.combine(fecha, cita["hora_consulta"])
        hasta = desde + timedelta(minutes=cita["duracion_minutos"])
        if inicio < hasta and desde < fin:
            return False
    return True


def calcular_factura(q, factura):
    # Sumamos aparte para evitar repetir un cargo por cada pago.
    cargos = q(
        """SELECT SUM(cantidad * precio_cobrado) AS suma
                FROM cargo_adicional WHERE id_consulta = %s""",
        (factura["id_consulta"],),
    )
    pagos = q(
        """SELECT SUM(monto_pagado) AS suma
               FROM pago WHERE numero_factura = %s""",
        (factura["numero_factura"],),
    )
    factura["adicionales"] = cargos[0]["suma"] or Decimal("0")
    factura["total"] = (
        factura["valor_consulta"] - factura["descuento"] + factura["adicionales"]
    )
    factura["abonos"] = pagos[0]["suma"] or Decimal("0")
    factura["saldo"] = factura["total"] - factura["abonos"]
    return factura


def administrar(q, mod, f):
    accion = f["accion"]
    if mod in catalogos:
        campos, _, crear, editar, borrar = catalogos[mod]
        if accion == "borrar":
            q(borrar, (f["id"],))
        else:
            valores = [f[k].strip() or None for k in campos.split()]
            if f.get("id"):
                q(editar, valores + [f["id"]])
            else:
                q(crear, valores)
    elif mod == "beneficios":
        if accion == "borrar":
            q(
                "DELETE FROM beneficio_convenio WHERE id_convenio=%s AND beneficio=%s",
                (f["convenio"], f["beneficio"]),
            )
        else:
            q(
                "INSERT INTO beneficio_convenio VALUES(%s,%s)",
                (f["convenio"], f["beneficio"].strip()),
            )
    elif mod == "horarios":
        m, d, h, v = [f[k] for k in ("medico", "dia", "hora", "desde")]
        q("SELECT id_medico FROM medico WHERE id_medico = %s FOR UPDATE", (m,))
        if accion == "cerrar":
            exigir(
                q(
                    """UPDATE horario SET fecha_fin_vigencia=%s WHERE id_medico=%s AND dia_semana=%s
            AND hora_inicio=%s AND fecha_inicio_vigencia=%s AND %s::date>=current_date
            AND fecha_fin_vigencia IS NULL RETURNING 1""",
                    (f["hasta"], m, d, h, v, f["hasta"]),
                )
            )
        elif accion == "borrar":
            exigir(
                q(
                    """DELETE FROM horario WHERE id_medico=%s AND dia_semana=%s AND hora_inicio=%s
            AND fecha_inicio_vigencia=%s AND fecha_inicio_vigencia>=current_date RETURNING 1""",
                    (m, d, h, v),
                )
            )
        else:
            exigir(
                not q(
                    """SELECT 1 FROM horario WHERE id_medico=%s AND dia_semana=%s
            AND hora_inicio<%s AND hora_fin>%s AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia>=%s)
            AND (%s::date IS NULL OR fecha_inicio_vigencia<=%s)""",
                    (
                        m,
                        d,
                        f["fin"],
                        h,
                        v,
                        f.get("hasta") or None,
                        f.get("hasta") or None,
                    ),
                ),
                "El horario se cruza con otro vigente.",
            )
            q(
                "INSERT INTO horario VALUES(%s,%s,%s,%s,%s,%s)",
                (m, d, h, v, f["fin"], f.get("hasta") or None),
            )
        citas = q(
            """SELECT fecha_consulta, hora_consulta, duracion_minutos
                   FROM consulta WHERE id_medico = %s AND estado_consulta <> 'cancelada'""",
            (m,),
        )
        for cita in citas:
            exigir(
                en_jornada(
                    q,
                    m,
                    cita["fecha_consulta"],
                    cita["hora_consulta"],
                    cita["duracion_minutos"],
                ),
                "El cambio dejaría consultas fuera del horario.",
            )
    else:
        raise ValueError("Módulo desconocido.")


def paciente(q, f):
    k = f.get("id")
    if f["accion"] == "borrar":
        q("DELETE FROM paciente WHERE id_paciente=%s", (k,))
        return
    valores = [
        f[x].strip() or None
        for x in (
            "documento",
            "nombre",
            "apellidos",
            "nacimiento",
            "direccion",
            "correo",
        )
    ]
    if k:
        exigir(
            q(
                """UPDATE paciente SET identificacion_paciente=%s,nombre=%s,apellidos=%s,
        fecha_nacimiento=%s,direccion_paciente=%s,correo_paciente=%s WHERE id_paciente=%s RETURNING 1""",
                valores + [k],
            )
        )
        q("DELETE FROM particular WHERE id_paciente=%s", (k,))
        q("DELETE FROM afiliado WHERE id_paciente=%s", (k,))
        q("DELETE FROM paciente_convenio WHERE id_paciente=%s", (k,))
        q("DELETE FROM telefono_paciente WHERE id_paciente=%s", (k,))
    else:
        k = q(
            """INSERT INTO paciente(identificacion_paciente,nombre,apellidos,fecha_nacimiento,
        direccion_paciente,correo_paciente) VALUES(%s,%s,%s,%s,%s,%s) RETURNING id_paciente""",
            valores,
        )[0]["id_paciente"]
    for t in set(f.get("telefonos", "").replace(" ", "").split(",")):
        if t:
            q("INSERT INTO telefono_paciente VALUES(%s,%s)", (k, t))
    exigir(
        f["categoria"] in ("Particular", "Afiliado", "Convenio"), "Categoría inválida."
    )
    if f["categoria"] == "Particular":
        q(
            "INSERT INTO particular VALUES(%s,%s,%s)",
            (k, f.get("medio") or None, f.get("notas") or None),
        )
    elif f["categoria"] == "Afiliado":
        q(
            "INSERT INTO afiliado VALUES(%s,%s,%s,%s)",
            (k, f.get("aseguradora") or None, f["regimen"], f["afiliacion"]),
        )
    else:
        q(
            "INSERT INTO paciente_convenio VALUES(%s,%s,%s,%s)",
            (k, f.get("convenio") or None, f["codigo"], f.get("cargo") or None),
        )


def recepcion(q, mod, f):
    accion = f["accion"]
    k = f.get("id")
    if mod == "pacientes":
        return paciente(q, f)
    if mod == "agenda" and accion in ("cita", "turno"):
        hoy = q("SELECT CURRENT_DATE AS hoy")[0]["hoy"]
        fecha = date.fromisoformat(f["fecha"])
        exigir(fecha >= hoy and (accion == "cita" or fecha == hoy), "Revise la fecha.")
        # Esperar si otra sesión está reservando para el mismo paciente o médico.
        personas = q(
            """SELECT id_paciente FROM paciente
                      WHERE identificacion_paciente = %s FOR UPDATE""",
            (f["documento"],),
        )
        exigir(personas, "Paciente inexistente.")
        persona = personas[0]["id_paciente"]
        medico = f["medico"]
        exigir(
            q("SELECT id_medico FROM medico WHERE id_medico = %s FOR UPDATE", (medico,))
        )
        exigir(disponible(q, medico, persona, f), "Horario ocupado o fuera de jornada.")
        estado = "programada" if accion == "cita" else "en curso"
        q(
            """INSERT INTO consulta
            (id_paciente, id_medico, id_tipo_consulta, fecha_consulta,
             hora_consulta, duracion_minutos, modalidad_consulta, estado_consulta)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                persona,
                medico,
                f["tipo"],
                fecha,
                f["hora"],
                f["minutos"],
                accion,
                estado,
            ),
        )
    elif mod == "atenciones" and accion in ("cancelar", "llegada"):
        exigir(
            q(
                """UPDATE consulta SET estado_consulta=%s WHERE id_consulta=%s
        AND estado_consulta='programada' AND (%s='cancelar' OR fecha_consulta=current_date)
        RETURNING 1""",
                ("cancelada" if accion == "cancelar" else "en curso", k, accion),
            ),
            "Verifique que la cita esté programada y que la llegada sea hoy.",
        )
    elif mod == "atenciones":
        exigir(
            q(
                "SELECT 1 FROM consulta WHERE id_consulta=%s AND estado_consulta='en curso' FOR UPDATE",
                (k,),
            )
        )
        if accion == "cargo":
            q(
                """INSERT INTO cargo_adicional(id_consulta,id_servicio_ad,cantidad,precio_cobrado)
            SELECT %s,id_servicio_ad,%s,precio FROM servicio_adicional WHERE id_servicio_ad=%s""",
                (k, f["cantidad"], f["servicio"]),
            )
        elif accion == "retirar":
            q(
                "DELETE FROM cargo_adicional WHERE id_consulta=%s AND id_cargo=%s",
                (k, f["cargo"]),
            )
        elif accion == "finalizar":
            datos = q(
                """SELECT c.id_paciente, t.precio_vigente
                       FROM consulta c JOIN tipo_consulta t
                       ON c.id_tipo_consulta = t.id_tipo_consulta
                       WHERE c.id_consulta = %s""",
                (k,),
            )[0]
            precio = datos["precio_vigente"]
            exigir(precio is not None, "Falta definir la tarifa.")
            convenio = q(
                """SELECT porcentaje_descuento FROM convenio
                       JOIN paciente_convenio USING (id_convenio)
                       WHERE id_paciente = %s""",
                (datos["id_paciente"],),
            )
            porcentaje = (convenio[0]["porcentaje_descuento"] or 0) if convenio else 0
            descuento = (precio * porcentaje / 100).quantize(
                Decimal("0.01"), rounding="ROUND_HALF_UP"
            )
            factura = q(
                """INSERT INTO factura
                      (id_consulta,valor_consulta,descuento,estado_factura)
                      VALUES (%s,%s,%s,'pendiente') RETURNING *""",
                (k, precio, descuento),
            )[0]
            q(
                "UPDATE consulta SET estado_consulta='finalizada' WHERE id_consulta=%s",
                (k,),
            )
            if calcular_factura(q, factura)["saldo"] == 0:
                q(
                    "UPDATE factura SET estado_factura='pagada' WHERE id_consulta=%s",
                    (k,),
                )
        else:
            raise ValueError("Acción inválida.")
    elif mod == "facturas" and accion == "abonar":
        facturas = q("SELECT * FROM factura WHERE numero_factura = %s FOR UPDATE", (k,))
        exigir(facturas)
        saldo = calcular_factura(q, facturas[0])["saldo"]
        importe = Decimal(f["monto"])
        exigir(
            importe.is_finite()
            and 0 < importe <= saldo
            and importe == importe.quantize(Decimal(".01")),
            "Revise el saldo y los decimales del importe.",
        )
        pago = q(
            """INSERT INTO pago(numero_factura,monto_pagado,metodo_pago)
        VALUES(%s,%s,%s) RETURNING id_pago""",
            (k, importe, f["medio"]),
        )[0]["id_pago"]
        resto = importe
        for r in q(
            """SELECT a.id_cargo,cantidad*precio_cobrado-coalesce(sum(monto_aplicado),0) deuda
        FROM factura JOIN cargo_adicional a USING(id_consulta) LEFT JOIN cubre USING(id_cargo)
        WHERE numero_factura=%s GROUP BY a.id_cargo ORDER BY fecha_hora_cargo,a.id_cargo""",
            (k,),
        ):
            parte = min(resto, r["deuda"])
            if parte > 0:
                q("INSERT INTO cubre VALUES(%s,%s,%s)", (pago, r["id_cargo"], parte))
                resto -= parte
        if saldo == importe:
            q(
                "UPDATE factura SET estado_factura='pagada' WHERE numero_factura=%s",
                (k,),
            )
    else:
        raise ValueError("Acción inválida.")
