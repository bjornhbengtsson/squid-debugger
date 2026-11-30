@echo off
rem Router copilot: the Python side of the Altium HUD (docs/09-router-copilot-quickstart.md).
rem Leave this window open while you use the HUD. Close it, or press Ctrl+C, to stop.
title Router copilot (copilot.py --watch)
cd /d "%~dp0..\.."
python tools\route\copilot.py --watch
echo.
echo copilot.py has stopped. Press a key to close this window.
pause >nul
