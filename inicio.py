"""Resumen por perfil. La agenda usa las mismas consultas de la aplicación."""

from calendar import Calendar
from datetime import date, timedelta

MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
DIAS = "Lunes Martes Miércoles Jueves Viernes Sábado Domingo".split()


def fecha_larga(d):
    return f"{DIAS[d.weekday()]}, {d.day} de {MESES[d.month-1]} de {d.year}"


def inicio(q, rol, hoy, filtros):
    try:
        dia = date.fromisoformat(filtros.get("fecha", str(hoy)))
        if not 1900 <= dia.year <= 2100:
            dia = hoy
    except ValueError:
        dia = hoy
    primero = dia.replace(day=1)
    siguiente = (primero + timedelta(days=32)).replace(day=1)
    mes = Calendar().monthdatescalendar(dia.year, dia.month)
    datos = dict(
        dia=dia,
        fecha=fecha_larga(dia),
        mes=mes,
        titulo_mes=MESES[dia.month - 1].capitalize(),
        previo=(primero - timedelta(days=1)).replace(day=1),
        siguiente=siguiente,
    )
    if rol == "administracion":
        medicos = q(
            """SELECT m.nombre, m.apellidos, e.nombre_especialidad AS especialidad,
                     m.registro_medico AS registro FROM medico m
                     JOIN especialidad e ON e.id_especialidad=m.id_especialidad
                     ORDER BY m.apellidos"""
        )
        datos["personal"] = medicos
        datos["cards"] = [
            ("Médicos", len(medicos), "stethoscope", "médicos"),
            (
                "Especialidades",
                q("SELECT COUNT(*) AS n FROM especialidad")[0]["n"],
                "heart-pulse",
                "especialidades",
            ),
            (
                "Servicios",
                q("SELECT COUNT(*) AS n FROM servicio_adicional")[0]["n"],
                "briefcase-medical",
                "servicios",
            ),
            (
                "Convenios",
                q("SELECT COUNT(*) AS n FROM convenio")[0]["n"],
                "handshake",
                "convenios",
            ),
        ]
        return datos
    datos["dias_con_citas"] = [
        r["fecha_consulta"]
        for r in q(
            """
        SELECT DISTINCT fecha_consulta FROM consulta
        WHERE fecha_consulta >= %s AND fecha_consulta < %s
        AND estado_consulta <> 'cancelada'""",
            (primero, siguiente),
        )
    ]
    filas = q(
        """SELECT c.id_consulta, c.hora_consulta AS hora, c.estado_consulta AS estado,
                c.modalidad_consulta AS modalidad, c.fecha_hora_registro AS registro,
                p.nombre, p.apellidos, p.identificacion_paciente AS documento,
                m.nombre AS medico, m.apellidos AS apellido_medico, t.nombre_tipo AS tipo
                FROM consulta c JOIN paciente p ON p.id_paciente=c.id_paciente
                JOIN medico m ON m.id_medico=c.id_medico
                JOIN tipo_consulta t ON t.id_tipo_consulta=c.id_tipo_consulta
                WHERE c.fecha_consulta = %s ORDER BY c.hora_consulta,c.id_consulta""",
        (dia,),
    )
    datos["filas"] = filas

    def cantidad(estado):
        return sum(r["estado"] == estado for r in filas)

    datos["cards"] = [
        ("Total de atenciones", len(filas), "calendar-days", ""),
        ("Programadas", cantidad("programada"), "clock-3", "programada"),
        ("En curso", cantidad("en curso"), "activity", "en curso"),
        ("Finalizadas", cantidad("finalizada"), "circle-check-big", "finalizada"),
    ]
    if rol == "direccion":
        datos["resumen"] = q(
            """SELECT m.nombre,m.apellidos,COUNT(*) AS atenciones
             FROM consulta c JOIN medico m ON m.id_medico=c.id_medico
             WHERE c.fecha_consulta = %s AND c.estado_consulta <> 'cancelada'
             GROUP BY m.id_medico ORDER BY atenciones DESC""",
            (dia,),
        )
    return datos