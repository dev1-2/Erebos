@echo off
pip install -q colorama requests
echo.
echo  [1] Grafische Oberflaeche (UI)
echo  [2] Terminal-Version
echo.
set /p wahl="Waehle [1/2]: "
if "%wahl%"=="2" (
    python erebos.py
) else (
    python erebos_ui.py
)
pause
