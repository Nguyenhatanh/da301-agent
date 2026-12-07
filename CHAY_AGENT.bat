@echo off
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% --version >nul 2>nul || (echo Chua cai Python. Tai tai python.org & pause & exit /b 1)
start "" http://localhost:8790
echo Dang chay Agent. Dong cua so nay de tat.
%PY% serve.py
pause
