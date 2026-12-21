# Salud Vital

Proyecto de Bases de Datos, grupo 50. Los del JOIN.

## Puesta en marcha en Windows

1. Extrae el ZIP completo. Instala Python 3.12 con el lanzador de Windows o la opción de agregar Python al PATH. Usa PostgreSQL 15 o superior con el servidor iniciado.
2. En pgAdmin, crea una base vacía llamada `salud_vital` a la que tengas permiso de conectar y crear tablas.
3. Abre `INICIAR.bat` desde la carpeta del proyecto. La primera vez necesita internet para instalar las dependencias en `.venv`.
4. Indica puerto, base, usuario y contraseña de PostgreSQL. Si `DATABASE_URL` ya está definida, se usa esa conexión directamente. Comprueba que corresponda a la base del proyecto.
5. Cuando aparezca el aviso de inicio, abre http://127.0.0.1:5000. Mantén la consola abierta. Para detener la aplicación, usa Ctrl+C en esa consola.

La contraseña de práctica de los tres perfiles es `Vital-Grupo5!`. Estas cuentas y los registros de ejemplo son ficticios. Usa la aplicación en local.

| Cuenta | Funciones |
| --- | --- |
| `administracion` | Médicos, horarios, tarifas, especialidades, servicios, aseguradoras, convenios y beneficios |
| `recepcion` | Pacientes, cotizaciones, agenda, atenciones y facturas |
| `direccion` | Oferta, citas, ingresos, demanda, cancelaciones y ocupación |

Si se definió `DEMO_PASSWORD` antes de la carga automática, las cuentas nuevas usan esa clave. Cambiar la variable después no modifica cuentas existentes.

## Inicialización de la base

Elige solo una de estas dos opciones para la misma base.

- **Automática.** El lanzador ejecuta `Salud_Vital_BB_DD.sql` en la base vacía y `demo.py` carga los datos de práctica. Al volver a abrir una base inicializada, conserva los registros.
- **Manual.** Ejecuta `Salud_Vital_BB_DD.sql` en pgAdmin sobre una base vacía antes de abrir el lanzador. Incluye las 19 tablas y los datos del anexo del informe. Abre después `INICIAR.bat` y conéctalo a esa misma base.

Las reservas, los servicios recibidos y los pagos se registran desde la aplicación. Para repetir el ejemplo del informe, usa el documento 1001, consulta general y dos unidades de laboratorio. Con las tarifas iniciales, la factura suma $102.000 y un abono de $20.000 deja $82.000 pendientes.

## Pruebas

Con las dependencias instaladas, abre PowerShell en la carpeta del proyecto. Si PostgreSQL está instalado en otra ruta, ajusta la primera línea.

```powershell
$env:PG_BIN = "C:\Program Files\PostgreSQL\16\bin"
.\.venv\Scripts\python.exe .\pruebas.py
```

El programa usa `initdb` y `pg_ctl` para crear y cerrar dos instancias temporales de PostgreSQL. Las pruebas usan el cliente de Flask y datos de ejemplo propios. No se conectan a la base de trabajo. Ejecútalas como usuario normal.

Se prueban la carga automática y la manual, el acceso por perfil, los pacientes, los catálogos, la reserva simultánea, la atención, los cobros y los seis informes. Para ingresos, se comprueban dos abonos en el mismo mes y un mes anterior sin recaudo. El caso de dos pagos en meses distintos requiere una prueba aparte.
