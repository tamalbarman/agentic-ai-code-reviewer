#!/usr/bin/env bash
set -euo pipefail

echo "Creating virtual environment in ./venv..."
python3 -m venv venv

echo "Activating virtual environment and installing dependencies..."
# shellcheck disable=SC1091
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example. Please add your GITHUB_TOKEN in .env."
else
  echo ".env already exists; skipping copy."
fi

echo ""
echo "Setup complete! Next steps:"
echo "  1. Edit .env and set GITHUB_TOKEN (if reviewing GitHub PRs)"
echo "  2. Start Ollama: ollama serve && ollama pull qwen2.5:3b"
echo "  3. Run: source venv/bin/activate && python main.py --repo OWNER/REPO --pr 1"
