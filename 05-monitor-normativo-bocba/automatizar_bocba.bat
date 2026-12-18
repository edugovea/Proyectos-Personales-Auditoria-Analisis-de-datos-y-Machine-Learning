@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist reportes_bocba mkdir reportes_bocba
py -X utf8 monitor_bocba_v2.py >> "reportes_bocba\log_automatizacion.txt" 2>&1
