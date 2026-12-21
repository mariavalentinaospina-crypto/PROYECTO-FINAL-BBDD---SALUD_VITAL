-- Ejecutar una vez en una base vacía de PostgreSQL 15 o superior.

-- 1. Creación de tablas, llaves y restricciones
-- Salud Vital | PostgreSQL 15+ | ejecutar una vez en una base vacía
BEGIN;

-- 1. Pacientes y cobertura. SERIAL asigna el siguiente identificador.
CREATE TABLE paciente (
    id_paciente SERIAL PRIMARY KEY,
    identificacion_paciente VARCHAR(20) NOT NULL UNIQUE
        CHECK (TRIM(identificacion_paciente) <> ''),
    nombre VARCHAR(70) NOT NULL CHECK (TRIM(nombre) <> ''),
    apellidos VARCHAR(80) NOT NULL CHECK (TRIM(apellidos) <> ''),
    fecha_nacimiento DATE NOT NULL CHECK (fecha_nacimiento<=CURRENT_DATE),
    direccion_paciente VARCHAR(160),
    correo_paciente VARCHAR(150)
);

CREATE TABLE telefono_paciente (
    id_paciente INTEGER REFERENCES paciente ON DELETE CASCADE,
    telefono VARCHAR(20) CHECK (TRIM(telefono) <> ''),
    PRIMARY KEY(id_paciente,telefono)
);

CREATE TABLE aseguradora (
    id_aseguradora SERIAL PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL UNIQUE CHECK (TRIM(nombre) <> '')
);

CREATE TABLE afiliado (
    id_paciente INTEGER PRIMARY KEY REFERENCES paciente ON DELETE CASCADE,
    id_aseguradora INTEGER NOT NULL REFERENCES aseguradora,
    regimen VARCHAR(40) NOT NULL CHECK (TRIM(regimen) <> ''),
    numero_afiliacion VARCHAR(40) NOT NULL CHECK (TRIM(numero_afiliacion) <> '')
);

CREATE TABLE particular (
    id_paciente INTEGER PRIMARY KEY REFERENCES paciente ON DELETE CASCADE,
    metodo_pago_habitual VARCHAR(40),
    observaciones VARCHAR(300)
);

CREATE TABLE convenio (
    id_convenio SERIAL PRIMARY KEY,
    empresa VARCHAR(120) NOT NULL CHECK (TRIM(empresa) <> ''),
    porcentaje_descuento NUMERIC(5,2)
        CHECK (porcentaje_descuento BETWEEN 0 AND 100)
);

CREATE TABLE beneficio_convenio (
    id_convenio INTEGER REFERENCES convenio ON DELETE CASCADE,
    beneficio VARCHAR(180) CHECK (TRIM(beneficio) <> ''),
    PRIMARY KEY(id_convenio,beneficio)
);

CREATE TABLE paciente_convenio (
    id_paciente INTEGER PRIMARY KEY REFERENCES paciente ON DELETE CASCADE,
    id_convenio INTEGER NOT NULL REFERENCES convenio,
    codigo_empresa VARCHAR(40) NOT NULL CHECK (TRIM(codigo_empresa) <> ''),
    cargo VARCHAR(80)
);

-- 2. Agenda. Cada consulta conecta un paciente, un médico y un tipo.
CREATE TABLE especialidad (
    id_especialidad SERIAL PRIMARY KEY,
    nombre_especialidad VARCHAR(100) NOT NULL UNIQUE
        CHECK (TRIM(nombre_especialidad) <> '')
);

CREATE TABLE medico (
    id_medico SERIAL PRIMARY KEY,
    identificacion_medico VARCHAR(20) NOT NULL UNIQUE
        CHECK (TRIM(identificacion_medico) <> ''),
    nombre VARCHAR(70) NOT NULL CHECK (TRIM(nombre) <> ''),
    apellidos VARCHAR(80) NOT NULL CHECK (TRIM(apellidos) <> ''),
    registro_medico VARCHAR(35) NOT NULL UNIQUE
        CHECK (TRIM(registro_medico) <> ''),
    telefono_medico VARCHAR(20),
    id_especialidad INTEGER NOT NULL REFERENCES especialidad
);

CREATE TABLE horario (
    id_medico INTEGER REFERENCES medico,
    dia_semana SMALLINT CHECK (dia_semana BETWEEN 1 AND 7),
    hora_inicio TIME(0),
    fecha_inicio_vigencia DATE,
    hora_fin TIME(0) NOT NULL,
    fecha_fin_vigencia DATE,
    PRIMARY KEY(id_medico,dia_semana,hora_inicio,fecha_inicio_vigencia),
    CHECK (hora_inicio<hora_fin),
    CHECK (fecha_fin_vigencia>=fecha_inicio_vigencia)
);

CREATE TABLE tipo_consulta (
    id_tipo_consulta SERIAL PRIMARY KEY,
    nombre_tipo VARCHAR(40) NOT NULL UNIQUE CHECK (TRIM(nombre_tipo) <> ''),
    precio_vigente NUMERIC(12,2) CHECK (precio_vigente BETWEEN 0 AND 9999999999.99)
);

CREATE TABLE consulta (
    id_consulta SERIAL PRIMARY KEY,
    id_paciente INTEGER NOT NULL REFERENCES paciente,
    id_medico INTEGER NOT NULL REFERENCES medico,
    id_tipo_consulta INTEGER NOT NULL REFERENCES tipo_consulta,
    fecha_consulta DATE NOT NULL,
    hora_consulta TIME(0) NOT NULL,
    duracion_minutos SMALLINT NOT NULL CHECK (duracion_minutos BETWEEN 1 AND 1440),
    modalidad_consulta VARCHAR(8) NOT NULL
        CHECK (modalidad_consulta IN ('cita','turno')),
    estado_consulta VARCHAR(12) NOT NULL CHECK (estado_consulta IN
    ('programada','en curso','cancelada','finalizada')),
    fecha_hora_registro TIMESTAMPTZ(0) NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Servicios y cobros. Se conserva el precio aplicado en cada cargo.
CREATE TABLE servicio_adicional (
    id_servicio_ad SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL UNIQUE CHECK (TRIM(nombre) <> ''),
    descripcion VARCHAR(300) NOT NULL CHECK (TRIM(descripcion) <> ''),
    precio NUMERIC(12,2) NOT NULL CHECK (precio BETWEEN 0 AND 9999999999.99)
);

CREATE TABLE cargo_adicional (
    id_cargo SERIAL PRIMARY KEY,
    id_consulta INTEGER NOT NULL REFERENCES consulta,
    id_servicio_ad INTEGER NOT NULL REFERENCES servicio_adicional,
    fecha_hora_cargo TIMESTAMPTZ(0) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cantidad INTEGER NOT NULL CHECK (cantidad>0),
    precio_cobrado NUMERIC(12,2) NOT NULL
        CHECK (precio_cobrado BETWEEN 0 AND 9999999999.99)
);

CREATE TABLE factura (
    numero_factura SERIAL PRIMARY KEY,
    id_consulta INTEGER NOT NULL UNIQUE REFERENCES consulta,
    fecha_emision TIMESTAMPTZ(0) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    valor_consulta NUMERIC(12,2) NOT NULL
        CHECK (valor_consulta BETWEEN 0 AND 9999999999.99),
    descuento NUMERIC(12,2) NOT NULL
        CHECK (descuento BETWEEN 0 AND valor_consulta),
    estado_factura VARCHAR(10) NOT NULL
        CHECK (estado_factura IN ('pendiente','pagada'))
);

CREATE TABLE pago (
    id_pago SERIAL PRIMARY KEY,
    numero_factura INTEGER NOT NULL REFERENCES factura,
    fecha_pago TIMESTAMPTZ(0) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    monto_pagado NUMERIC(12,2) NOT NULL
        CHECK (monto_pagado BETWEEN 0.01 AND 9999999999.99),
    metodo_pago VARCHAR(40) NOT NULL CHECK (TRIM(metodo_pago) <> '')
);

CREATE TABLE cubre (
    id_pago INTEGER REFERENCES pago,
    id_cargo INTEGER REFERENCES cargo_adicional,
    monto_aplicado NUMERIC(12,2) NOT NULL
        CHECK (monto_aplicado BETWEEN 0.01 AND 9999999999.99),
    PRIMARY KEY(id_pago,id_cargo)
);

-- 4. Acceso al sistema. Cada cuenta tiene un solo perfil.
CREATE TABLE usuario (
    id_usuario SERIAL PRIMARY KEY,
    cuenta VARCHAR(60) NOT NULL UNIQUE CHECK (TRIM(cuenta) <> ''),
    clave_hash VARCHAR(255) NOT NULL,
    perfil VARCHAR(16) NOT NULL
        CHECK (perfil IN ('administracion','recepcion','direccion')),
    activo BOOLEAN NOT NULL DEFAULT TRUE
);

COMMIT;

-- 2. Carga de datos ficticios y cuentas de práctica
BEGIN;
SET LOCAL TIME ZONE 'America/Bogota';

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

-- Una jornada diaria para cada médico.
INSERT INTO horario
    (id_medico, dia_semana, hora_inicio, fecha_inicio_vigencia, hora_fin)
VALUES
    (1, 1, '07:00', CURRENT_DATE - 30, '20:00'),
    (1, 2, '07:00', CURRENT_DATE - 30, '20:00'),
    (1, 3, '07:00', CURRENT_DATE - 30, '20:00'),
    (1, 4, '07:00', CURRENT_DATE - 30, '20:00'),
    (1, 5, '07:00', CURRENT_DATE - 30, '20:00'),
    (1, 6, '07:00', CURRENT_DATE - 30, '20:00'),
    (1, 7, '07:00', CURRENT_DATE - 30, '20:00'),
    (2, 1, '07:00', CURRENT_DATE - 30, '20:00'),
    (2, 2, '07:00', CURRENT_DATE - 30, '20:00'),
    (2, 3, '07:00', CURRENT_DATE - 30, '20:00'),
    (2, 4, '07:00', CURRENT_DATE - 30, '20:00'),
    (2, 5, '07:00', CURRENT_DATE - 30, '20:00'),
    (2, 6, '07:00', CURRENT_DATE - 30, '20:00'),
    (2, 7, '07:00', CURRENT_DATE - 30, '20:00'),
    (3, 1, '07:00', CURRENT_DATE - 30, '20:00'),
    (3, 2, '07:00', CURRENT_DATE - 30, '20:00'),
    (3, 3, '07:00', CURRENT_DATE - 30, '20:00'),
    (3, 4, '07:00', CURRENT_DATE - 30, '20:00'),
    (3, 5, '07:00', CURRENT_DATE - 30, '20:00'),
    (3, 6, '07:00', CURRENT_DATE - 30, '20:00'),
    (3, 7, '07:00', CURRENT_DATE - 30, '20:00'),
    (4, 1, '07:00', CURRENT_DATE - 30, '20:00'),
    (4, 2, '07:00', CURRENT_DATE - 30, '20:00'),
    (4, 3, '07:00', CURRENT_DATE - 30, '20:00'),
    (4, 4, '07:00', CURRENT_DATE - 30, '20:00'),
    (4, 5, '07:00', CURRENT_DATE - 30, '20:00'),
    (4, 6, '07:00', CURRENT_DATE - 30, '20:00'),
    (4, 7, '07:00', CURRENT_DATE - 30, '20:00');

-- Cuentas de demostración. Las claves se guardan como hashes.
INSERT INTO usuario(cuenta, clave_hash, perfil)
VALUES ('administracion',
    'scrypt:32768:8:1$h5enFr7Q05ERQODG$59c2570bde681b3585d3303052' ||
    '3b8aa858d07e0be5fbb580b866b826e58fea5910d65183149deb38431ea3' ||
    'c13400693193fe6e8014984fe0d4448934a4118a40',
    'administracion');

INSERT INTO usuario(cuenta, clave_hash, perfil)
VALUES ('recepcion',
    'scrypt:32768:8:1$C2BaF2rDvIUPrjRv$ac1122d9a2c37a43b3badb2a9a' ||
    '9dfeb45b5eb52936a92e78a8a94e4686fe110867af18de61c79e4057afd2' ||
    '72b559a26746a98143e7f31cf13c383f475c559b10',
    'recepcion');

INSERT INTO usuario(cuenta, clave_hash, perfil)
VALUES ('direccion',
    'scrypt:32768:8:1$O6DzX3jO4PdUwtAm$5c42a4552c1d28a46788313282' ||
    '64b6014351dcc2243a3203884a3f5bba029b12b41aed416f2301fcadd600' ||
    '9104a3ffb9760df6eafd791b3be63263b98bcafd59',
    'direccion');

COMMIT;
