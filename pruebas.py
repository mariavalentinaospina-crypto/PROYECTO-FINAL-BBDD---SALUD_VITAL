"""Pruebas de Salud Vital con Flask y un PostgreSQL temporal de uso exclusivo."""
import os
import re
import runpy
import secrets
import shutil
import socket
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import psycopg2
from flask import Flask
from psycopg2.extensions import make_dsn

RAIZ = Path(__file__).resolve().parent


@contextmanager
def base_temporal():
    """Usar otro clúster. Nunca leer DATABASE_URL para elegir la base de prueba."""
    ubicacion = os.environ.get("PG_BIN") or shutil.which("initdb")
    if not ubicacion:
        raise SystemExit("Indique la carpeta bin de PostgreSQL 15 o superior en PG_BIN.")
    binario = Path(ubicacion)
    if binario.is_file():
        binario = binario.parent

    def ejecutar(nombre, *args):
        exe = binario / (nombre + (".exe" if os.name == "nt" else ""))
        subprocess.run([str(exe), *map(str, args)], check=True, stdout=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    with tempfile.TemporaryDirectory(prefix="salud_vital_") as carpeta:
        datos = Path(carpeta) / "datos"
        archivo = Path(carpeta) / "clave"
        clave = secrets.token_hex(20)
        archivo.write_text(clave + "\n", encoding="ascii")
        ejecutar("initdb", "-D", datos, "-U", "equipo", "--locale=C", "-E", "UTF8",
                 "-A", "scram-sha-256", "--pwfile=" + str(archivo), "--no-sync")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            puerto = sock.getsockname()[1]
        conexion = make_dsn(host="127.0.0.1", port=puerto, dbname="postgres",
                            user="equipo", password=clave, connect_timeout=5)
        ejecutar("pg_ctl", "-D", datos, "-l", Path(carpeta) / "servidor.log", "-o",
                 f"-h 127.0.0.1 -p {puerto}", "-w", "start")
        try:
            with patch.dict(os.environ, DATABASE_URL=conexion):
                os.environ.pop("DEMO_PASSWORD", None)
                yield conexion
        finally:
            ejecutar("pg_ctl", "-D", datos, "-m", "fast", "-w", "stop")


def iniciar():
    # Ejercitar el instalador sin abrir el servidor web ni pedir claves personales.
    with patch.object(Flask, "run") as servidor, patch("builtins.print"):
        runpy.run_path(str(RAIZ / "iniciar.py"), run_name="__main__")
    servidor.assert_called_once()


def acceso(app, rol):
    cliente = app.test_client()
    inicio = cliente.get("/")
    token = re.search(r'name=csrf value="([^"]+)"', inicio.text)[1]
    clave = "Vital-Grupo5!"  # Solo para las cuentas ficticias de la instalación de práctica.
    respuesta = cliente.post("/", data=dict(cuenta=rol, clave=clave, csrf=token), follow_redirects=True)
    assert respuesta.status_code == 200 and respuesta.request.path == "/inicio", rol
    return cliente


def enviar(cliente, ruta, accion, **datos):
    with cliente.session_transaction() as s:
        token = s["csrf"]
    pagina = cliente.post("/" + ruta, data=dict(datos, accion=accion, csrf=token), follow_redirects=True)
    assert pagina.status_code == 200, (ruta, accion, pagina.status_code)
    return pagina.text


def guardar(cliente, ruta, accion="guardar", **datos):
    texto = enviar(cliente, ruta, accion, **datos)
    assert "Cambios guardados." in texto, (ruta, accion, re.findall(r'<div role=status.*?</div>', texto))
    return texto


def ver(cliente, ruta, **filtros):
    pagina = cliente.get("/" + ruta, query_string=filtros)
    assert pagina.status_code == 200, (ruta, pagina.status_code)
    return pagina.text


def comprobar(app):
    from app import menus

    admin = acceso(app, "administracion")
    recep = acceso(app, "recepcion")
    direccion = acceso(app, "direccion")
    for rol, cliente in zip(("administracion", "recepcion", "direccion"), (admin, recep, direccion)):
        for ruta in menus[rol]:
            ver(cliente, ruta)
    assert recep.get("/tarifas").status_code == 403
    assert recep.post("/pacientes").status_code == 400
    print("OK · Tres perfiles, menús, permiso de recepción y formulario sin token.")

    ficha = dict(documento="7000", nombre="María", apellidos="Prueba", nacimiento="2001-01-05",
                 direccion="", correo="", telefonos="112233,445566", categoria="Particular")
    tabla = guardar(recep, "pacientes", **ficha)
    assert "7000" in tabla and "112233" in tabla and "445566" in tabla
    assert "Registro duplicado" in enviar(recep, "pacientes", "guardar", **ficha)
    ficha.update(id=3, categoria="Convenio", convenio=999, codigo="C3")
    assert "Referencia inválida" in enviar(recep, "pacientes", "guardar", **ficha)
    assert "Particular" in ver(recep, "pacientes", documento="7000")
    ficha.update(convenio=1)
    guardar(recep, "pacientes", **ficha)
    assert "72.000,00" in ver(recep, "cotizar", documento="7000", tipo=1)
    ficha.update(categoria="Afiliado", aseguradora=1, regimen="Contributivo", afiliacion="A1")
    guardar(recep, "pacientes", **ficha)
    assert "Afiliado" in ver(recep, "pacientes", documento="7000")
    assert "7000" not in guardar(recep, "pacientes", "borrar", id=3)
    print("OK · Pacientes, teléfonos, duplicados, cambio de categoría y reversión ante un convenio inválido.")

    guardar(admin, "servicios", nombre="Control", descripcion="Examen de control", precio=10000)
    assert "Examen de control" in ver(admin, "servicios", id=5)
    guardar(admin, "servicios", id=5, nombre="Control", descripcion="Nuevo examen", precio=12000)
    assert "Nuevo examen" in ver(direccion, "Oferta", texto="Control")
    assert "Nuevo examen" not in guardar(admin, "servicios", "borrar", id=5)
    guardar(admin, "tarifas", id=1, tipo="General", precio="")
    assert "Tarifa sin definir" in ver(recep, "cotizar", documento="1001", tipo=1)
    guardar(admin, "tarifas", id=1, tipo="General", precio=80000)
    guardar(admin, "convenios", id=1, empresa="Café del Valle", porcentaje=10)
    guardar(admin, "beneficios", convenio=1, beneficio="Orientación adicional")
    cotizacion = ver(recep, "cotizar", documento="1001", tipo=1)
    assert 'id="filtro-convenio"' in cotizacion
    assert all(dato in cotizacion for dato in ["Orientación adicional", "72.000,00", "Sin descuento registrado"])
    assert "72.000,00" not in ver(recep, "cotizar", documento="1002", tipo=1)
    guardar(admin, "beneficios", "borrar", convenio=1, beneficio="Orientación adicional")
    print("OK · Servicios, tarifa sin definir, descuento y beneficios del convenio.")

    enlace = re.search(r'href="(/agenda\?documento=1001)"', ver(recep, "pacientes"))[1]
    precarga = recep.get(enlace)
    assert precarga.status_code == 200 and 'value="1001"' in precarga.text
    assert "Médicos disponibles" not in precarga.text
    hoy = date.fromisoformat(re.search(r'name="fecha" type="date" value="([^"]+)"', precarga.text)[1])
    reserva = dict(documento="1001", tipo=1, fecha=hoy.isoformat(), hora="09:00", minutos=30)
    assert "Laura Ríos" in ver(recep, "agenda", especialidad=1, **reserva)
    assert 'name="documento" value="1001"' in ver(recep, "agenda", especialidad=1, **dict(reserva, documento=" 1001 "))
    assert "Laura Ríos" not in ver(recep, "agenda", especialidad=1, **dict(reserva, hora="19:45"))
    otra = acceso(app, "recepcion")
    barrera = Barrier(2)

    def agendar(cliente):
        barrera.wait(timeout=10)
        return enviar(cliente, "agenda", "cita", medico=1, **reserva)

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(agendar, [recep, otra]))
    assert sum("Cambios guardados." in t for t in resultados) == 1
    assert sum("Horario ocupado" in t for t in resultados) == 1
    cruce = dict(reserva, hora="09:15")
    assert "Horario ocupado" in enviar(recep, "agenda", "cita", medico=1, **cruce)
    assert "Horario ocupado" in enviar(recep, "agenda", "cita", medico=2, **cruce)
    guardar(recep, "atenciones", "cancelar", id=1)
    guardar(recep, "agenda", "cita", medico=1, **reserva)
    guardar(recep, "atenciones", "llegada", id=2)
    turno = dict(reserva, documento="1002", hora="09:30")
    guardar(recep, "agenda", "turno", medico=1, **turno)
    atenciones = ver(recep, "atenciones", modalidad="turno", fecha=hoy.isoformat())
    assert all(x in atenciones for x in ("09:30", "Hora de registro", "En curso"))
    assert "Ana Torres" not in atenciones
    assert "Turno · Registro" in ver(recep, "inicio")
    print("OK · Acceso desde Pacientes, dos reservas simultáneas, solapamiento, cancelación, llegada y turno.")

    guardar(recep, "atenciones", "cargo", id=2, servicio=1, cantidad=2)
    guardar(admin, "servicios", id=1, nombre="Laboratorio", descripcion="Hemograma", precio=17000)
    factura = guardar(recep, "atenciones", "finalizar", id=2)
    assert all(v in factura for v in ("102.000,00", "30.000,00", "15.000,00", "8.000,00", "Pendiente"))
    assert "Cambios guardados." not in enviar(recep,"atenciones","finalizar",id=2)
    assert "Referencia inválida" in enviar(recep,"pacientes","borrar",id=1)
    guardar(recep, "facturas", "abonar", id=1, monto=20000, medio="Efectivo")
    assert "82.000,00" in ver(recep, "facturas", documento="1001", deuda="on")
    assert "20.000,00" in ver(direccion, "Ingresos", mes=hoy.strftime("%Y-%m"))
    assert "Revise el saldo" in enviar(recep,"facturas","abonar",id=1,monto=85000,medio="Efectivo")
    assert "Pagada" in guardar(recep,"facturas","abonar",id=1,monto=82000,medio="Efectivo")
    assert "Factura #1" not in ver(recep,"facturas",deuda="on")
    print("OK · Precio histórico, factura de $102.000, deuda, rechazo del exceso y dos pagos.")

    rango = dict(inicio=hoy.isoformat(), fin=hoy.isoformat())
    assert "Medicina general" in ver(direccion, "Oferta", texto="especialidad")
    assert "Ana Torres" in ver(direccion, "Citas", documento="1001")
    assert "Sin citas para este paciente" in ver(direccion, "Citas", documento="1002")
    sin_paciente = ver(direccion, "Citas", documento="999999")
    assert "paciente registrado" in sin_paciente and "Sin citas para este paciente" not in sin_paciente
    ingresos = ver(direccion, "Ingresos", mes=hoy.strftime("%Y-%m"))
    assert "30.000,00" in ingresos and "102.000,00" not in ingresos
    anterior = hoy.replace(day=1) - timedelta(days=1)
    assert "Laboratorio" not in ver(direccion, "Ingresos", mes=anterior.strftime("%Y-%m"))
    assert "<td>Laboratorio</td><td>1</td><td>2</td>" in ver(direccion, "Demanda", **rango)
    assert "50,00 %" in ver(direccion, "Cancelaciones", anio=hoy.year)
    assert "El año debe estar" in ver(direccion, "Cancelaciones", anio=10000)
    assert "Seleccione un mes anterior" in ver(direccion, "Ingresos", mes="9999-12")
    assert "3,85 %" in ver(direccion, "Ocupación", **rango)
    print("OK · Seis reportes. Recaudo mensual de $30.000, cancelación del 50 % y ocupación del 3,85 %.")

    guardar(admin, "médicos", documento="M05", nombre="Diana", apellidos="Prueba",
            registro="RM005", telefono="", especialidad=1)
    horario = dict(medico=5, dia=hoy.isoweekday(), hora="08:00", fin="12:00", desde=hoy.isoformat())
    assert "Cambios guardados." not in enviar(admin, "horarios", "guardar", **dict(horario, hora="13:00"))
    guardar(admin, "horarios", **horario)
    assert "se cruza" in enviar(admin,"horarios","guardar", **dict(horario,hora="08:30"))
    guardar(recep, "agenda", "cita", medico=5, **dict(reserva, hora="10:00", minutos=90))
    assert "37,50 %" in ver(direccion, "Ocupación", **rango)
    assert "fuera del horario" in enviar(admin, "horarios", "borrar", **horario)
    print("OK · Alta de médico, jornada de 240 minutos, ocupación de 90 minutos y conservación del horario.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecute sin -O para activar las comprobaciones.")
    from app import app, menus
    app.testing = True
    with base_temporal():
        iniciar()
        comprobar(app)
        iniciar()
        assert "Pagada" in ver(acceso(app, "recepcion"), "facturas")
        print("OK · Reinicio sin duplicar la carga inicial.")
    with base_temporal() as conexion:
        with psycopg2.connect(conexion) as db, db.cursor() as cursor:
            cursor.execute((RAIZ / "Salud_Vital_BB_DD.sql").read_text(encoding="utf-8"))
        db.close()
        iniciar()
        for perfil in menus:
            acceso(app, perfil)
        print("OK · Instalación manual y acceso con las tres cuentas.")
