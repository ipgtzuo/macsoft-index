#!/bin/bash
# 等网络恢复后自动抓 torrentmac 的 magnet，然后重新分片。
cd "$(dirname "$0")" || exit 1
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
for i in $(seq 1 80); do          # 最多等 2 小时
  code=$(curl -sS -o /dev/null -w "%{http_code}" --max-time 8 -A "$UA" "https://torrentmac.net/" 2>/dev/null)
  if [ "$code" = "200" ]; then
    echo "[$(date +%H:%M:%S)] 网络已恢复，开始抓 magnet"
    python3 -u enrich_tm.py
    python3 shard.py
    echo "[$(date +%H:%M:%S)] 抓完并已重新分片"
    exit 0
  fi
  sleep 90
done
echo "[$(date +%H:%M:%S)] 等待超时，未抓到"
