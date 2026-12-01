@echo off
title JARVIS
rem Arranca JARVIS con su panel (http://127.0.0.1:8765). Cierra esta ventana para apagarlo.
cd /d "%~dp0jarvis"
set PYTHONUTF8=1
"%~dp0.venv\Scripts\daxton.exe" ui
if errorlevel 1 pause
