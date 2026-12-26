@echo off
rem Muestra con doble clic lo que se midio de la API hasta ahora.
chcp 65001 >nul
cd /d "%~dp0"

rem El Python donde abrir_tablero.bat instalo las dependencias. Si no se uso, el de la PC.
set "PY=py"
where py >nul 2>nul || set "PY=python"
set "ENTORNO=%LOCALAPPDATA%\MonitorBOCBA"
if exist "%ENTORNO%\instalado.txt" if exist "%ENTORNO%\Scripts\python.exe" set PY="%ENTORNO%\Scripts\python.exe"

%PY% -X utf8 -W ignore medir_api.py --resumen
echo.
pause
