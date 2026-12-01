@echo off
chcp 65001 >nul
echo ============================================================
echo   Bosi AI Desk Robot + Ollama (Free Local AI - No Monthly Fee)
echo ============================================================
echo.

where ollama >nul 2>nul
if %errorlevel% neq 0 (
  echo [!] Ollama not found! Please download and install from:
  echo     https://ollama.com/download
  pause
  exit /b 1
)

if "%OLLAMA_MODEL%"=="" set OLLAMA_MODEL=gemma3:4b
set OLLAMA_ORIGINS=*
set BOSI_AI_PROVIDER=ollama
set OLLAMA_URL=http://localhost:11434

echo [*] Ensuring Ollama model "%OLLAMA_MODEL%" is ready...
ollama pull %OLLAMA_MODEL%

echo [*] Installing Python requirements (first run only)...
python -m pip install -q -r requirements.txt

echo.
echo [OK] Starting Bosi on http://localhost:8765 with Ollama (%OLLAMA_MODEL%)
echo     Press Ctrl+C to stop.
echo.
start "" http://localhost:8765
python -m uvicorn backend.server:app --host 127.0.0.1 --port 8765
