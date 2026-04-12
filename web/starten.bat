@echo off
chcp 65001 >nul
title SKOTOS Web

echo.
echo  ███████╗██╗  ██╗ ██████╗ ████████╗ ██████╗ ███████╗
echo  ██╔════╝██║ ██╔╝██╔═══██╗╚══██╔══╝██╔═══██╗██╔════╝
echo  ███████╗█████╔╝ ██║   ██║   ██║   ██║   ██║███████╗
echo  ╚════██║██╔═██╗ ██║   ██║   ██║   ██║   ██║╚════██║
echo  ███████║██║  ██╗╚██████╔╝   ██║   ╚██████╔╝███████║
echo  ╚══════╝╚═╝  ╚═╝ ╚═════╝    ╚═╝    ╚═════╝ ╚══════╝
echo.

cd /d "%~dp0"

:: Python pruefen
python --version >nul 2>&1
if errorlevel 1 (
    echo [FEHLER] Python nicht gefunden. Bitte Python installieren.
    pause
    exit /b 1
)

:: Abhaengigkeiten installieren
echo Installiere Abhaengigkeiten...
python -m pip install -r requirements.txt --quiet

:: Datenbank-Verzeichnis erstellen
if not exist "data" mkdir data

:: Ollama-Status anzeigen
echo.
echo Pruefe Ollama...
curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo [HINWEIS] Ollama laeuft nicht. Starte Ollama fuer volle KI-Funktionalitaet.
    echo          ollama serve  ^&  ollama pull llama3.2
) else (
    echo [OK] Ollama gefunden.
)

echo.
echo Starte SKOTOS Web-Server...
echo Oeffne: http://localhost:5000
echo.
echo Druecke Strg+C zum Beenden.
echo.

:: Browser oeffnen (kurze Verzoegerung)
start /b cmd /c "timeout /t 2 >nul && start http://localhost:5000"

python app.py

pause
