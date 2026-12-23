@echo off
rem Abre el tablero con doble clic. La primera vez instala lo necesario en una
rem carpeta aparte, sin tocar otros programas de Python de la PC.
rem Va en LOCALAPPDATA y no aca: con rutas largas la instalacion puede fallar.
chcp 65001 >nul
title Monitor Normativo BOCBA
cd /d "%~dp0"
set "ENTORNO=%LOCALAPPDATA%\MonitorBOCBA"

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul && set "PY=python"
if not defined PY (
    echo.
    echo  Falta Python 3.11 o posterior.
    echo  Instalalo desde https://www.python.org/downloads/ y volve a abrir este archivo.
    echo.
    pause
    exit /b 1
)

rem Se instala la primera vez, y de nuevo solo si cambian las dependencias.
fc /b requirements.txt "%ENTORNO%\instalado.txt" >nul 2>nul
if errorlevel 1 (
    echo.
    echo  Preparando el programa. Solo la primera vez: puede tardar unos minutos.
    echo.
    %PY% -m venv "%ENTORNO%"
    "%ENTORNO%\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 (
        echo.
        echo  No se pudo instalar. Revisa la conexion a internet y volve a intentar.
        echo.
        pause
        exit /b 1
    )
    copy /y requirements.txt "%ENTORNO%\instalado.txt" >nul
)

echo.
echo  El tablero se abre en el navegador. Para cerrarlo, cerra esta ventana.
echo.
"%ENTORNO%\Scripts\python.exe" -X utf8 -W ignore -m streamlit run app.py --server.address localhost --server.showEmailPrompt false --browser.gatherUsageStats false
if errorlevel 1 pause
