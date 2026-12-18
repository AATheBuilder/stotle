@echo off
rem Starts Stotle. Close this window (X) to stop it and its model.
title Stotle
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" "%~dp0server\stotle_launcher.py"
) else (
  python "%~dp0server\stotle_launcher.py"
)
