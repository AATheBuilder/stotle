@echo off
rem Starts Stotle. Close this window (X) to stop it and its model.
title Stotle
cd /d "%~dp0"
python "%~dp0server\stotle_launcher.py"
