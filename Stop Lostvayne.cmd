@echo off
rem Stops Lostvayne, its web page, OmniRoute and Ollama. Open Notebook is not touched.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop-ultron.ps1" %*
timeout /t 6
