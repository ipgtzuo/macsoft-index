#!/bin/bash
# 启动本地资源库：http://127.0.0.1:8808/
cd "$(dirname "$0")" || exit 1
PORT="${1:-8808}"
echo "→ http://127.0.0.1:${PORT}/index.html"
exec python3 -m http.server "$PORT" --bind 127.0.0.1
