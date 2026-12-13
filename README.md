# Mac 资源库 · 本地索引

把 5 个 Mac 软件/游戏站的列表抓成本地可检索的静态站点，卡片点开跳原站。

**线上**：https://ipgtzuo.github.io/macsoft-index/
**仓库**：https://github.com/ipgtzuo/macsoft-index

## 数据规模（全量）

| 来源 | 条目 | 说明 |
|---|---|---|
| torrentmac.net | 10,156 | 508 页 × 20，509 页起返回 403 |
| imacos.top | 16,826 | 软件 421 页 + 游戏 125 页 |
| appstorrent.ru | 5,852 | games 59 + programs 32 + plugins 35 页 |
| macked.app | 2,823 | 179 页 |
| xclient.info | 239 | 10 个分类各 1 页，站点无分页 |
| **合计** | **35,896** | 软件 26,373 / 游戏 7,861 / 插件 1,662 |



把 5 个 Mac 资源站的列表页抓成本地一份索引，用本地网页浏览、搜索、按分类过滤。
不镜像文件、不下载 dmg，卡片点开跳回原站。

## 启动

```bash
cd "macsoft-index"
./serve.sh          # 默认 8808
# 或
python3 -m http.server 8808 --bind 127.0.0.1
```

打开 <http://127.0.0.1:8808/index.html>。必须走 HTTP，直接双击 index.html 会因为
`fetch('data.json')` 的 file:// 限制而空白。

## 直链（appstorrent 深度抓取）

`enrich.py` 会逐条打开 appstorrent.ru 详情页，把「Скачать бесплатно」后面的真实网盘
地址抽出来：

```bash
python3 enrich.py               # 增量抓取（已缓存的跳过），4 线程
python3 enrich.py --workers 5   # 加并发
python3 enrich.py --parse-only  # 只用 raw/detail 缓存重解析，不联网
python3 enrich.py --limit 10    # 只处理前 10 条
```

- 缓存：`raw/detail/<post-id>.html`，可断点续跑；367 页约 7 分钟。
- 覆盖：**363/367 条拿到直链，共 1317 个**（MediaFire 749 + Mail.ru 568）。
  剩下 4 条（Strata / Tasks / RoboCop / Activity Switchboard）页面上有下载按钮但正文里
  没挂任何网盘链接，属站点侧未上传镜像，登录也拿不到。
- 每条平均 2.1 个版本变体、3.6 个链接：同一 App 的历史版本会各自成组，组内是
  不同网盘。链接按 MediaFire → Google Drive → MEGA → Mail.ru 排序，直链 dmg 优先。

写入 `data.json` 的新字段：

```json
"dl": {
  "size": "5,4 ГБ",
  "hosts": ["MediaFire", "Mail.ru"],
  "n": 4,
  "variants": [
    {"label": "Русская версия",
     "links": [{"host": "MediaFire", "url": "https://www.mediafire.com/file/.../x.dmg/file"}]}
  ]
}
```

同时补 `lang / activation / dev / released / tested / compat / about` 等详情字段
（仅在原条目缺值时填充）。

## 数据

`data.json` — 1023 条，按 URL 去重：

| 来源 | 条数 | 站点 |
|---|---|---|
| appstorrent | 367 | appstorrent.ru（俄站，Native/Wineskin 标注） |
| xclient | 239 | xclient.info |
| imacos | 234 | imacos.top（黑苹果屋） |
| macked | 112 | macked.app（精品MAC应用） |
| torrentmac | 71 | torrentmac.net（Mac Torrents） |

类型：软件 559 / 游戏 368 / 插件 96。
中文分组 14 类：游戏 368、其他 106、插件 96、系统 88、应用 81、影音 63、设计 53、
开发 41、网络 31、办公 27、安全 24、装机 22、效率 16、阅读 7。

单条字段：`title / url / img / src / srcName / type / group / cat / date / ver / size /
arch / osver / mode / excerpt / downloads / views`。没有的字段为 `null`。

## 更新抓取

```bash
python3 fetch.py              # 联网重抓，raw/ 存原始 HTML，输出 data.json
ONLY_CACHE=1 python3 fetch.py # 只重解析 raw/ 缓存，不联网
```

- 抓取用系统 `curl`（urllib 会 IncompleteRead），每站重试 4 次、间隔 2.5s，站间 1.6s。
- 想加站点：在 `fetch.py` 里加一个 `parse_<site>()`，并登记到 `SITES`、`SRC_ORDER`。
- `classify()` 决定中文分组（先匹配 `cat`，再匹配 `title` 的 `GROUP_MAP` 关键词）。

## 界面行为

- 卡片 meta 行里的 `⬇ N` 按钮 = 该条抓到的直链数，点开是下载弹窗：按版本分组、
  标出网盘名与文件名，可单条复制/打开，也可「复制全部链接」。
- 来源行末尾的 `⬇ 仅直链 363` 开关只显示有直链的条目。
- 搜索会连带匹配网盘主机名和文件名（例如搜 `mediafire`、`dmg` 都能命中）。
- 卡片本体点击仍跳原站详情页，弹窗底部也有「打开原站页面」。

## 已知情况

- 图片是原站 CDN 直链（`referrerpolicy="no-referrer"` 已设），**不落地**。
  连不上时卡片显示标题首字母占位——torrentmac.net 的图片在当前网络下基本超时，属正常现象。
- `torrentmac` 只有 71 条：该站分类页 `?page=N` 极慢，翻页到第 3 页后多数超时，后续可单独补抓。
- 日期只有 305 条（imacos / torrentmac 有），其余站点列表页不显示日期，卡片上就不显示。
- 排序「推荐混排」按来源轮转交错，保证首屏各家都有；「最近更新」把无日期条目排在末尾。
- 分类 chip 是单选，点选时会自动把类型切回「全部」，避免出现「游戏 + 设计 = 0 项」的空视图。

## aria2 直连下载

弹窗里每条链接旁边有 `aria2` 按钮，复制一条可直接跑的 `aria2c` 命令；底部三个按钮：

| 按钮 | 作用 |
|---|---|
| `aria2 命令` | 当前条目全部可直连 URL 的命令行，一行一条 |
| `下载 .aria2 列表` | 生成 aria2 输入文件（`URL` + 缩进 `out=`），存成 `<标题>.aria2.txt`，之后 `aria2c -i 文件名` |
| `推送到本地 aria2` | POST 到 `http://127.0.0.1:6800/jsonrpc` 添加任务 |

### Mail.ru 直链（已破解）

`cloud.mail.ru/public/A/B` 是分享页，不能直接喂给 aria2。`fix_mailru.py` 会把它换成：

```
https://clocloXX.cloud.mail.ru/weblink/view/A/B
```

实测该地址返回 `206 Partial Content` + `Accept-Ranges: bytes`，aria2 多线程直接生效。同一个 23.7GB 文件在本机实测：

| 方式 | 速度 |
|---|---|
| 单线程 `-x1 -s1` | 4.1 MB/s（14 秒 57.9 MB） |
| 16 线程 `-x16 -s16 -k1M` | 383 MB/s（58 秒 22.2 GB 全下完） |

节点域名（`cloclo61/64/67…`）从 `https://cloud.mail.ru/api/v2/dispatcher?api=2` 的 `weblink_view[0].url` 取，`fix_mailru.py` 每次重跑都会刷新。

### 代理

弹窗左下角有代理输入框（例 `127.0.0.1:7890`），填了以后生成的所有命令自动带 `--all-proxy`，RPC 推送也会带上 `all-proxy` 选项。值存在 localStorage，下次打开还在。

Mail.ru 和 MediaFire 在国内都需要代理才能连。

### torrentmac 的 BT

torrentmac 那 10156 条的详情页里有 magnet / `.torrent`，抓下来后弹窗会给出 BT 命令：

```
aria2c --enable-dht=true --bt-max-peers=100 --seed-time=0 --file-allocation=none "magnet:?xt=urn:btih:…"
```

BT 不走 HTTP，MediaFire 那套 Cloudflare 拦不住。抓取脚本 `enrich_tm.py`（缓存 `raw/tm/`，可断点续跑），`watch_tm.sh` 会在网络恢复后自动开跑并重新分片。

### MediaFire 不行

MediaFire 文件页被 Cloudflare 保护，curl 直接拿是 `307 → ?action=check → 403`，必须浏览器执行 JS 才出真实 CDN 地址。所以 MediaFire 行**不显示** aria2 按钮，只能点「打开」在浏览器里下。

### 本地 aria2 开 RPC

```bash
aria2c --enable-rpc --rpc-listen-all=false --rpc-allow-origin-all   --rpc-secret=   --dir=$HOME/Downloads --continue=true -x16 -s16 -k1M
```

`--rpc-allow-origin-all` 是必须的，否则浏览器跨域推任务会被拒。

