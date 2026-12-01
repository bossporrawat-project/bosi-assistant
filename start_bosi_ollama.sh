#!/usr/bin/env bash
set -euo pipefail

echo "============================================================"
echo "  Bosi AI Desk Robot + Ollama (Free Local AI - No Monthly Fee)"
echo "============================================================"

if ! command -v ollama >/dev/null 2>&1; then
  echo "[!] Ollama not found! Install from https://ollama.com/download"
  exit 1
fi

export OLLAMA_MODEL="${OLLAMA_MODEL:-gemma3:4b}"
export OLLAMA_ORIGINS="*"
export BOSI_AI_PROVIDER="ollama"
export OLLAMA_URL="${OLLAMA_URL:-http://localhost:11434}"

echo "[*] Pulling/checking Ollama model: ${OLLAMA_MODEL}..."
ollama pull "${OLLAMA_MODEL}"

echo "[*] Checking Python dependencies..."
python3 -m pip install -q -r requirements.txt

echo "[OK] Starting Bosi at http://localhost:8765 with Ollama (${OLLAMA_MODEL})"
python3 -m uvicorn backend.server:app --host 127.0.0.1 --port 8765
