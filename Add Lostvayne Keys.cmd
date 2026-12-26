@echo off
rem Paste your NVIDIA / OpenRouter keys once; they go straight into OmniRoute on this PC.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0add-keys.ps1" %*
pause
