@echo off
setlocal
pushd "%~dp0"
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
set "runner=python"
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 goto run
set "runner=py -3"
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 goto run
echo Python 3.10 or newer is required.
goto failed
:run
%runner% -B -X utf8 d2_check.py
if errorlevel 1 goto failed
popd
if /i not "%~1"=="--batch" pause
exit /b 0
:failed
echo D2 CHECK FAILED
popd
if /i not "%~1"=="--batch" pause
exit /b 1
