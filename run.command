#!/bin/bash
# Reddit Scraper launcher for macOS — double-click this file to run.
cd "$(dirname "$0")"

echo "=============================="
echo "  Reddit Scraper"
echo "=============================="

# Check that Python 3 is installed
if ! command -v python3 >/dev/null 2>&1; then
    echo ""
    echo "Python 3 is not installed."
    echo "Install it from https://www.python.org/downloads/ and run this again."
    read -p "Press Enter to close..."
    exit 1
fi

# First run: create a private environment and install dependencies
if [ ! -d ".venv" ]; then
    echo ""
    echo "First-time setup: installing dependencies (this can take a few minutes)..."
    python3 -m venv .venv || { read -p "Setup failed. Press Enter to close..."; exit 1; }
    ./.venv/bin/pip install --upgrade pip >/dev/null
    ./.venv/bin/pip install -r requirements.txt || { read -p "Install failed. Press Enter to close..."; exit 1; }
    echo "Setup complete."
fi

echo ""
./.venv/bin/python reddit_scraper.py

echo ""
read -p "Finished. Press Enter to close this window..."
