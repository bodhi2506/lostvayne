@echo off
rem For drawing the figures (scripts/draw_figures.py). The key stays on this PC, in the env folder.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0add-huggingface-key.ps1" %*
pause
