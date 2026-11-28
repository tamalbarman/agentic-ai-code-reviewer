@echo off
setlocal

echo Creating virtual environment in .\venv...
python -m venv venv
if errorlevel 1 exit /b 1

echo Activating virtual environment and installing dependencies...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 exit /b 1

if not exist .env (
    copy .env.example .env >nul
    echo Created .env from .env.example. Please add your GITHUB_TOKEN in .env.
) else (
    echo .env already exists; skipping copy.
)

echo.
echo Setup complete! Next steps:
echo   1. Edit .env and set GITHUB_TOKEN (if reviewing GitHub PRs)
echo   2. Start Ollama: ollama serve ^&^& ollama pull qwen2.5:3b
echo   3. Run: venv\Scripts\activate.bat ^&^& python main.py --repo OWNER/REPO --pr 1
