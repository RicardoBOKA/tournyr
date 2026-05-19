@echo off
REM Lanceur Windows pour l'application Tournoi Beach.
REM Double-cliquez sur ce fichier pour démarrer l'application dans votre navigateur.

setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo Python n'est pas detecte sur cette machine.
    echo Installez Python 3.10 ou plus recent depuis https://www.python.org/ puis relancez ce fichier.
    echo.
    pause
    exit /b 1
)

echo.
echo Verification des dependances...
python -m pip install --quiet --disable-pip-version-check --upgrade pip >nul 2>nul
python -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo.
    echo L'installation des dependances a echoue. Lancez "python -m pip install -r requirements.txt" manuellement.
    pause
    exit /b 1
)

echo.
echo Lancement de l'application Tournoi Beach...
echo Le navigateur va s'ouvrir automatiquement. Pour arreter l'application, fermez cette fenetre.
echo.
python -m streamlit run app.py

pause
endlocal
