@echo off
setlocal
cd /d "%~dp0"
set "ENV_DIR=%LOCALAPPDATA%\LectioWindows\python314"
set "PY=%ENV_DIR%\Scripts\python.exe"
if exist "%PY%" goto deps
py -3.14 -I -m venv "%ENV_DIR%" || goto error
:deps
fc /b requirements.txt "%ENV_DIR%\installed.txt" >nul 2>&1 && goto run
"%PY%" -I -m pip install --only-binary=:all: -r requirements.txt || goto error
copy /y requirements.txt "%ENV_DIR%\installed.txt" >nul
:run
"%PY%" -I -X utf8 -B -u "Lectio app samlet.py" || goto error
exit /b 0
:error
echo Tjek at Python 3.14 x64 med py er installeret, og se fejlen ovenfor.
pause
exit /b 1
