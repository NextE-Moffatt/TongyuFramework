@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not defined TONGYU_DESKTOP_PYTHON if exist "%CD%\desktop\.venv\Scripts\python.exe" set "TONGYU_DESKTOP_PYTHON=%CD%\desktop\.venv\Scripts\python.exe"
if not defined TONGYU_DESKTOP_PYTHON if exist "%CD%\..\TongyuDesktop\.venv\Scripts\python.exe" set "TONGYU_DESKTOP_PYTHON=%CD%\..\TongyuDesktop\.venv\Scripts\python.exe"
if not defined TONGYU_DESKTOP_PYTHON if exist "%CD%\.venv\Scripts\python.exe" set "TONGYU_DESKTOP_PYTHON=%CD%\.venv\Scripts\python.exe"
if not exist "desktop\tongyu_desktop\__main__.py" (
    echo ERROR: Tongyu Desktop source is missing. Run RC6.9.0 upgrade first.
    exit /b 2
)
cd desktop || exit /b 1
if defined TONGYU_DESKTOP_PYTHON (
    if not exist "%TONGYU_DESKTOP_PYTHON%" (
        echo ERROR: Configured Python executable does not exist.
        exit /b 3
    )
    "%TONGYU_DESKTOP_PYTHON%" -m tongyu_desktop %*
) else (
    py -3.11 -c "import PySide6,httpx,websockets" || (
        echo ERROR: No existing Desktop Python environment. Check desktop requirements.
        exit /b 3
    )
    py -3.11 -m tongyu_desktop %*
)
exit /b %errorlevel%
