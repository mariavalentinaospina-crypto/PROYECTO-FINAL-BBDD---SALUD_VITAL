@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto paquetes
py -3.12 -V >nul 2>&1
if not errorlevel 1 (
    py -3.12 -m venv .venv
) else (
    python -m venv .venv
)
if errorlevel 1 (
    echo No se pudo crear el entorno. Compruebe que Python 3.12 este instalado.
    goto fin
)
:paquetes
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fin
".venv\Scripts\python.exe" iniciar.py
:fin
pause
