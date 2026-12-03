@echo off
cd /d "%~dp0"

py -3 -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo Installation des dependances du compagnon...
    py -3 -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Echec de l'installation. Verifie Python et ta connexion Internet.
        pause
        exit /b 1
    )
)

where pyw >nul 2>nul
if errorlevel 1 (
    echo Le lanceur graphique Python pyw est introuvable.
    echo Reinstalle Python en activant le lanceur Python pour Windows.
    pause
    exit /b 1
)

start "" pyw -3 main.py
exit /b
