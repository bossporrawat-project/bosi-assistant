@echo off
chcp 65001 >nul
setlocal
echo ============================================================
echo   Bosi AI Desk Robot - Local Edition (100%% Free on Your PC)
echo ============================================================
echo.

set "PY_CMD="
where python >nul 2>nul && set "PY_CMD=python"
if "%PY_CMD%"=="" (
  where py >nul 2>nul && set "PY_CMD=py -3"
)
if "%PY_CMD%"=="" (
  echo [!] Python 3 not found! Please install Python from https://www.python.org/downloads/
  echo     (Remember to check "Add Python to PATH" during installation)
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [*] Creating local virtual environment (.venv)...
  %PY_CMD% -m venv .venv
)

echo [*] Installing/updating dependencies in .venv...
.venv\Scripts\python.exe -m pip install -q --upgrade pip
.venv\Scripts\python.exe -m pip install -q -r requirements.txt

where ollama >nul 2>nul
if %errorlevel% equ 0 (
  if "%OLLAMA_MODEL%"=="" set OLLAMA_MODEL=gemma3:4b
  set OLLAMA_ORIGINS=*
  set BOSI_AI_PROVIDER=ollama
  set OLLAMA_URL=http://localhost:11434
  echo [*] Ollama detected! Checking model "%OLLAMA_MODEL%"...
  ollama pull %OLLAMA_MODEL%
) else (
  echo [i] Ollama not installed yet - starting Bosi in Local mode.
  echo     You can click "AI ฟรีในเครื่อง (WebLLM)" in the browser OR install Ollama from https://ollama.com/download
)

echo.
echo [OK] Bosi Local Server is running at http://localhost:8765
echo     Database saved locally in: data\bosi.db
echo     Press Ctrl+C to stop.
echo.
start "" http://localhost:8765
.venv\Scripts\python.exe -m uvicorn backend.server:app --host 127.0.0.1 --port 8765
