"""Asistente local. Solo instala el esquema en una base de datos vacía."""

import os
from getpass import getpass
from pathlib import Path
import psycopg2
from psycopg2.extensions import make_dsn

if __name__ == "__main__":
    if not os.environ.get("DATABASE_URL"):
        os.environ["DATABASE_URL"] = make_dsn(
            host="127.0.0.1",
            port=input("Puerto PostgreSQL [5432] ") or "5432",
            dbname=input("Base creada [salud_vital] ") or "salud_vital",
            user=input("Usuario de PostgreSQL [postgres] ") or "postgres",
            password=getpass("Contraseña de PostgreSQL (oculta) "),
        )
    db = psycopg2.connect(os.environ["DATABASE_URL"])
    with db.cursor() as c:
        if db.server_version < 150000:
            raise SystemExit("Se requiere PostgreSQL 15 o superior.")
        c.execute("SELECT to_regclass('public.usuario')")
        if c.fetchone()[0] is None:
            c.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"
            )
            if c.fetchone()[0]:
                raise SystemExit("Utilice una base vacía y exclusiva para el proyecto.")
            c.execute(
                Path(__file__).with_name("Salud_Vital.sql").read_text(encoding="utf-8")
            )
            db.commit()
        c.execute("SELECT count(*) FROM usuario")
        nuevo = c.fetchone()[0] == 0
    db.close()
    if nuevo:
        import demo

        print("Datos de práctica cargados.")
    if os.getenv("AGENDA_EJEMPLO")=="1" and nuevo:
        import ejemplo_agenda
    from app import app

    print("Abra http://127.0.0.1:5000 en el navegador.")
    app.run(host="127.0.0.1", port=5000)
