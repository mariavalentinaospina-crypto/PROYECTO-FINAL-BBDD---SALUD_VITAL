"""Carga única y transaccional de datos ficticios sobre el esquema vacío."""

import os
import psycopg2
from werkzeug.security import generate_password_hash

with psycopg2.connect(os.environ["DATABASE_URL"]) as db, db.cursor() as c:
    c.execute("SET TIME ZONE 'America/Bogota'")
    for rol in ["administracion", "recepcion", "direccion"]:
        c.execute(
            "INSERT INTO usuario(cuenta,clave_hash,perfil) VALUES(%s,%s,%s)",
            (
                rol,
                generate_password_hash(os.getenv("DEMO_PASSWORD", "Vital-Grupo5!")),
                rol,
            ),
        )
    c.execute("""
    INSERT INTO especialidad(nombre_especialidad) VALUES ('Medicina general'),('Odontología'),('Pediatría'),('Urgencias');
    INSERT INTO medico(identificacion_medico,nombre,apellidos,registro_medico,id_especialidad)
    VALUES ('M01','Laura','Ríos','RM001',1),('M02','Samuel','Luna','RM002',2),
    ('M03','Elena','Gil','RM003',3),('M04','Martín','Rojas','RM004',4);
    INSERT INTO convenio(empresa,porcentaje_descuento) VALUES ('Café del Valle',10),('Andes',NULL);
    INSERT INTO beneficio_convenio VALUES (1,'Orientación telefónica');
    INSERT INTO aseguradora(nombre) VALUES ('Salud de ejemplo');
    INSERT INTO tipo_consulta(nombre_tipo,precio_vigente) VALUES ('General',80000),
    ('Especializada',130000),('Odontológica',95000),('Urgencias',110000);
    INSERT INTO servicio_adicional(nombre,descripcion,precio) VALUES
    ('Laboratorio','Hemograma',15000),('Rayos X','Radiografía simple',45000),
    ('Fisioterapia','Sesión individual',35000),('Vacunación','Aplicación',20000);
    INSERT INTO paciente(identificacion_paciente,nombre,apellidos,fecha_nacimiento)
    VALUES ('1001','Ana','Torres','2000-03-12'),('1002','Daniel','Paz','1998-10-06');
    INSERT INTO paciente_convenio VALUES(1,1,'CV01','Analista');
    INSERT INTO particular VALUES(2,'Efectivo',NULL);
    """)

    # Una jornada de ejemplo por médico y día de la semana.
    for medico in range(1, 5):
        for dia in range(1, 8):
            c.execute(
                """INSERT INTO horario
                VALUES (%s, %s, '07:00', CURRENT_DATE - 30, '20:00', NULL)""",
                (medico, dia),
            )
