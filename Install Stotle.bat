@echo off
rem Sets Stotle up on this PC: its own Python packages, the local voice, and Desktop and Start menu shortcuts.
title Install Stotle
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\install.ps1" %*
if errorlevel 1 pause
