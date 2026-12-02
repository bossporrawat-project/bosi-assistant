#!/usr/bin/env bash
set -euo pipefail

echo "============================================================"
echo "  Bosi AI Desk Robot - Local Edition (100% Free on Your PC)"
echo "============================================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[!] Python 3 not found! Please install Python 3 from https://www.python.org/downloads/"
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "[*] Creating local virtual environment (.venv)..."
  python3 -m venv .venv
fi

echo "[*] Installing/updating dependencies in .venv..."
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r requirements.txt

if command -v ollama >/dev/null 2>&1; then
  export OLLAMA_MODEL="${OLLAMA_MODEL:-gemma3:4b}"
  export OLLAMA_ORIGINS="*"
  export BOSI_AI_PROVIDER="ollama"
  export OLLAMA_URL="${OLLAMA_URL:-http://localhost:11434}"
  echo "[*] Ollama detected! Checking model: ${OLLAMA_MODEL}..."
  ollama pull "${OLLAMA_MODEL}"
else
  echo "[i] Ollama not installed yet - starting Bosi in Local mode."
  echo "    You can click WebLLM in the browser OR install Ollama from https://ollama.com/download"
fi

echo ""
echo "[OK] Bosi Local Server is running at http://localhost:8765"
echo "    Database saved locally in: data/bosi.db"
echo "    Press Ctrl+C to stop."
if command -v open >/dev/null 2>&1; then
  (sleep 2 && open "http://localhost:8765") &
elif command -v xdg-open >/dev/null 2>&1; then
  (sleep 2 && xdg-open "http://localhost:8765") &
fi

.venv/bin/python -m uvicorn backend.server:app --host 127.0.0.1 --port 8765
