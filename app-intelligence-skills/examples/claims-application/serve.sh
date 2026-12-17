#!/usr/bin/env bash
# Serve the mock Claims Portal at http://localhost:8765/app/ (add ?v=2 for the drifted release).
cd "$(dirname "$0")" && exec python3 -m http.server "${PORT:-8765}" --bind 127.0.0.1
