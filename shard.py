#!/usr/bin/env python3
"""把 data.json 切成 data/meta.json + data/pN.json，供前端按需加载。"""
import json, os, shutil
from collections import Counter

PER = 2500
d = json.load(open("data.json", encoding="utf-8"))
out = "data"
if os.path.isdir(out):
    shutil.rmtree(out)
os.makedirs(out)

byType = Counter(i["type"] for i in d)
bySrc = Counter(i["src"] for i in d)
byGroup = Counter(i.get("group") or "其他" for i in d)
srcName = {}
for i in d:
    srcName.setdefault(i["src"], i.get("srcName") or i["src"])
nDl = sum(1 for i in d if i.get("dl", {}).get("n"))

for n, i in enumerate(range(0, len(d), PER)):
    chunk = d[i:i + PER]
    with open(f"{out}/p{n}.json", "w", encoding="utf-8") as f:
        json.dump(chunk, f, ensure_ascii=False, separators=(",", ":"))

meta = {
    "total": len(d), "per": PER, "shards": (len(d) + PER - 1) // PER,
    "byType": dict(byType), "bySrc": dict(bySrc), "byGroup": dict(byGroup),
    "srcName": srcName, "nDl": nDl,
}
with open(f"{out}/meta.json", "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False, separators=(",", ":"))
print("shards:", meta["shards"], "total:", len(d), "nDl:", nDl)
for f in sorted(os.listdir(out))[:2]:
    print(" ", f, os.path.getsize(f"{out}/{f}") // 1024, "KB")
