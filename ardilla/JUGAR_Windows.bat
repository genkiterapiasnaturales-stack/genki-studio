@echo off
cd /d "%~dp0"
set PY=py
where py >nul 2>nul || set PY=python
%PY% --version >nul 2>nul
if errorlevel 1 goto sinpython
echo Preparando el bosque (la primera vez descarga unos componentes)...
%PY% -m pip install --quiet --disable-pip-version-check -r requirements.txt
%PY% ardilla_real.py
if errorlevel 1 pause
exit /b
:sinpython
echo Falta instalar Python: https://www.python.org/downloads/
echo Al instalarlo, tilda "Add python.exe to PATH".
pause
