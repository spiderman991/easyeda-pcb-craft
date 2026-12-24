@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
py -3 -c "import sys;sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 (
  py -3 -B scripts\eda.py --menu
  goto finish
)
python -c "import sys;sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 (
  python -B scripts\eda.py --menu
  goto finish
)
echo Python 3.9+ is required. https://www.python.org/downloads/
echo Install Python, then reopen START.cmd.
:finish
echo.
echo Guide: references\quickstart.md
popd
pause
