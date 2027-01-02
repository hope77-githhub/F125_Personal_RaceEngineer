@echo off
rem Builds build\F1RaceEngineer\F1RaceEngineer.exe with cx_Freeze (see setup.py).
rem Uses the venv next to this repo (..\..\venv) when there is one, else "python" on PATH.
rem Override with:  set F1_PYTHON=C:\path\to\python.exe
rem "build.bat zip" also makes build\F1RaceEngineer.zip, the file to hand out (without your recordings and logs).
rem Every build raises version.txt by one (1.1.0 to 1.1.1). "build.bat zip keep-version" builds the same version again.
setlocal
cd /d "%~dp0"

if defined F1_PYTHON (
    set "PY=%F1_PYTHON%"
) else if exist "%~dp0..\..\venv\Scripts\python.exe" (
    set "PY=%~dp0..\..\venv\Scripts\python.exe"
) else (
    set "PY=python"
)

"%PY%" -c "import cx_Freeze, fastapi, uvicorn, websockets" 2>nul
if errorlevel 1 (
    echo %PY% is missing cx_Freeze or the app's packages. Install them with:
    echo   "%PY%" -m pip install cx_Freeze -r requirements.txt
    pause
    exit /b 1
)

"%PY%" setup.py build_exe %*
if errorlevel 1 (
    echo.
    echo Build failed.
    pause
    exit /b 1
)
echo.
echo Run it with: build\F1RaceEngineer\F1RaceEngineer.exe
pause
