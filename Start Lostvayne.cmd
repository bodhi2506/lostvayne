@echo off
rem Opens Lostvayne. The window shows the launch at once and starts the rest by itself
rem (tray icon near the clock + floating dragon; right-click either for options).
cd /d "%~dp0"
if exist "Lostvayne.exe" (start "" "Lostvayne.exe") else (start "" ".venv\Scripts\pythonw.exe" -m ultron.ultron_desktop --open)
