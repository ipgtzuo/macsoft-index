#!/usr/bin/env python3
"""给 Mail.ru 分享链接补 direct（可 Range 直链）。

cloud.mail.ru/public/A/B  →  https://clocloXX.cloud.mail.ru/weblink/view/A/B
实测该地址返回 206 + Accept-Ranges: bytes，aria2 -x16 可直接多线程拉。

节点域名取自 dispatcher 的 weblink_view[0].url（用 curl 取，urllib 直连会被 SSL 干扰）。
"""
import json, re, subprocess, sys

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
DISPATCH = "https://cloud.mail.ru/api/v2/dispatcher?api=2"
FALLBACK = "https://cloclo62.cloud.mail.ru/weblink/view"

def curl_json(url, tries=4):
    for _ in range(tries):
        r = subprocess.run(["curl", "-sL", "--max-time", "20", "--compressed", "-A", UA, url],
                           capture_output=True)
        if r.stdout and r.stdout[:1] == b"{":
            try:
                return json.loads(r.stdout.decode("utf-8", "ignore"))
            except Exception:
                pass
    return None

def main():
    base = FALLBACK
    j = curl_json(DISPATCH)
    try:
        u = j["body"]["weblink_view"][0]["url"].rstrip("/")
        base = u if u.endswith("/weblink/view") else u + "/weblink/view"
        print("weblink_view:", base)
    except Exception:
        print("dispatcher 未取到，用兜底节点:", base)

    d = json.load(open("data.json", encoding="utf-8"))
    n = 0
    for it in d:
        for v in (it.get("dl") or {}).get("variants", []):
            for l in v.get("links", []):
                m = re.search(r"cloud\.mail\.ru/public/([^?#]+)", l.get("url", ""))
                if m:
                    l["direct"] = f"{base}/{m.group(1).strip('/')}"
                    n += 1
    json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("补 direct:", n)

if __name__ == "__main__":
    main()
