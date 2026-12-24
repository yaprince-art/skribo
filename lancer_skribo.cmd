@echo off
title SKRIBO Studio
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo   Environnement Python introuvable.
    echo   A lancer une fois dans ce dossier :
    echo     python -m venv .venv
    echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

echo.
echo   SKRIBO Studio demarre...
echo   Laisse cette fenetre ouverte. Ferme-la pour arreter SKRIBO.
echo.

".venv\Scripts\python.exe" -m streamlit run app.py --server.headless false

pause
