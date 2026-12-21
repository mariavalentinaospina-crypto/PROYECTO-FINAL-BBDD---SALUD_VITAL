# Consultas fijas. El nombre del módulo solo selecciona una entrada de esta lista.
catalogos = {
    "especialidades": (
        "nombre",
        "SELECT * FROM especialidad ORDER BY 1",
        "INSERT INTO especialidad(nombre_especialidad) VALUES(%s)",
        "UPDATE especialidad SET nombre_especialidad=%s WHERE id_especialidad=%s",
        "DELETE FROM especialidad WHERE id_especialidad=%s",
    ),
    "aseguradoras": (
        "nombre",
        "SELECT * FROM aseguradora ORDER BY 1",
        "INSERT INTO aseguradora(nombre) VALUES(%s)",
        "UPDATE aseguradora SET nombre=%s WHERE id_aseguradora=%s",
        "DELETE FROM aseguradora WHERE id_aseguradora=%s",
    ),
    "servicios": (
        "nombre descripcion precio",
        "SELECT * FROM servicio_adicional ORDER BY 1",
        "INSERT INTO servicio_adicional(nombre,descripcion,precio) VALUES(%s,%s,%s)",
        "UPDATE servicio_adicional SET nombre=%s,descripcion=%s,precio=%s WHERE id_servicio_ad=%s",
        "DELETE FROM servicio_adicional WHERE id_servicio_ad=%s",
    ),
    "tarifas": (
        "tipo precio",
        "SELECT * FROM tipo_consulta ORDER BY 1",
        "INSERT INTO tipo_consulta(nombre_tipo,precio_vigente) VALUES(%s,%s)",
        "UPDATE tipo_consulta SET nombre_tipo=%s,precio_vigente=%s WHERE id_tipo_consulta=%s",
        "DELETE FROM tipo_consulta WHERE id_tipo_consulta=%s",
    ),
    "convenios": (
        "empresa porcentaje",
        "SELECT * FROM convenio ORDER BY 1",
        "INSERT INTO convenio(empresa,porcentaje_descuento) VALUES(%s,%s)",
        "UPDATE convenio SET empresa=%s,porcentaje_descuento=%s WHERE id_convenio=%s",
        "DELETE FROM convenio WHERE id_convenio=%s",
    ),
    "médicos": (
        "documento nombre apellidos registro telefono especialidad",
        "SELECT * FROM medico ORDER BY 1",
        "INSERT INTO medico(identificacion_medico,nombre,apellidos,registro_medico,telefono_medico,id_especialidad) VALUES(%s,%s,%s,%s,%s,%s)",
        "UPDATE medico SET identificacion_medico=%s,nombre=%s,apellidos=%s,registro_medico=%s,telefono_medico=%s,id_especialidad=%s WHERE id_medico=%s",
        "DELETE FROM medico WHERE id_medico=%s",
    ),
}
