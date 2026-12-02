@echo off
REM WalkGuard - double-click to start on Windows.
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul || (echo Python 3.10+ required: https://www.python.org/downloads/ & pause & exit /b 1)
where npm >nul 2>nul || (echo Node.js 20+ required: https://nodejs.org & pause & exit /b 1)

if not exist .venv (
  echo Creating Python virtual environment...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -q -r backend\requirements.txt || (pause & exit /b 1)

echo Installing frontend packages...
pushd frontend & call npm install --no-audit --no-fund & popd
echo Building frontend...
pushd frontend & call npm run build & popd

python run.py %*
pause
