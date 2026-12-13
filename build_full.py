#!/usr/bin/env python3
"""全量抓取：先探测各站分页总数，再并发抓所有列表页，输出完整 data.json。"""
import re, sys, time, json, os
from concurrent.futures import ThreadPoolExecutor
import fetch as F

UA = F.UA

def maxpage(html, pat):
    v = [int(x.replace(",", "")) for x in re.findall(pat, html) if x.replace(",", "").isdigit()]
    return max(v) if v else 0

def probe(url, pat, fallback):
    h = F.get(url, None)
    if not h:
        print(f"  ! 探测失败 {url} -> 用 {fallback}")
        return fallback
    n = maxpage(h, pat)
    print(f"  {url} -> {n or fallback} 页")
    return n or fallback

print("探测分页…")
P_AS = r'/(?:games|programs|plugins)/page/(\d+)/'
as_games = probe("https://appstorrent.ru/games/", P_AS, 59)
as_progs = probe("https://appstorrent.ru/programs/", P_AS, 32)
as_plugs = probe("https://appstorrent.ru/plugins/", P_AS, 35)
im_app = probe("https://imacos.top/category/rjyy/", r'/category/rjyy/page/(\d+)/', 421)
im_game = probe("https://imacos.top/category/rjyy/yx/", r'/category/rjyy/yx/page/(\d+)/', 125)
mk_n = probe("https://macked.app/programs", r'class="page-numbers"[^>]*>\s*(\d+)', 179)
def wpprobe(url, fallback):
    """WordPress 分页：只在 nav.pagination 块内找页码。"""
    h = F.get(url, None)
    if not h:
        print(f"  ! 探测失败 {url} -> 用 {fallback}"); return fallback
    m = re.search(r'<nav class="navigation pagination".*?</nav>', h, re.S)
    n = maxpage(m.group(0) if m else "", r'/page/([0-9,]+)/')
    print(f"  {url} -> {n or fallback} 页"); return n or fallback
tm_g = wpprobe("https://www.torrentmac.net/category/games/", 12)
tm_h = min(wpprobe("https://www.torrentmac.net/", 1457), 508)   # 509+ 返回 403

JOBS = []
def add(url, cache, fn, kw, tag):
    JOBS.append((url, cache, fn, kw, tag))

# xclient：无分页，10 个分类各 1 页
for c in ["system","application","dev","network","media","industry","design","safe","games","free"]:
    add(f"https://xclient.info/s/c/{c}/", f"xc_{c}.html", F.parse_xclient, {"cat_hint": c}, "xclient")

# torrentmac：全站 + games 分类
for n in range(1, tm_h + 1):
    u = "https://www.torrentmac.net/" if n == 1 else f"https://www.torrentmac.net/page/{n}/"
    add(u, f"tm_p{n}.html", F.parse_torrentmac, {}, "torrentmac")
for n in range(1, tm_g + 1):
    u = "https://www.torrentmac.net/category/games/" if n == 1 else f"https://www.torrentmac.net/category/games/page/{n}/"
    add(u, f"tm_games{n}.html", F.parse_torrentmac, {}, "torrentmac")

# imacos：软件 + 游戏全部分页
for n in range(1, im_app + 1):
    u = "https://imacos.top/category/rjyy/" if n == 1 else f"https://imacos.top/category/rjyy/page/{n}/"
    add(u, f"im_{n}.html", F.parse_imacos, {}, "imacos")
for n in range(1, im_game + 1):
    u = "https://imacos.top/category/rjyy/yx/" if n == 1 else f"https://imacos.top/category/rjyy/yx/page/{n}/"
    add(u, f"imx_{n}.html", F.parse_imacos, {}, "imacos")

# appstorrent：games / programs / plugins 全部分页
for k, kk, pages in [("games","game",as_games),("programs","app",as_progs),("plugins","plugin",as_plugs)]:
    for n in range(1, pages + 1):
        u = f"https://appstorrent.ru/{k}/" if n == 1 else f"https://appstorrent.ru/{k}/page/{n}/"
        add(u, f"as_{k}{n}.html", F.parse_appstorrent, {"kind": kk}, "appstorrent")

# macked
for n in range(1, mk_n + 1):
    u = "https://macked.app/programs" if n == 1 else f"https://macked.app/programs/page/{n}"
    add(u, f"mk_p{n}.html", F.parse_macked, {}, "macked")

print(f"\n共 {len(JOBS)} 个列表页待抓\n")

FAIL = {}
DEAD = set()

def work(job):
    url, cache, fn, kw, tag = job
    if tag in DEAD:
        return tag, []
    try:
        h = F.get(url, cache)
        if not h:
            FAIL[tag] = FAIL.get(tag, 0) + 1
            if FAIL[tag] > 12:
                DEAD.add(tag)
                print(f"  !! {tag} 连续失败 {FAIL[tag]} 次，跳过该站剩余页")
            return tag, []
        items = fn(h, url, **kw)
        return tag, items
    except Exception as e:
        print(f"  ! ERR {url}: {e}")
        return tag, []

all_items, stat = [], {}
t0 = time.time()
with ThreadPoolExecutor(max_workers=6) as ex:
    for i, (tag, items) in enumerate(ex.map(work, JOBS), 1):
        all_items.extend(items)
        stat[tag] = stat.get(tag, 0) + len(items)
        if i % 50 == 0 or i == len(JOBS):
            print(f"  [{i}/{len(JOBS)}] {time.time()-t0:.0f}s  已收 {len(all_items)}")
print("\n按来源:", stat)

# 去重
seen, uniq = set(), []
for it in all_items:
    if not it.get("url") or not it.get("title"):
        continue
    k = it["url"]
    if k in seen:
        continue
    seen.add(k); it["id"] = str(abs(hash(k)) % (10**10)); uniq.append(it)

for it in uniq:
    it.setdefault("downloads", None); it.setdefault("lang", None); it.setdefault("osver", None)
    it["group"] = F.classify(it)
F._fix_img(uniq)

json.dump(uniq, open("data.json","w",encoding="utf-8"), ensure_ascii=False, separators=(",",":"))
from collections import Counter
print("\nTOTAL", len(uniq))
print("by src ", Counter(i["src"] for i in uniq))
print("by type", Counter(i["type"] for i in uniq))
print("size", os.path.getsize("data.json")//1024, "KB")
