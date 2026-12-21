from inicio import inicio, fecha_larga
from operaciones import disponible, calcular_factura
import os, secrets
from decimal import Decimal, InvalidOperation
from contextlib import closing
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import (
    Flask,
    session,
    request,
    render_template,
    redirect,
    flash,
    abort,
    url_for,
)
from werkzeug.security import check_password_hash
from operaciones import administrar, recepcion, catalogos
from reportes import informe

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_SAMESITE="Lax",
)
menus = {
    "administracion": [*catalogos, "beneficios", "horarios"],
    "recepcion": ["pacientes", "cotizar", "agenda", "atenciones", "facturas"],
    "direccion": [
        "Oferta",
        "Citas",
        "Ingresos",
        "Demanda",
        "Cancelaciones",
        "Ocupación",
    ],
}


@app.template_filter("valor")
def valor(v):
    if v is None:
        return "—"
    if isinstance(v, Decimal):
        return format(v, ",.2f").translate(str.maketrans(",.", ".,"))
    return v


@app.route("/", defaults={"mod": ""}, methods=["GET", "POST"])
@app.route("/<mod>", methods=["GET", "POST"])
def pagina(mod):
    f = request.form
    a = request.args
    token = session.setdefault("csrf", secrets.token_hex(24))
    if request.method == "POST" and not secrets.compare_digest(
        f.get("csrf", ""), token
    ):
        abort(400)
    if mod == "salir" and request.method == "POST":
        session.clear()
        return redirect("/")
    try:
        with closing(psycopg2.connect(os.environ["DATABASE_URL"])) as db, db, db.cursor(
            cursor_factory=RealDictCursor
        ) as cur:

            def q(sql, args=None):
                cur.execute(sql, args)
                return cur.fetchall() if cur.description else []

            q("SET TIME ZONE 'America/Bogota'")
            hoy = q("SELECT current_date hoy")[0]["hoy"]
            if "perfil" not in session:
                if request.method == "POST":
                    u = q(
                        "SELECT * FROM usuario WHERE cuenta=%s AND activo",
                        (f.get("cuenta"),),
                    )
                    if u and check_password_hash(
                        u[0]["clave_hash"], f.get("clave", "")
                    ):
                        session.clear()
                        session.update(perfil=u[0]["perfil"], cuenta=u[0]["cuenta"])
                        return redirect("/")
                    flash("Credenciales inválidas.")
                return render_template("panel.html", token=token)
            rol = session["perfil"]
            if not q(
                "SELECT 1 FROM usuario WHERE cuenta=%s AND perfil=%s AND activo",
                (session["cuenta"], rol),
            ):
                session.clear()
                return redirect("/")
            menu = ["inicio"] + menus[rol]
            if not mod:
                return redirect(url_for("pagina", mod=menu[0]))
            if mod not in menu:
                abort(403)
            if request.method == "POST":
                if rol == "direccion" or mod == "inicio":
                    abort(403)
                (administrar if rol == "administracion" else recepcion)(q, mod, f)
                db.commit()
                flash("Cambios guardados.")
                if f.get("accion") == "finalizar":
                    return redirect("/facturas")
                if mod == "agenda":
                    return redirect("/atenciones")
                if mod == "pacientes" or mod in catalogos:
                    return redirect(request.path)
                return redirect(request.full_path)
            ctx = dict(
                token=token,
                menu=menu,
                mod=mod,
                hoy=hoy,
                a=a,
                filas=[],
                campos=[],
                op={},
                ed={},
            )
            ctx["fecha_actual"] = fecha_larga(hoy)
            if mod == "inicio":
                ctx.update(inicio(q, rol, hoy, a))
            elif rol == "direccion":
                try:
                    if mod != "Citas" or a.get("documento", "").strip():
                        ctx["filas"] = informe(q, mod, a, hoy)
                    else:
                        ctx["filas"] = None
                except ValueError as e:
                    ctx["filas"] = None
                    flash(str(e))
            else:
                cargar(q, ctx, mod, a, hoy)
            return render_template("panel.html", **ctx)
    except (psycopg2.Error, ValueError, InvalidOperation) as e:
        if isinstance(e, psycopg2.OperationalError):
            return "No hay conexión con PostgreSQL. Revise DATABASE_URL.", 503
        flash(
            str(e)
            if isinstance(e, ValueError)
            else {
                "23505": "Registro duplicado.",
                "23503": "Referencia inválida o registro con historial.",
                "23502": "Faltan datos obligatorios.",
            }.get(
                getattr(e, "pgcode", None),
                "Revise formatos, límites y campos obligatorios.",
            )
        )
        return redirect(request.path)


def cargar(q, c, mod, a, hoy):
    op = c["op"]
    for k, sql in {
        "especialidad": "SELECT id_especialidad,nombre_especialidad FROM especialidad ORDER BY 1",
        "medico": "SELECT id_medico,nombre||' '||apellidos FROM medico ORDER BY 1",
        "tipo": "SELECT id_tipo_consulta,nombre_tipo FROM tipo_consulta ORDER BY 1",
        "servicio": "SELECT id_servicio_ad,nombre FROM servicio_adicional ORDER BY 1",
        "convenio": "SELECT id_convenio,empresa FROM convenio ORDER BY 1",
        "aseguradora": "SELECT id_aseguradora,nombre FROM aseguradora ORDER BY 1",
    }.items():
        op[k] = [tuple(r.values()) for r in q(sql)]
    doc = a.get("documento", "").strip()
    if mod in catalogos:
        campos, sql, *_ = catalogos[mod]
        c["campos"] = campos.split()
        c["filas"] = q(sql)
        for fila in c["filas"]:
            vals = list(fila.values())
            if str(vals[0]) == a.get("id"):
                c["ed"] = dict(zip(["id"] + c["campos"], vals))
    elif mod == "beneficios":
        c["filas"] = q(
            "SELECT id_convenio,empresa,beneficio FROM beneficio_convenio JOIN convenio USING(id_convenio) ORDER BY 1"
        )
    elif mod == "horarios":
        c["filas"] = q(
            """SELECT id_medico,nombre,apellidos,dia_semana,hora_inicio,hora_fin,fecha_inicio_vigencia,fecha_fin_vigencia
        FROM horario JOIN medico USING(id_medico) WHERE %s IS NULL OR id_medico=%s ORDER BY 1,4,5""",
            (a.get("medico") or None,) * 2,
        )
    elif mod == "pacientes":
        op["categoria"] = [(s, s) for s in ["Particular", "Afiliado", "Convenio"]]
        c["filas"] = q(
            """SELECT p.id_paciente,identificacion_paciente documento,nombre,apellidos,fecha_nacimiento nacimiento,
        CASE WHEN pc.id_paciente IS NOT NULL THEN 'Convenio' WHEN af.id_paciente IS NOT NULL THEN 'Afiliado' ELSE 'Particular' END categoria,
        (SELECT string_agg(telefono,', ') FROM telefono_paciente t WHERE t.id_paciente=p.id_paciente) telefonos
        FROM paciente p LEFT JOIN paciente_convenio pc USING(id_paciente) LEFT JOIN afiliado af USING(id_paciente)
        WHERE %s='' OR identificacion_paciente=%s ORDER BY 1 DESC""",
            (doc, doc),
        )
        if a.get("id"):
            r = q(
                """SELECT id_paciente id,identificacion_paciente documento,nombre,apellidos,fecha_nacimiento nacimiento,
            direccion_paciente direccion,correo_paciente correo,metodo_pago_habitual medio,observaciones notas,
            id_convenio convenio,codigo_empresa codigo,cargo,id_aseguradora aseguradora,regimen,numero_afiliacion afiliacion,
            CASE WHEN id_convenio IS NOT NULL THEN 'Convenio' WHEN id_aseguradora IS NOT NULL THEN 'Afiliado' ELSE 'Particular' END categoria,
            (SELECT string_agg(telefono,',') FROM telefono_paciente t WHERE t.id_paciente=p.id_paciente) telefonos
            FROM paciente p LEFT JOIN particular USING(id_paciente) LEFT JOIN afiliado USING(id_paciente)
            LEFT JOIN paciente_convenio USING(id_paciente) WHERE id_paciente=%s""",
                (a["id"],),
            )
            if r:
                c["ed"] = r[0]
    elif mod == "cotizar":
        c["tarifas"] = q(
            "SELECT nombre_tipo,precio_vigente AS tarifa FROM tipo_consulta ORDER BY 1"
        )
        c["acuerdos"] = q(
            """SELECT empresa,coalesce(porcentaje_descuento::text,'Sin descuento registrado') porcentaje,
        string_agg(beneficio,', ') beneficios FROM convenio LEFT JOIN beneficio_convenio USING(id_convenio) GROUP BY convenio.id_convenio"""
        )
        if doc and a.get("tipo"):
            c["filas"] = q(
                """SELECT nombre,apellidos,nombre_tipo,precio_vigente tarifa,empresa,
            coalesce(porcentaje_descuento,0) porcentaje,precio_vigente-round(precio_vigente*coalesce(porcentaje_descuento,0)/100,2) total,
            (SELECT string_agg(beneficio,', ') FROM beneficio_convenio b WHERE b.id_convenio=cv.id_convenio) beneficios
            FROM paciente LEFT JOIN paciente_convenio USING(id_paciente) LEFT JOIN convenio cv USING(id_convenio)
            CROSS JOIN tipo_consulta WHERE identificacion_paciente=%s AND id_tipo_consulta=%s""",
                (doc, a["tipo"]),
            )
            if not c["filas"]:
                flash("Paciente inexistente.")
            elif c["filas"][0]["tarifa"] is None:
                flash("Tarifa sin definir.")
    elif mod == "agenda":
        # El botón Cita en Pacientes solo precarga el documento.
        c["buscar"] = bool(doc) and all(
            a.get(campo) for campo in ("fecha", "hora", "minutos", "especialidad", "tipo")
        )
        if not c["buscar"]:
            return
        c["documento_agenda"] = doc
        pacientes = q(
            "SELECT id_paciente FROM paciente WHERE identificacion_paciente=%s", (doc,)
        )
        if pacientes and a["fecha"] >= str(hoy):
            persona = pacientes[0]["id_paciente"]
            medicos = q(
                """SELECT id_medico,nombre,apellidos,nombre_especialidad
                        FROM medico JOIN especialidad USING(id_especialidad)
                        WHERE id_especialidad = %s""",
                (a["especialidad"],),
            )
            for medico in medicos:
                if disponible(q, medico["id_medico"], persona, a):
                    c["filas"].append(medico)
    elif mod == "atenciones":
        c["filas"] = q(
            """SELECT id_consulta,fecha_consulta fecha,hora_consulta hora,modalidad_consulta modalidad,
        fecha_hora_registro AS registro,
        identificacion_paciente documento,p.nombre||' '||p.apellidos paciente,m.nombre||' '||m.apellidos medico,
        nombre_tipo tipo,estado_consulta estado FROM consulta JOIN paciente p USING(id_paciente)
        JOIN medico m USING(id_medico) JOIN tipo_consulta USING(id_tipo_consulta)
        WHERE (%s='' OR identificacion_paciente=%s) AND (%s IS NULL OR fecha_consulta=%s)
        AND (%s = '' OR modalidad_consulta = %s)
        ORDER BY fecha_consulta DESC,hora_consulta,fecha_hora_registro,id_consulta""",
            (doc, doc, a.get("fecha") or None, a.get("fecha") or None,
             a.get("modalidad", ""), a.get("modalidad", "")),
        )
    elif mod == "facturas":
        facturas = q(
            """SELECT numero_factura,id_consulta,identificacion_paciente AS documento,
                    nombre || ' ' || apellidos AS paciente,
                    fecha_emision::date AS fecha,valor_consulta,descuento,estado_factura
                    FROM factura JOIN consulta USING(id_consulta)
                    JOIN paciente USING(id_paciente)
                    WHERE %s = '' OR identificacion_paciente = %s
                    ORDER BY numero_factura DESC""",
            (doc, doc),
        )
        for factura in facturas:
            calcular_factura(q, factura)
            factura["estado"] = factura.pop("estado_factura")
            if not a.get("deuda") or factura["saldo"] > 0:
                c["filas"].append(factura)
    if mod == "atenciones" and a.get("consulta"):
        c["filas"] = [r for r in c["filas"] if str(r["id_consulta"]) == a["consulta"]]
    if mod in ("facturas", "atenciones"):
        c["detalles"] = {}
        for r in c["filas"]:
            c["detalles"][r["id_consulta"]] = q(
                """SELECT id_cargo,nombre,fecha_hora_cargo,cantidad,precio_cobrado,
             cantidad*precio_cobrado subtotal FROM cargo_adicional JOIN servicio_adicional USING(id_servicio_ad)
             WHERE id_consulta=%s ORDER BY 1""",
                (r["id_consulta"],),
            )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
