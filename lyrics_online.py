# 内置在线歌词:网易云/酷狗/QQ/LRCLIB 公开接口,开箱可用,无需登录。
# 平台调整可能失效,单源失败自动跳过。LYRICS_ONLINE=0 可关闭。
import os, json, time, hashlib, threading, re, base64, gzip
import html as html_mod
import urllib.request, urllib.parse

LYRICS_ONLINE = os.environ.get("LYRICS_ONLINE", "1") not in ("0", "false", "no")
_cache = {}
_lock = threading.Lock()

def _http_json(url, headers=None, timeout=8):
    h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
         "Accept-Encoding": "gzip"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(4 * 1024 * 1024)
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    text = raw.decode("utf-8", "ignore").strip()
    m = re.match(r"^[A-Za-z_$][\w$]*\((.*)\)\s*;?$", text, re.S)
    if m:
        text = m.group(1)
    return json.loads(text)

def _lrc_ok(text):
    return bool(text) and len(re.findall(r"\[\d{1,2}:\d{2}", text)) >= 3

def _netease(title, artist, album=""):
    kw = (title + " " + artist).strip()
    q = urllib.parse.urlencode({"s": kw, "type": 1, "offset": 0, "total": "true", "limit": 6})
    j = _http_json("https://music.163.com/api/cloudsearch/pc?" + q, {"Referer": "https://music.163.com/"})
    songs = ((j.get("result") or {}).get("songs") or [])[:5]
    out = []
    for s in songs:
        try:
            lj = _http_json("https://music.163.com/api/song/lyric?" + urllib.parse.urlencode(
                {"id": s["id"], "lv": 1, "kv": 1, "tv": -1}), {"Referer": "https://music.163.com/"})
            lrc = ((lj.get("lrc") or {}).get("lyric") or "").strip()
            if not _lrc_ok(lrc):
                continue
            alb = s.get("al") or s.get("album") or {}
            out.append({"title": s.get("name", ""),
                        "artist": "/".join(a.get("name", "") for a in (s.get("ar") or s.get("artists") or [])),
                        "album": alb.get("name", ""), "cover": alb.get("picUrl", ""),
                        "lyrics": lrc, "source": "网易云"})
        except Exception:
            continue
    return out

def _qq(title, artist, album=""):
    kw = (title + " " + artist).strip()
    q = urllib.parse.urlencode({"aggr": 1, "cr": 1, "flag_qc": 0, "p": 1, "n": 6, "w": kw,
                                "format": "json", "inCharset": "utf8", "outCharset": "utf-8",
                                "platform": "yqq.json"})
    j = _http_json("https://c.y.qq.com/soso/fcgi-bin/client_search_cp?" + q, {"Referer": "https://y.qq.com/"})
    songs = ((((j.get("data") or {}).get("song") or {}).get("list")) or [])[:5]
    out = []
    for s in songs:
        mid = s.get("songmid") or s.get("mid") or ""
        if not mid:
            continue
        try:
            lj = _http_json("https://c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg?" + urllib.parse.urlencode(
                {"songmid": mid, "format": "json", "nobase64": 1, "inCharset": "utf8",
                 "outCharset": "utf-8", "platform": "yqq.json", "needNewCode": 0, "g_tk": 5381}),
                {"Referer": "https://y.qq.com/portal/player.html"})
            lrc = (lj.get("lyric") or "").strip()
            if lrc and not _lrc_ok(lrc):
                try:
                    lrc = base64.b64decode(lrc).decode("utf-8", "ignore").strip()
                except Exception:
                    pass
            lrc = html_mod.unescape(lrc)
            if not _lrc_ok(lrc):
                continue
            alb_mid = s.get("albummid") or ""
            out.append({"title": s.get("songname") or s.get("name", ""),
                        "artist": "/".join(a.get("name", "") for a in (s.get("singer") or [])),
                        "album": s.get("albumname") or "",
                        "cover": ("https://y.gtimg.cn/music/photo_new/T002R300x300M000" + alb_mid + ".jpg") if alb_mid else "",
                        "lyrics": lrc, "source": "QQ音乐"})
        except Exception:
            continue
    return out

def _kugou(title, artist, album=""):
    kw = (title + " " + artist).strip()
    q = urllib.parse.urlencode({"format": "json", "keyword": kw, "page": 1, "pagesize": 6, "showtype": 1})
    j = _http_json("http://mobilecdn.kugou.com/api/v3/search/song?" + q)
    songs = (((j.get("data") or {}).get("info")) or [])[:4]
    out = []
    for s in songs:
        h = s.get("hash") or ""
        if not h:
            continue
        try:
            dur = int(s.get("duration") or 0) * 1000
            cq = urllib.parse.urlencode({"ver": 1, "man": "yes", "client": "mobi",
                "keyword": (s.get("songname") or title) + " - " + (s.get("singername") or artist),
                "duration": dur, "hash": h, "lrctxt": 1})
            cj = _http_json("http://krcs.kugou.com/search?" + cq)
            for c in (cj.get("candidates") or [])[:2]:
                dq = urllib.parse.urlencode({"ver": 1, "client": "pc", "id": c.get("id", ""),
                    "accesskey": c.get("accesskey", ""), "fmt": "lrc", "charset": "utf8"})
                dj = _http_json("http://lyrics.kugou.com/download?" + dq)
                try:
                    lrc = base64.b64decode(dj.get("content") or "").decode("utf-8", "ignore").strip()
                except Exception:
                    lrc = ""
                if not _lrc_ok(lrc):
                    continue
                out.append({"title": s.get("songname", ""), "artist": s.get("singername", ""),
                            "album": s.get("album_name") or "",
                            "cover": (s.get("imgurl") or "").replace("{size}", "300"),
                            "lyrics": lrc, "source": "酷狗"})
                break
        except Exception:
            continue
    return out

def _lrclib(title, artist, album=""):
    q = urllib.parse.urlencode({"track_name": title, "artist_name": artist, "album_name": album})
    j = _http_json("https://lrclib.net/api/search?" + q,
                   {"User-Agent": "TingTing (self-hosted music player)"})
    out = []
    for s in (j if isinstance(j, list) else [])[:5]:
        lrc = (s.get("syncedLyrics") or "").strip()
        if not _lrc_ok(lrc):
            continue
        out.append({"title": s.get("trackName", ""), "artist": s.get("artistName", ""),
                    "album": s.get("albumName", ""), "cover": "",
                    "lyrics": lrc, "source": "LRCLIB"})
    return out

def score(c, title, artist, album):
    def norm(x):
        return re.sub(r"[\s\-_/()（）【】\[\]·.,，。'\"]+", "", (x or "").lower())
    t, a, al = norm(title), norm(artist), norm(album)
    ct, ca, cal = norm(c.get("title")), norm(c.get("artist")), norm(c.get("album"))
    s = 0
    if t and ct == t:
        s += 50
    elif t and (t in ct or ct in t):
        s += 30
    if a and ca and (a in ca or ca in a):
        s += 30
    if al and cal and (al in cal or cal in al):
        s += 12
    if _lrc_ok(c.get("lyrics")):
        s += 8
    return s

def candidates(title, artist, album=""):
    if not LYRICS_ONLINE or not (title or artist):
        return []
    key = (title.strip().lower(), artist.strip().lower(), (album or "").strip().lower())
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < 600:
            return list(hit[1])
    providers = [_netease, _kugou, _qq, _lrclib]
    results = [[] for _ in providers]
    def run(i, fn):
        try:
            results[i] = fn(title, artist, album) or []
        except Exception:
            results[i] = []
    threads = [threading.Thread(target=run, args=(i, fn), daemon=True) for i, fn in enumerate(providers)]
    for th in threads:
        th.start()
    deadline = now + 12
    for th in threads:
        th.join(max(0.1, deadline - time.time()))
    out, seen = [], set()
    for lst in results:
        for c in lst:
            sig = hashlib.sha1((c.get("lyrics") or "").encode()).hexdigest()
            if sig in seen:
                continue
            seen.add(sig)
            out.append(c)
    out.sort(key=lambda c: -score(c, title, artist, album))
    out = out[:10]
    with _lock:
        if len(_cache) > 200:
            _cache.clear()
        _cache[key] = (now, out)
    return list(out)
