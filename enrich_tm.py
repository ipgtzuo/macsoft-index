#!/usr/bin/env python3
"""抓 torrentmac 详情页的 magnet / .torrent，写回 dl 字段。

用法：
  python3 enrich_tm.py            # 抓全部缺 magnet 的条目
  python3 enrich_tm.py --limit 50 # 先试 50 条
缓存：raw/tm/<hash>.html，可断点续跑。
"""
import hashlib, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
CACHE = "raw/tm"
os.makedirs(CACHE, exist_ok=True)

MAGNET = re.compile(r'magnet:\?xt=urn:btih:[A-Za-z0-9]+(?:&[^"\'<>\s]*)?')
TORRENT_HREF = re.compile(r'href="(https?://[^"]+\.torrent[^"]*)"', re.I)
TORRENT_REL = re.compile(r'href="(/[^"]*\.torrent[^"]*)"', re.I)
DL_BTN = re.compile(r'href="([^"]*(?:download|torrent)[^"]*)"[^>]*>\s*(?:Download|Скачать|Torrent)', re.I)


def cname(url):
    return hashlib.md5(url.encode()).hexdigest()[:16] + ".html"


def get(url, force=False):
    f = os.path.join(CACHE, cname(url))
    if os.path.exists(f) and os.path.getsize(f) > 500 and not force:
        return open(f, encoding="utf-8", errors="ignore").read()
    for _ in range(2):
        r = subprocess.run(["curl", "-sL", "--max-time", "35", "--compressed",
                            "-A", UA, url], capture_output=True)
        h = r.stdout.decode("utf-8", "ignore")
        if len(h) > 500:
            open(f, "w", encoding="utf-8").write(h)
            return h
        time.sleep(0.5)
    return ""


def parse(h):
    if not h:
        return None
    m = MAGNET.search(h)
    if m:
        return {"kind": "magnet", "url": m.group(0)}
    for rx in (TORRENT_HREF, TORRENT_REL):
        t = rx.search(h)
        if t:
            u = t.group(1)
            if u.startswith("/"):
                u = "https://torrentmac.net" + u
            return {"kind": "torrent", "url": u}
    b = DL_BTN.search(h)
    if b:
        u = b.group(1)
        if u.startswith("/"):
            u = "https://torrentmac.net" + u
        return {"kind": "page", "url": u}
    return None


def main():
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])

    d = json.load(open("data.json", encoding="utf-8"))
    todo = [i for i in d if i.get("src") == "torrentmac" and not (i.get("dl") or {}).get("n")]
    print(f"torrentmac 待抓 {len(todo)} / 总 {len([i for i in d if i.get('src')=='torrentmac'])}")
    if limit:
        todo = todo[:limit]

    stat = {"magnet": 0, "torrent": 0, "page": 0, "none": 0}
    t0 = time.time()

    def work(it):
        h = get(it["url"])
        return it, parse(h)

    done = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(work, it) for it in todo]
        for fu in as_completed(futs):
            it, r = fu.result()
            done += 1
            if not r:
                stat["none"] += 1
            else:
                stat[r["kind"]] += 1
                label = "Magnet" if r["kind"] == "magnet" else "Torrent"
                it["dl"] = {"n": 1, "variants": [{"label": "BT 下载", "links": [
                    {"host": label, "url": r["url"], "text": "Download"}]}]}
            if done % 200 == 0:
                print(f"  [{done}/{len(todo)}] {stat} {time.time()-t0:.0f}s")

    json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("完成", stat, f"{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
