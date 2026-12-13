#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mac 资源站聚合采集器：抓取 5 个站的列表页，归一化为 items.json"""
import html
import json
import os
import re
import time
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "raw")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

SITES = {
    "imacos":   "黑苹果屋",
    "xclient":  "精品MAC应用",
    "torrentmac": "Mac Torrents",
    "appstorrent": "appstorrent",
    "macked":   "MacKed",
}


def get(url, cache_name=None, force=False):
    """用 curl 子进程抓取（urllib 在长响应上会 IncompleteRead）。"""
    if cache_name:
        p = os.path.join(RAW, cache_name)
        if os.path.exists(p) and not force and os.path.getsize(p) > 5000:
            return open(p, encoding="utf-8", errors="ignore").read()
    if os.environ.get("ONLY_CACHE"):
        return ""
    for attempt in range(4):
        proc = subprocess.run(
            ["curl", "-sL", "--max-time", "40", "--compressed",
             "-A", UA,
             "-H", "Accept: text/html,application/xhtml+xml",
             "-H", "Accept-Language: zh-CN,zh;q=0.9,en;q=0.8,ru;q=0.7",
             url],
            capture_output=True)
        raw = proc.stdout
        if raw and len(raw) > 5000:
            txt = raw.decode("utf-8", "ignore")
            if cache_name:
                open(p, "w", encoding="utf-8").write(txt)
            return txt
        print(f"   ! retry{attempt+1} {url} ({len(raw)}B rc={proc.returncode})")
        time.sleep(2.5 * (attempt + 1))
    print("   ! fail", url)
    return ""


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def abs_url(base, u):
    if not u:
        return ""
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("http"):
        return u
    return base.rstrip("/") + "/" + u.lstrip("/")


# ---------------- imacos.top ----------------
def parse_imacos(h, page_url):
    out = []
    base = "https://imacos.top"
    parts = h.split('<div class="post grid grid-zz"')
    for p in parts[1:]:
        blk = p[:2200]
        m = re.search(r'<a href="([^"]+)"[^>]*title="([^"]*)"', blk)
        if not m:
            continue
        url, title = m.group(1), clean(m.group(2))
        img = re.search(r'<img[^>]+src="([^"]+)"[^>]*class="thumb"', blk)
        cat = re.search(r'<div class="cat"><a[^>]*>([^<]+)</a>', blk)
        date = re.search(r'<span class="time"><i[^>]*></i>\s*([\d-]+)', blk)
        views = re.search(r'<span class="views"><i[^>]*></i>\s*(\d+)', blk)
        exc = re.search(r'<div class="excerpt">(.*?)</div>', blk, re.S)
        arch = ver = None
        if exc:
            e = clean(exc.group(1))
            am = re.search(r"架构\s*(ARM|x86|Intel|通用[^\s]*)", e)
            arch = am.group(1) if am else None
            vm = re.search(r"版本\s*([\w.\-]+)", e)
            ver = vm.group(1) if vm else None
        catname = clean(cat.group(1)) if cat else ""
        out.append({
            "src": "imacos", "srcName": SITES["imacos"], "url": url, "title": title,
            "img": abs_url(base, img.group(1)) if img else "",
            "cat": catname,
            "type": "game" if "游戏" in catname else "app",
            "date": date.group(1) if date else "",
            "views": int(views.group(1)) if views else None,
            "arch": arch, "ver": ver, "mode": None, "size": None,
            "excerpt": clean(exc.group(1))[:160] if exc else "",
        })
    return out


# ---------------- xclient.info ----------------
XC_CAT = {"system":"系统工具","application":"应用软件","dev":"开发工具","network":"网络工具",
          "media":"影音工具","industry":"行业软件","design":"设计工具","safe":"安全工具",
          "games":"游戏","free":"免费专区"}


def parse_xclient(h, page_url, cat_hint=""):
    out = []
    base = "https://xclient.info"
    for li in re.split(r'<li class="col-6', h)[1:]:
        blk = li[:1800]
        m = re.search(r'<a href="(https://xclient\.info/(?:s|a)/[^"]+)"\s+title="([^"]*)"', blk)
        if not m:
            continue
        url, title = m.group(1), clean(m.group(2))
        img = re.search(r'<img class="lim-icon"[^>]*src="([^"]+)"', blk)
        t = re.sub(r"^\[[^\]]*\]\s*", "", title)
        out.append({
            "src": "xclient", "srcName": SITES["xclient"], "url": url, "title": t,
            "img": abs_url(base, img.group(1)) if img else "",
            "cat": XC_CAT.get(cat_hint, cat_hint),
            "type": "game" if cat_hint in ("games", "游戏") else "app",
            "date": "", "views": None,
            "arch": None, "ver": None, "mode": None, "size": None,
            "excerpt": "",
        })
    return out


# ---------------- torrentmac.net ----------------
def parse_torrentmac(h, page_url):
    out = []
    base = "https://www.torrentmac.net"
    for blk in re.split(r'<a class="torrentmac-top-post-card"', h)[1:]:
        blk = blk[:1400]
        m = re.search(r'href="([^"]+)"', blk)
        if not m:
            continue
        url = m.group(1)
        title = re.search(r'class="torrentmac-top-post-card__title">([^<]+)<', blk)
        img = re.search(r'<img[^>]+src="([^"]+)"', blk)
        cat = re.search(r'class="torrentmac-top-post-card__category">([^<]+)<', blk)
        dl = re.search(r'class="torrentmac-top-post-card__downloads"[^>]*>.*?([\d,]+)\s*<', blk, re.S)
        dt = re.search(r'<time[^>]*datetime="([\d-]+)"', blk)
        catname = clean(cat.group(1)) if cat else ""
        out.append({
            "src": "torrentmac", "srcName": SITES["torrentmac"],
            "url": abs_url(base, url),
            "title": clean(title.group(1)) if title else clean(url.rsplit("/", 2)[-2]),
            "img": abs_url(base, img.group(1)) if img else "",
            "cat": catname,
            "type": "game" if re.search(r"games?", catname, re.I) else "app",
            "date": dt.group(1) if dt else "",
            "views": None,
            "arch": None, "ver": None, "mode": None, "size": None,
            "downloads": int(dl.group(1).replace(",", "")) if dl else None,
            "excerpt": "",
        })
    # 网格卡片结构（分类页）
    for blk in re.split(r'<a class="tm-gh-card__cover"', h)[1:]:
        blk = blk[:3200]
        m = re.search(r'href="([^"]+)"', blk)
        if not m:
            continue
        url = m.group(1)
        t = re.search(r'class="post-title"><a[^>]*>([^<]+)<', blk)
        if not t:
            t = re.search(r'<a href="[^"]+"\s+title="([^"]+)"\s+class="home-thumb"', blk)
        img = re.search(r'<img src="([^"]+)"', blk)
        cats = re.findall(r'rel="category tag">([^<]+)<', blk)
        dt = re.search(r'<time datetime="([\d-]+)"', blk)
        size = re.search(r'class="tm-gh-card__size">([^<]+)<', blk)
        tags = re.findall(r'class="tm-gh-card__tag[^"]*">(?:<i[^>]*></i>\s*)?([^<]+)<', blk)
        catname = ", ".join(dict.fromkeys(clean(c) for c in cats)) if cats else ""
        out.append({
            "src": "torrentmac", "srcName": SITES["torrentmac"],
            "url": abs_url(base, url),
            "title": clean(t.group(1)) if t else clean(url.rstrip("/").rsplit("/", 1)[-1]),
            "img": abs_url(base, img.group(1)) if img else "",
            "cat": catname,
            "type": "game" if re.search(r"games?|Игры", catname, re.I) else "app",
            "date": dt.group(1) if dt else "",
            "views": None,
            "arch": "Apple Silicon" if any("Apple Silicon" in x for x in tags) else None,
            "ver": None, "mode": None,
            "size": clean(size.group(1)) if size else None,
            "downloads": None,
            "excerpt": ", ".join(clean(x) for x in tags)[:120],
        })
    # 分页列表结构：<main id="main"> 内 <article id="post-N">
    mm = re.search(r'<main id="main".*?</main>', h, re.S)
    if mm:
        for blk in re.split(r'<article id="post-\d+"', mm.group(0))[1:]:
            blk = blk[:3000]
            a = re.search(r'<a href="([^"]+)"\s+title="([^"]+)"\s+class="home-thumb"', blk)
            if not a:
                continue
            url, title = a.group(1), a.group(2)
            img = re.search(r'<img[^>]+src="([^"]+)"', blk)
            cats = re.findall(r'rel="category tag">([^<]+)<', blk)
            dt = re.search(r'<time[^>]*datetime="([\d-]+)"', blk)
            catname = ", ".join(dict.fromkeys(clean(c) for c in cats)) if cats else ""
            out.append({
                "src": "torrentmac", "srcName": SITES["torrentmac"],
                "url": abs_url(base, url),
                "title": clean(title),
                "img": abs_url(base, img.group(1)) if img else "",
                "cat": catname,
                "type": "game" if re.search(r"games?|Игры", catname, re.I) else "app",
                "date": dt.group(1) if dt else "",
                "views": None, "arch": None, "ver": None, "mode": None,
                "size": None, "downloads": None, "excerpt": "",
            })
    return out


# ---------------- appstorrent.ru ----------------
def parse_appstorrent(h, page_url, kind="app"):
    out = []
    base = "https://appstorrent.ru"
    for blk in re.split(r'<article class="[a-z]*-item', h)[1:]:
        blk = blk[:2800]
        m = re.search(r'<a href="(/[^"]+\.html)"', blk)
        if not m:
            continue
        url = m.group(1)
        h2 = re.search(r'<h2 class="body-2">([^<]+)</h2>', blk)
        img = re.search(r'<img[^>]+src="(/uploads/[^"]+)"', blk)
        tags = re.findall(r'<a href="/(?:games|programs|plugins)/[^"]*">([^<]+)</a>', blk)
        ver = re.search(r'class="caption-1 version">([^<]+)<', blk)
        arch = re.search(r'class="caption-1 architecture">([^<]+)<', blk)
        size = re.search(r'title="Размер файлов: ([^"]+)"', blk)
        dt = re.search(r'class="caption-1 date">([^<]+)<', blk)
        v = clean(ver.group(1)) if ver else ""
        mode = "Wineskin" if "Wineskin" in v else ("Native" if "Native" in v else None)
        catname = " / ".join(dict.fromkeys(clean(t) for t in tags)) if tags else (
            "Игры" if kind == "game" else ("Плагины" if kind == "plugin" else "Программы"))
        out.append({
            "src": "appstorrent", "srcName": SITES["appstorrent"],
            "url": abs_url(base, url),
            "title": clean(h2.group(1)) if h2 else "",
            "img": abs_url(base, img.group(1)) if img else "",
            "cat": catname,
            "type": "game" if kind == "game" else ("plugin" if kind == "plugin" else "app"),
            "date": clean(dt.group(1)) if dt else "",
            "views": None,
            "arch": clean(arch.group(1)) if arch else None,
            "ver": re.sub(r"\s*\[[^\]]+\]", "", v) or None,
            "mode": mode,
            "size": clean(size.group(1)) if size else None,
            "excerpt": "",
        })
    return out


# ---------------- macked.app ----------------
def parse_macked(h, page_url):
    out = []
    base = "https://macked.app"
    for blk in re.split(r'<posts class="posts-item ajax-item card">', h)[1:]:
        blk = blk[:6000]
        m = re.search(r'<a href="(https://macked\.app/[^"]+\.html)"', blk)
        if not m:
            continue
        url = m.group(1)
        img = re.search(r'data-src="([^"]+)"', blk)
        alt = re.search(r'alt="([^"]*)"', blk)
        attrs = dict(re.findall(
            r'class="attr-key[^"]*">([^<]+)</span><span class="attr-value">(.*?)</span>', blk, re.S))
        title = ""
        ttip = re.search(r'data-tippy-content=\'([^\']*)\'', blk)
        meta = {}
        if ttip:
            pair = re.findall(r'attr-key[^"]*">([^<]+)</span><span class="attr-value">(.*?)</span>',
                              ttip.group(1), re.S)
            meta = {clean(k): clean(v) for k, v in pair}
        name = meta.get("软件名称", "")
        ver = meta.get("软件版本", "")
        cat = meta.get("软件类别", "")
        title = (name + (" " + ver if ver else "")).strip() or clean(alt.group(1) if alt else "")
        title = re.sub(r"\s*-\s*MacKed.*$", "", title)
        out.append({
            "src": "macked", "srcName": SITES["macked"],
            "url": url, "title": title,
            "img": abs_url(base, img.group(1)) if img else "",
            "cat": cat,
            "type": "game" if re.search(r"游戏|game", cat, re.I) else "app",
            "date": "",
            "views": None,
            "arch": None, "osver": meta.get("系统要求"),
            "ver": ver or None,
            "mode": meta.get("激活方式"),
            "size": meta.get("文件大小"),
            "lang": meta.get("软件语言"),
            "excerpt": "",
        })
    return out


# ---------------- 任务表 ----------------
JOBS = [
    ("https://imacos.top/", "imacos_p1.html", parse_imacos, {}),
    ("https://imacos.top/category/rjyy/page/2/", "imacos_rjyy2.html", parse_imacos, {}),
    ("https://imacos.top/category/rjyy/page/3/", "imacos_rjyy3.html", parse_imacos, {}),
    ("https://imacos.top/category/rjyy/yx/page/2/", "imacos_yx2.html", parse_imacos, {}),
    ("https://imacos.top/category/rjyy/yx/page/3/", "imacos_yx3.html", parse_imacos, {}),
    ("https://imacos.top/category/rjyy/yx/page/4/", "imacos_yx4.html", parse_imacos, {}),
] + [
    (f"https://xclient.info/s/c/{c}/", f"xc_{c}.html", parse_xclient, {"cat_hint": c})
    for c in ["system", "application", "dev", "network", "media", "industry", "design", "safe", "games", "free"]
] + [
    (f"https://www.torrentmac.net/page/{n}/", f"tm_p{n}.html", parse_torrentmac, {})
    for n in range(3, 8)
] + [
    (f"https://www.torrentmac.net/category/games/page/{n}/", f"tm_games{n}.html", parse_torrentmac, {})
    for n in range(1, 4)
] + [
    (f"https://appstorrent.ru/{k}/page/{n}/", f"as_{k}{n}.html", parse_appstorrent, {"kind": kk})
    for k, kk, pages in [("programs","app",(2,3)),("games","game",(2,3)),("plugins","plugin",(2,))]
    for n in pages
] + [
    ("https://appstorrent.ru/programs/", "as_programs.html", parse_appstorrent, {"kind": "app"}),
    ("https://appstorrent.ru/games/", "as_games.html", parse_appstorrent, {"kind": "game"}),
    ("https://appstorrent.ru/plugins/", "as_plugins.html", parse_appstorrent, {"kind": "plugin"}),
] + [
    (f"https://macked.app/programs/page/{n}", f"mk_p{n}.html", parse_macked, {})
    for n in range(2, 9)
]



GROUP_MAP = [
    ("系统",   ["系统", "system", "утилит", "обслуж", "clean", "菜单栏", "menu bar",
                "finder", "dock", "буфер", "челка", "notch", "менеджеры окон", "твик"]),
    ("开发",   ["开发", "dev", "программ", "код", "coding", "数据库", "sql", "терминал",
                "terminal", "git", "api", "ide"]),
    ("设计",   ["设计", "design", "график", "дизайн", "иллюстр", "3d", "render", "photo"]),
    ("影音",   ["媒体", "影音", "media", "видео", "аудио", "daw", "music", "sound", "фото",
                "видео", "audio", "video", "photograph"]),
    ("办公",   ["办公", "office", "pdf", "документ", "word", "excel", "note", "планирован",
                "организац"]),
    ("网络",   ["网络", "network", "vpn", "browser", "браузер", "ftp", "сеть", "internet"]),
    ("安全",   ["安全", "safe", "security", "парол", "password", "protect"]),
    ("效率",   ["效率", "effective", "автоматиз", "productiv", "time"]),
    ("装机",   ["opencore", "clover", "装机", "黑苹果", "hackintosh", "恢复版"]),
    ("阅读",   ["书籍", "阅读", "book", "reader"]),
    ("应用",   ["应用软件", "application", "лаунчер", "app"]),
]


def classify(it):
    if it["type"] == "game":
        return "游戏"
    if it["type"] == "plugin":
        return "插件"
    c = (it.get("cat") or "").lower()
    t = " ".join(str(it.get(k) or "") for k in ("title", "excerpt")).lower()
    for name, kws in GROUP_MAP:
        if any(k in c for k in kws):
            return name
    for name, kws in GROUP_MAP:
        if any(k in t for k in kws):
            return name
    return "其他"


def _fix_img(items):
    for it in items:
        if it.get("img"): it["img"] = html.unescape(it["img"])
    return items


def main():
    all_items = []
    for url, cache, fn, kw in JOBS:
        print(f"-> {url}")
        h = get(url, cache)
        if not h:
            continue
        items = fn(h, url, **kw)
        print(f"   {len(items)} items")
        all_items.extend(items)
        time.sleep(1.6)

    # 去重（按 URL）
    seen, uniq = set(), []
    for it in all_items:
        if not it.get("url") or not it.get("title"):
            continue
        k = it["url"]
        if k in seen:
            continue
        seen.add(k)
        it["id"] = str(abs(hash(k)) % (10 ** 10))
        uniq.append(it)

    for it in uniq:
        it.setdefault("downloads", None)
        it.setdefault("lang", None)
        it.setdefault("osver", None)
        it["group"] = classify(it)
    _fix_img(uniq)

    out = os.path.join(ROOT, "data.json")
    json.dump(uniq, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from collections import Counter
    print("\nTOTAL", len(uniq))
    print("by src ", Counter(i["src"] for i in uniq))
    print("by type", Counter(i["type"] for i in uniq))
    print("saved ->", out)


if __name__ == "__main__":
    main()
