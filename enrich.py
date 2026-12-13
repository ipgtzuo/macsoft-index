#!/usr/bin/env python3
"""深度抓取 appstorrent.ru 详情页，提取真实下载地址（MediaFire / Mail.ru 等）。

用法：
  python3 enrich.py            # 增量抓取缺失的详情页，然后写回 data.json
  python3 enrich.py --limit 20 # 只处理前 20 条（调试）
  python3 enrich.py --refresh  # 忽略缓存重新抓

缓存：raw/detail/<post-id>.html，可断点续跑。
"""
import html as H
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.abspath(__file__))
DETAIL_DIR = os.path.join(ROOT, "raw", "detail")
DATA = os.path.join(ROOT, "data.json")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

# 下载站主机名映射（命中顺序即优先级）
HOSTMAP = [
    ("mediafire.com", "MediaFire"),
    ("cloud.mail.ru", "Mail.ru"),
    ("drive.google", "Google Drive"),
    ("mega.nz", "MEGA"),
    ("disk.yandex", "Яндекс.Диск"),
    ("dropbox.com", "Dropbox"),
    ("1drv.ms", "OneDrive"),
    ("pixeldrain.com", "PixelDrain"),
    ("gofile.io", "GoFile"),
]
# 不是下载地址的域（截图 CDN、广告、社交）
SKIP = ("appstorrent.ru", "vkuserphoto", "userapi.com", "vk.com", "tailvpn",
        "freedownloadmanager", "t.me", "telegram", "youtube", "youtu.be",
        "discord", "patreon", "boosty", "donationalerts")


# 下载主机偏好顺序：直链 dmg 优先
PREF = ["MediaFire", "Google Drive", "MEGA", "PixelDrain", "GoFile",
        "Яндекс.Диск", "Dropbox", "OneDrive", "Mail.ru"]


def sort_links(links):
    def key(l):
        return PREF.index(l["host"]) if l["host"] in PREF else 99
    return sorted(links, key=key)


def strip(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def host_of(u):
    for key, name in HOSTMAP:
        if key in u:
            return name
    return None  # 未知主机不算下载源


def curl(url, out, tries=3):
    for i in range(tries):
        r = subprocess.run(
            ["curl", "-sL", "--max-time", "45", "--compressed", "-A", UA,
             "-e", "https://appstorrent.ru/", url, "-o", out, "-w", "%{http_code}"],
            capture_output=True, text=True)
        code = (r.stdout or "").strip()
        if code == "200" and os.path.exists(out) and os.path.getsize(out) > 20000:
            return True
        time.sleep(2.5 * (i + 1))
    if os.path.exists(out) and os.path.getsize(out) < 20000:
        os.remove(out)
    return False


def split_info_blocks(h):
    """把 mоb-block-info 区域按 info-block 切块，避免跨块取值。"""
    out = {}
    parts = re.split(r'<div class="info-block[^"]*">', h)
    for p in parts[1:]:
        m = re.match(r'\s*<span class="body-2 gray">([^<]{2,40})</span>(.*?)(?=<div class="(?:info-block|btn-block)|<div class="mob-block-info"|\Z)', p, re.S)
        if not m:
            continue
        label = strip(m.group(1))
        val = strip(re.sub(r'<a [^>]*>|</a>', ' ', m.group(2)))
        val = re.sub(r'\s+', ' ', val).strip(' ,')
        if label and val:
            out.setdefault(label, val[:160])
    return out


def parse_detail(h):
    d = {}
    m = re.search(r'itemprop="softwareVersion">([^<]+)<', h)
    d["ver"] = strip(m.group(1)) if m else None
    m = re.search(r'marker--build">([^<]+)<', h)
    d["build"] = strip(m.group(1)) if m else None

    info = split_info_blocks(h)
    d["lang"] = info.get("Язык интерфейса")
    d["voices"] = info.get("Языки озвучки")
    d["activation"] = info.get("Активация (RG)")
    d["dev"] = info.get("Разработчик")
    d["released"] = info.get("Дата выхода")
    d["tested"] = info.get("Протестировано")
    d["compat"] = info.get("Совместимость")
    d["arch"] = info.get("Архитектура")

    m = re.search(r'Скачать бесплатно\s*\(([^)]{2,24})\)', h)
    d["size"] = m.group(1) if m else None

    # 下载变体：<div class="title_spoiler">…ShowOrHide('ID')>LABEL</a></div> <div id="ID" …>BODY</div>
    variants = []
    for m in re.finditer(
            r'<div class="title_spoiler">.*?ShowOrHide\(\'(\w+)\'\)">([^<]{2,120})</a>\s*</div>\s*'
            r'<div id="\1"[^>]*>(.*?)</div>', h, re.S):
        label, body = strip(m.group(2)), m.group(3)
        links, seen = [], set()
        for a in re.finditer(r'<a\s+href="(https?://[^"]+)"[^>]*>([^<]*)</a>', body):
            url = H.unescape(a.group(1))
            if any(s in url for s in SKIP):
                continue
            host = host_of(url)
            if not host or url in seen:
                continue
            seen.add(url)
            links.append({"host": host, "url": url, "text": strip(a.group(2)) or "Скачать"})
        if links:
            variants.append({"label": label, "links": sort_links(links)})

    # 兜底：整页扫一遍已知网盘
    if not variants:
        links, seen = [], set()
        for a in re.finditer(r'<a\s+href="(https?://[^"]+)"', h):
            url = H.unescape(a.group(1))
            if any(s in url for s in SKIP):
                continue
            host = host_of(url)
            if host and url not in seen:
                seen.add(url)
                links.append({"host": host, "url": url, "text": "Скачать"})
        if links:
            variants.append({"label": "默认", "links": sort_links(links)})

    d["variants"] = variants
    d["n_links"] = sum(len(v["links"]) for v in variants)
    d["hosts"] = sorted({l["host"] for v in variants for l in v["links"]})

    m = re.search(r'<div class="body-2 blockreadmore body-content">(.*?)</div>', h, re.S)
    d["about"] = strip(m.group(1))[:500] if m else None
    return d


def post_id(url):
    m = re.search(r'/(\d+)-[^/]+\.html', url)
    return m.group(1) if m else re.sub(r'\W+', '_', url)[-40:]


def main():
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    refresh = "--refresh" in sys.argv
    parse_only = "--parse-only" in sys.argv
    os.makedirs(DETAIL_DIR, exist_ok=True)

    data = json.load(open(DATA, encoding="utf-8"))
    targets = [it for it in data if it.get("src") == "appstorrent"]
    if limit:
        targets = targets[:limit]
    print(f"待处理 {len(targets)} 条 appstorrent 详情页")

    workers = 4
    if "--workers" in sys.argv:
        workers = max(1, int(sys.argv[sys.argv.index("--workers") + 1]))

    def fetch_one(it):
        pid = post_id(it["url"])
        path = os.path.join(DETAIL_DIR, f"{pid}.html")
        cached = os.path.exists(path) and os.path.getsize(path) > 20000
        if cached and not refresh:
            return it, path, "cache"
        if parse_only:
            return it, path, "fail"
        ok = curl(it["url"], path)
        time.sleep(0.4)
        return it, path, ("net" if ok else "fail")

    ok = miss = skip = 0
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for it, path, how in ex.map(fetch_one, targets):
            done += 1
            if how == "fail":
                miss += 1
                print(f"  [{done}/{len(targets)}] ✗ {post_id(it['url'])} 抓取失败", flush=True)
                continue
            if how == "cache":
                skip += 1
            try:
                d = parse_detail(open(path, encoding="utf-8", errors="ignore").read())
            except Exception as e:                   # noqa: BLE001
                miss += 1
                print(f"  [{done}/{len(targets)}] ✗ 解析异常 {e}", flush=True)
                continue
            it_dl = {
                "size": d["size"], "hosts": d["hosts"], "n": d["n_links"],
                "variants": d["variants"],
            }
            it["dl"] = it_dl
            for k in ("ver", "arch", "lang", "activation", "dev", "released",
                      "tested", "compat", "about"):
                if d.get(k) and not it.get(k):
                    it[k] = d[k]
            if d.get("build"):
                it["build"] = d["build"]
            if d["n_links"]:
                ok += 1
            else:
                miss += 1
            if done % 25 == 0 or done == len(targets):
                print(f"  [{done}/{len(targets)}] 有链接 {ok} / 无链接 {miss} / 缓存命中 {skip}", flush=True)

    json.dump(data, open(DATA, "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    tot = sum(it.get("dl", {}).get("n", 0) for it in data if it.get("src") == "appstorrent")
    have = sum(1 for it in data if it.get("src") == "appstorrent" and it.get("dl", {}).get("n"))
    print(f"\n完成：{have} 条有下载链接，共 {tot} 个直链 → {DATA}")


if __name__ == "__main__":
    main()
