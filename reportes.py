from datetime import date, datetime, timedelta
from decimal import Decimal


def porcentaje(parte, total):
    if total == 0:
        return None  # El informe muestra un guion cuando no hay base de cálculo.
    return round(Decimal(100) * parte / total, 2)


def informe(q, tipo, f, hoy):
    inicio = date.fromisoformat(f.get("inicio") or str(hoy.replace(day=1)))
    fin = date.fromisoformat(f.get("fin") or str(hoy))
    if inicio > fin:
        raise ValueError("Revise el orden del periodo.")

    if tipo == "Oferta":
        filtro = (f.get("texto") or "").lower()
        filas = q("""
            SELECT 'Servicio' AS categoria, nombre, descripcion, precio
            FROM servicio_adicional
            UNION ALL
            SELECT 'Especialidad', nombre_especialidad, NULL, NULL
            FROM especialidad
            ORDER BY categoria, nombre
        """)
        return [
            r
            for r in filas
            if filtro in r["nombre"].lower() or filtro in r["categoria"].lower()
        ]

    if tipo == "Citas":
        doc = (f.get("documento") or "").strip()
        paciente = q(
            "SELECT id_paciente FROM paciente WHERE identificacion_paciente = %s",
            (doc,),
        )
        if not paciente:
            raise ValueError("Ingrese el documento de un paciente registrado.")
        return q(
            """
            SELECT p.nombre || ' ' || p.apellidos AS paciente,
                   c.fecha_consulta AS fecha, c.hora_consulta AS hora,
                   m.nombre || ' ' || m.apellidos AS medico,
                   t.nombre_tipo AS tipo, c.estado_consulta AS estado
            FROM consulta c
            JOIN paciente p ON c.id_paciente = p.id_paciente
            JOIN medico m ON c.id_medico = m.id_medico
            JOIN tipo_consulta t ON c.id_tipo_consulta = t.id_tipo_consulta
            WHERE c.id_paciente = %s AND c.modalidad_consulta = 'cita'
            ORDER BY fecha, hora
        """,
            (paciente[0]["id_paciente"],),
        )

    if tipo == "Ingresos":
        mes = date.fromisoformat((f.get("mes") or str(hoy)[:7]) + "-01")
        if mes.year == 9999 and mes.month == 12:
            raise ValueError("Seleccione un mes anterior a diciembre de 9999.")
        siguiente = (mes + timedelta(days=32)).replace(day=1)
        # Se suma solo el dinero asignado a cada servicio.
        filas = q(
            """
            SELECT s.nombre AS servicio, SUM(c.monto_aplicado) AS recaudado
            FROM pago p
            JOIN cubre c ON p.id_pago = c.id_pago
            JOIN cargo_adicional a ON c.id_cargo = a.id_cargo
            JOIN servicio_adicional s ON a.id_servicio_ad = s.id_servicio_ad
            WHERE p.fecha_pago >= %s AND p.fecha_pago < %s
            GROUP BY s.nombre
            ORDER BY s.nombre
        """,
            (mes, siguiente),
        )
        total = sum(r["recaudado"] for r in filas)
        filas.append({"servicio": "TOTAL", "recaudado": total})
        return filas

    if tipo == "Demanda":
        return q(
            """
            SELECT s.nombre AS servicio, COUNT(*) AS solicitudes, SUM(a.cantidad) AS unidades
            FROM cargo_adicional a
            JOIN servicio_adicional s ON a.id_servicio_ad = s.id_servicio_ad
            WHERE DATE(a.fecha_hora_cargo) BETWEEN %s AND %s
            GROUP BY s.nombre
            ORDER BY solicitudes DESC, servicio
        """,
            (inicio, fin),
        )

    if tipo == "Cancelaciones":
        anio = int(f.get("anio") or hoy.year)
        if not 1 <= anio <= 9999:
            raise ValueError("El año debe estar entre 1 y 9999.")
        citas = q(
            """
            SELECT fecha_consulta, estado_consulta
            FROM consulta
            WHERE modalidad_consulta = 'cita' AND fecha_consulta BETWEEN %s AND %s
        """,
            (date(anio, 1, 1), date(anio, 12, 31)),
        )
        filas = []
        for mes in range(1, 13):
            reservas = [c for c in citas if c["fecha_consulta"].month == mes]
            canceladas = sum(1 for c in reservas if c["estado_consulta"] == "cancelada")
            filas.append(
                dict(
                    mes=mes,
                    programadas=len(reservas),
                    canceladas=canceladas,
                    porcentaje=porcentaje(canceladas, len(reservas)),
                )
            )
        return filas

    if tipo == "Ocupación":
        if (fin - inicio).days > 3660:
            raise ValueError("Seleccione hasta diez años.")
        medicos = q("SELECT id_medico, nombre, apellidos FROM medico ORDER BY nombre")
        horarios = q("SELECT * FROM horario")
        citas = q(
            """
            SELECT id_medico, SUM(duracion_minutos) AS minutos
            FROM consulta
            WHERE modalidad_consulta = 'cita' AND estado_consulta <> 'cancelada'
              AND fecha_consulta BETWEEN %s AND %s
            GROUP BY id_medico
        """,
            (inicio, fin),
        )
        ocupados = {c["id_medico"]: c["minutos"] for c in citas}
        capacidad = {m["id_medico"]: 0 for m in medicos}
        # Recorrer los días del periodo y sumar solo las jornadas vigentes.
        for i in range((fin - inicio).days + 1):
            dia = inicio + timedelta(days=i)
            for h in horarios:
                if dia.isoweekday() != h["dia_semana"]:
                    continue
                if dia < h["fecha_inicio_vigencia"]:
                    continue
                if h["fecha_fin_vigencia"] and dia > h["fecha_fin_vigencia"]:
                    continue
                entrada = datetime.combine(dia, h["hora_inicio"])
                salida = datetime.combine(dia, h["hora_fin"])
                capacidad[h["id_medico"]] += int(
                    (salida - entrada).total_seconds() / 60
                )
        filas = []
        for m in medicos:
            disponibles = capacidad[m["id_medico"]]
            usados = ocupados.get(m["id_medico"], 0)
            filas.append(
                dict(
                    medico=m["nombre"] + " " + m["apellidos"],
                    minutos_disponibles=disponibles,
                    minutos_reservados=usados,
                    porcentaje=porcentaje(usados, disponibles),
                )
            )
        filas.sort(
            key=lambda r: r["porcentaje"] if r["porcentaje"] is not None else -1,
            reverse=True,
        )
        return filas
