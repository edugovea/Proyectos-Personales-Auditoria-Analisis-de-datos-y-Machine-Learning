@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist reportes_bocba mkdir reportes_bocba

rem El Python donde abrir_tablero.bat instalo las dependencias. Si no se uso, el de la PC.
set "PY=py"
where py >nul 2>nul || set "PY=python"
set "ENTORNO=%LOCALAPPDATA%\MonitorBOCBA"
if exist "%ENTORNO%\instalado.txt" if exist "%ENTORNO%\Scripts\python.exe" set PY="%ENTORNO%\Scripts\python.exe"

%PY% -X utf8 monitor_bocba_v2.py 2>&1 | powershell -Command "$input | Tee-Object -FilePath 'reportes_bocba\log_ejecuciones.txt'"
pause
