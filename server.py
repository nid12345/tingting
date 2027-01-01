#!/usr/bin/env python3
# 听听 TingTing：自托管音乐 / 播客 / 有声书播放器。纯 Python 标准库，零第三方依赖。
import os, sys, json, time, hashlib, secrets, threading, re, mimetypes, struct, urllib.request, urllib.parse, queue as queue_mod
import socket, ipaddress, base64, html as html_mod, gzip
try:
    import lyrics_online
except Exception:
    lyrics_online = None
try:
    import updater as updater_mod
except Exception:
    updater_mod = None
import xml.etree.ElementTree as ET
try:
    import smb2 as smb2_mod
except Exception:
    smb2_mod = None
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

BASE = os.path.dirname(os.path.abspath(__file__))
# 本地配置 config.json(升级永不覆盖):music_dir/books_dir/port/binds/data_dir
def _cfg():
    try:
        with open(os.path.join(BASE,"config.json"),encoding="utf-8") as f: return json.load(f)
    except Exception: return {}
_CFG=_cfg()
def _opt(env,key,default): return os.environ.get(env) or _CFG.get(key) or default
MUSIC = _opt("MUSIC_DIR","music_dir",os.path.join(BASE, "music"))
BOOKS_DIR = _opt("BOOKS_DIR","books_dir",os.path.join(BASE, "books"))
PORT = int(_opt("PORT","port","28884"))
BINDS = str(_opt("BINDS","binds","0.0.0.0")).split(",")
DATA_DIR = _opt("DATA_DIR","data_dir",BASE)
os.makedirs(DATA_DIR, exist_ok=True)
DATA_F = os.path.join(DATA_DIR, "data.json")
INDEX_F = os.path.join(DATA_DIR, "index.json")
AUDIO = {".flac",".m4a",".mp3",".wav",".aac",".ogg",".opus",".dsf",".dff",".ape",".wv"}
PLAYABLE = {".flac",".m4a",".mp3",".wav",".aac",".ogg",".opus"}
lock = threading.Lock()

def load_json(p, default):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return default

def save_json(p, obj):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, p)

data = load_json(DATA_F, {"users":{}, "invites":[], "history":{}, "sessions":{}, "overrides":{}})
data.setdefault("overrides", {})
data.setdefault("favorites", {})
data.setdefault("lyricOffsets", {})
data.setdefault("homeLayout", {})
data.setdefault("appearance", {})
data.setdefault("sources", [])
data.setdefault("podcasts", {})
data.setdefault("books", {})
index = load_json(INDEX_F, {"tracks":[], "ts":0})
by_id = {}

# 跨设备播放同步 v20261230-1315 : 同账号手机/电脑 跨设备式同步。
# 状态只存内存（不落盘，避免路由器频繁写盘）；服务重启后由正在播放的
# 设备下一次心跳/操作重新上报。SSE 订阅者按账号分组。
sync_states = {}   # user -> state dict (含 rev/updatedAt/origin)
alt_sync_states = {}  # 播客/有声书跨设备同步 v0400
alt_sync_subs = {}
sync_subs = {}     # user -> set of queue.Queue
sync_lock = threading.RLock()  # v2700 session_update 可在持锁分支内调用
# 统一播放会话仲裁 v2700(koh):音乐/播客/有声书全账号同一时刻只有一个
# 正在播放。新播放(claim)抢占,旧端收到会话事件自动暂停;状态带单调
# seq 防旧覆盖新,心跳只校准位置不能抢占,被抢占端的迟到暂停/心跳
# 不得杀掉新会话。镜像端据此显示哪端在播什么、点按接管。
play_sessions = {}  # user -> session dict(seq/sid/kind/activeDevice/...)
session_subs = {}
def session_update(name, kind, dev, active, device_name, playing,
                   position, duration, title, subtitle, item_id, heartbeat):
    with sync_lock:
        prev = play_sessions.get(name)
        claim = bool(playing) and active == dev and not (
            heartbeat and prev and prev.get("activeDevice") != dev)
        if claim:
            same = bool(prev and prev.get("kind") == kind
                        and prev.get("activeDevice") == dev
                        and prev.get("itemId") == item_id and prev.get("playing"))
            st = {"seq": (prev["seq"] + 1) if prev else 1,
                  "sid": prev["sid"] if same else
                         "%x-%x" % (int(time.time() * 1000), (prev["seq"] + 1) if prev else 1),
                  "kind": kind, "activeDevice": dev, "origin": dev,
                  "deviceName": device_name, "playing": True,
                  "position": round(position, 2), "duration": round(duration, 2),
                  "title": title, "subtitle": subtitle, "itemId": item_id,
                  "updatedAt": int(time.time() * 1000)}
        elif prev and prev.get("kind") == kind and prev.get("activeDevice") == active:
            # 暂停/拖进度/遥控命令/心跳校准:只认当前会话的库与播放端
            if heartbeat and prev.get("activeDevice") != dev:
                return prev
            st = dict(prev)
            st.update({"seq": prev["seq"] + 1, "origin": dev,
                       "playing": bool(playing),
                       "position": round(position, 2),
                       "duration": round(duration, 2) or prev.get("duration", 0),
                       "title": title or prev.get("title", ""),
                       "subtitle": subtitle or prev.get("subtitle", ""),
                       "updatedAt": int(time.time() * 1000)})
        else:
            return prev  # 被抢占端的迟到状态,忽略
        play_sessions[name] = st
    sync_broadcast(name, st, session_subs)
    return st

def sync_broadcast(user, state, subs_map=None):
    with sync_lock:
        subs = list((subs_map or sync_subs).get(user, ()))
    for q in subs:
        # v2600 只跟最新:慢客户端队列里旧状态直接丢弃,不逐首补播
        try:
            while True: q.get_nowait()
        except Exception: pass
        try: q.put_nowait(state)
        except Exception: pass

# ---------- ALAC 转码缓存 v20270101-0400 ----------
# Chrome 等浏览器无 ALAC 解码器:不支持时走 FLAC 无损转码缓存,Safari 直出原文件。
# 转码器可选:有 ffmpeg(env FFMPEG 或 PATH)才服务端转;没有就只用已有缓存
# (如 Mac 批量预转到缓存目录),优雅降级不报错。低优先级 nice+单并发+负载门。
import subprocess, shutil
TRANSCODE_DIR = os.environ.get("TRANSCODE_DIR", os.path.join(BASE, "transcode-cache"))
TRANSCODE_MAX = int(os.environ.get("TRANSCODE_MAX_MB", "20480")) * 1024 * 1024
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or ""
_tc_lock = threading.Lock(); _tc_busy = set(); _tc_sem = threading.Semaphore(1)
def mp4_codec(path):
    """读 mp4 stsd 第一个条目类型:alac/mp4a/ec-3...失败返回 ''。只读头 1MB。"""
    try:
        with open(path, "rb") as f: data = f.read(1 << 20)
    except Exception: return ""
    i = data.find(b"stsd")
    if i < 0 or i + 20 > len(data): return ""
    return data[i+16:i+20].decode("latin1", "ignore").strip("\x00 ")
def track_codec(t):
    if t.get("codec"): return t["codec"]
    c = ""
    f = t.get("file") or (os.path.join(MUSIC, t["rel"]) if t.get("src","local")=="local" else None)
    if f and os.path.isfile(f): c = mp4_codec(f)
    if c: t["codec"] = c
    return c
def tc_path(t): return os.path.join(TRANSCODE_DIR, t["id"] + ".flac")
def tc_ready(t):
    p = tc_path(t)
    return os.path.isfile(p) and os.path.getsize(p) > 0
def tc_cleanup():
    try:
        files = [(os.path.getmtime(os.path.join(TRANSCODE_DIR,f)), os.path.join(TRANSCODE_DIR,f))
                 for f in os.listdir(TRANSCODE_DIR) if f.endswith(".flac")]
    except Exception: return
    total = sum(os.path.getsize(p) for _,p in files)
    for _,p in sorted(files):
        if total <= TRANSCODE_MAX: break
        try: total -= os.path.getsize(p); os.remove(p)
        except Exception: pass
def _tc_run(t, src):
    with _tc_sem:
        try:
            while os.getloadavg()[0] > 2.5: time.sleep(5)   # 负载高暂停,不抢上网/下载
        except Exception: pass
        os.makedirs(TRANSCODE_DIR, exist_ok=True)
        out, part = tc_path(t), tc_path(t) + ".part.flac"
        try:
            r = subprocess.run([FFMPEG,"-v","error","-threads","1","-i",src,
                                "-map","0:a","-c:a","flac","-compression_level","5","-y",part],
                               timeout=900, preexec_fn=lambda: os.nice(10))
            if r.returncode == 0 and os.path.getsize(part) > 0:
                os.replace(part, out); tc_cleanup()
            elif os.path.exists(part): os.remove(part)
        except Exception:
            try: os.remove(part)
            except Exception: pass
        finally:
            with _tc_lock: _tc_busy.discard(t["id"])
def tc_ensure(t):
    """返回 ready/pending/unavailable。无转码器且无缓存=unavailable(降级)。"""
    if tc_ready(t): return "ready"
    src = t.get("file") or (os.path.join(MUSIC, t["rel"]) if t.get("src","local")=="local" else None)
    if not FFMPEG or not src or not os.path.isfile(src): return "unavailable"
    with _tc_lock:
        if t["id"] not in _tc_busy:
            _tc_busy.add(t["id"])
            threading.Thread(target=_tc_run, args=(t, src), daemon=True).start()
    return "pending"
def tc_prewarm():
    """后台低速预转全部 ALAC(仅有 ffmpeg 时);每首间隔,不影响上网下载。"""
    if not FFMPEG: return
    time.sleep(60)
    for t in list(index.get("tracks", [])):
        if t.get("ext") == "M4A" and not tc_ready(t) and track_codec(t) not in ("", "mp4a"):
            while tc_ensure(t) == "pending": time.sleep(10)
            time.sleep(10)
threading.Thread(target=tc_prewarm, daemon=True).start()

def rebuild_by_id():
    global by_id
    by_id = {t["id"]: t for t in index["tracks"]}

rebuild_by_id()

def track_id(rel): return hashlib.sha1(rel.encode()).hexdigest()[:16]

def clean_title(fn, artist):
    t = os.path.splitext(fn)[0]
    t = re.sub(r"^\d{1,3}[\.\-_ ]+", "", t)
    for sep in (" - ", "-", "—"):
        if sep in t:
            a, b = t.split(sep, 1)
            if a.strip() == artist: t = b.strip(); break
            if b.strip() == artist: t = a.strip(); break
    return t.strip() or fn


# ---------- 首页模块 / 播放源 v20261230-1630  ----------
HOME_SECTIONS = [("hero","今日推荐"),("favorites","我的收藏"),("playlists","推荐歌单"),
    ("topArtists","最近常听歌手"),("top","最近常听歌曲"),("recent","最近播放"),
    ("topAlbums","常听专辑"),("recentAdded","最近添加"),("habit","播放习惯"),
    ("recommend","为你推荐")]
def clean_layout(raw):
    ids = [k for k,_ in HOME_SECTIONS]; out = []; seen = set()
    if isinstance(raw, list):
        for it in raw:
            if isinstance(it, dict) and it.get("id") in ids and it["id"] not in seen:
                seen.add(it["id"]); out.append({"id": it["id"], "show": bool(it.get("show", True))})
    for k in ids:
        if k not in seen: out.append({"id": k, "show": True})
    return out

PRIVATE_NETS = [ipaddress.ip_network(n) for n in
    ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","100.64.0.0/10")]
def host_is_lan(host):
    """防 SSRF：播放源只允许局域网/Tailscale 地址，拒绝公网/本机/元数据地址。"""
    host = (host or "").strip().strip("[]")
    if not host or len(host) > 253: return False
    try:
        ips = [ipaddress.ip_address(host)]
    except Exception:
        if not re.fullmatch(r"[A-Za-z0-9_.\-]+", host): return False
        try:
            infos = socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)
            ips = [ipaddress.ip_address(i[4][0]) for i in infos]
        except Exception:
            return False
    if not ips: return False
    return all(any(ip in net for net in PRIVATE_NETS) for ip in ips)

BLOCKED_PORTS = {22,23,25,53,110,143,389,445,993,995,3389,5900,6379,11211,27017}
def validate_url(url):
    u = urllib.parse.urlparse(url or "")
    if u.scheme not in ("http","https"): raise ValueError("地址须以 http:// 或 https:// 开头")
    if u.username or u.password: raise ValueError("账号密码填在单独的框里，不要写进地址")
    if not u.hostname or not host_is_lan(u.hostname):
        raise ValueError("只允许局域网地址（192.168/10/172.16 开头或能解析到局域网的 NAS 名字），防 SSRF")
    port = u.port or (443 if u.scheme == "https" else 80)
    if port in BLOCKED_PORTS: raise ValueError("这个端口不允许")
    return u

def clean_subpath(v):
    v = (v or "").strip().replace("\\","/").strip("/")
    parts = [x for x in v.split("/") if x and x not in (".","..")]
    if any("\x00" in x for x in parts): raise ValueError("路径不合法")
    return "/".join(parts)

def validate_source(b, existing=None):
    typ = b.get("type")
    if typ not in ("local","smb","webdav","http"): raise ValueError("来源类型不对")
    name = (b.get("name") or "").strip()[:40]
    if not name: raise ValueError("给来源起个名字")
    cat = b.get("category") or (existing or {}).get("category") or "music"
    if cat not in ("music","book","mixed"): raise ValueError("归类不对")
    folders = []
    for f in (b.get("folders") or (existing or {}).get("folders") or []):
        if isinstance(f, dict) and f.get("cat") in ("music","book"):
            folders.append({"subpath": clean_subpath(f.get("subpath")), "cat": f["cat"]})
    src = {"id": (existing or {}).get("id") or ("s" + secrets.token_hex(5)),
           "type": typ, "name": name, "enabled": bool(b.get("enabled", True)),
           "category": cat, "folders": folders,
           "count": (existing or {}).get("count", 0),
           "lastScan": (existing or {}).get("lastScan", 0),
           "lastError": (existing or {}).get("lastError", "")}
    if typ == "local":
        path = os.path.realpath((b.get("path") or "").strip())
        roots = [os.path.realpath(x) for x in os.environ.get(
            "LOCAL_ROOTS", ",".join([MUSIC, BOOKS_DIR, "/mnt", "/data"])).split(",") if x.strip()]
        if not any(path == r or path.startswith(r + os.sep) for r in roots):
            raise ValueError("本地路径不在允许范围内（用 LOCAL_ROOTS 环境变量配置），防越权读系统文件")
        if not os.path.isdir(path): raise ValueError("这个路径不存在或不是文件夹")
        src["path"] = path
    elif typ == "smb":
        host = (b.get("host") or "").strip()
        if not host_is_lan(host):
            raise ValueError("SMB 主机只允许局域网地址，防 SSRF")
        share = (b.get("share") or "").strip().strip("\\/")
        if not share or any(c in share for c in '\\/:*?"<>|'):
            raise ValueError("共享名不合法")
        src.update({"host": host, "share": share, "subpath": clean_subpath(b.get("subpath")),
                    "user": (b.get("user") or "").strip()[:64],
                    "domain": (b.get("domain") or "").strip()[:64]})
    else:
        url = (b.get("url") or "").strip()
        validate_url(url)
        if not url.endswith("/"): url += "/"
        src.update({"url": url, "user": (b.get("user") or "").strip()[:64]})
    if typ != "local":
        pw = b.get("pass")
        if pw and pw != "********": src["pass"] = str(pw)[:128]
        elif existing and existing.get("pass"): src["pass"] = existing["pass"]
        else: src["pass"] = ""
    return src

def source_public(src):
    out = {k: src.get(k) for k in ("id","type","name","enabled","path","host","share",
           "subpath","url","user","domain","count","lastScan","lastError","category","folders")}
    out["category"] = out.get("category") or "music"; out["folders"] = out.get("folders") or []
    out["hasPass"] = bool(src.get("pass"))
    return out

def make_track(src_id, src_name, rel, size, mtime, cover=None, lrc=None,
               file=None, url=None, cover_url=None, lrc_url=None, smb_path=None):
    parts = rel.split("/")[:-1]; fn = rel.split("/")[-1]
    ext = os.path.splitext(fn)[1].lower()
    artist = parts[0] if parts else "未知歌手"
    album = parts[1] if len(parts) > 1 else (parts[0] if parts else "未知专辑")
    if len(parts) > 2: album = " / ".join(parts[1:])
    tid = track_id(rel) if src_id == "local" else track_id(src_id + ":" + rel)
    return {"id": tid, "title": clean_title(fn, artist), "artist": artist,
            "album": album, "ext": ext[1:].upper(), "playable": ext in PLAYABLE,
            "rel": rel, "src": src_id, "srcName": src_name,
            "cover": cover, "lrc": lrc, "file": file, "url": url,
            "coverUrl": cover_url, "lrcUrl": lrc_url, "smbPath": smb_path,
            "size": size or 0, "mtime": int(mtime or 0)}

def scan_local_dir(root, src_id, src_name):
    tracks = []; n = 0
    for cur, dirs, files in os.walk(root):
        dirs.sort()
        rel_dir = os.path.relpath(cur, root)
        cover_f = None
        imgs = [f for f in files if os.path.splitext(f)[1].lower() in (".jpg",".jpeg",".png",".webp")]
        for pref in ("cover","folder","front","album","artwork"):
            hit = [f for f in imgs if os.path.splitext(f)[0].lower().startswith(pref)]
            if hit: cover_f = os.path.join(cur, sorted(hit)[0]); break
        if not cover_f and len(imgs) == 1: cover_f = os.path.join(cur, imgs[0])
        for f in sorted(files):
            if os.path.splitext(f)[1].lower() not in AUDIO: continue
            full = os.path.join(cur, f)
            rel = f if rel_dir == "." else os.path.join(rel_dir, f).replace(os.sep, "/")
            lrc_f = os.path.splitext(full)[0] + ".lrc"
            tracks.append(make_track(src_id, src_name, rel,
                os.path.getsize(full), os.path.getmtime(full),
                cover=(os.path.relpath(cover_f, MUSIC) if src_id == "local" and cover_f else cover_f),
                lrc=(os.path.relpath(lrc_f, MUSIC) if src_id == "local" and os.path.exists(lrc_f)
                     else (lrc_f if os.path.exists(lrc_f) else None)),
                file=full))
            n += 1
            if n % 200 == 0: time.sleep(0.05)
            if n >= 30000: return tracks
    return tracks

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
_opener = urllib.request.build_opener(_NoRedirect)

def open_remote(url, user="", pw="", method="GET", headers=None, data_body=None, timeout=20):
    """打开局域网远程源；每次（含重定向）都重新校验目标是局域网，防 SSRF 跳转。"""
    for _ in range(4):
        validate_url(url)
        req = urllib.request.Request(url, method=method, data=data_body)
        req.add_header("User-Agent", "music-player")
        if user or pw:
            req.add_header("Authorization", "Basic " + base64.b64encode(
                (user + ":" + pw).encode()).decode())
        for k, v in (headers or {}).items(): req.add_header(k, v)
        try:
            return _opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (301,302,303,307,308) and e.headers.get("Location"):
                url = urllib.parse.urljoin(url, e.headers["Location"]); continue
            raise
    raise ValueError("重定向太多")

def remote_entries(src):
    """返回 [(rel, size, mtime)] 全部文件（音频+封面+lrc 判断在上层）。"""
    base = src["url"]; user, pw = src.get("user",""), src.get("pass","")
    entries = []; seen_dirs = set(); queue = [base]
    while queue and len(seen_dirs) < 2000 and len(entries) < 40000:
        cur = queue.pop(0)
        if cur in seen_dirs: continue
        seen_dirs.add(cur)
        rel_dir = urllib.parse.unquote(cur[len(base):]).strip("/")
        if src["type"] == "webdav":
            body = b'<?xml version="1.0"?><propfind xmlns="DAV:"><prop><resourcetype/><getcontentlength/><getlastmodified/></prop></propfind>'
            with open_remote(cur, user, pw, method="PROPFIND",
                             headers={"Depth": "1", "Content-Type": "application/xml"},
                             data_body=body) as r:
                raw = r.read(4 * 1024 * 1024)
            root_el = ET.fromstring(raw)
            for resp in root_el.iter():
                if not resp.tag.endswith("}response"): continue
                href = ""; is_dir = False; size = 0; mtime = 0
                for el in resp.iter():
                    tag = el.tag.split("}")[-1]
                    if tag == "href": href = el.text or ""
                    elif tag == "collection": is_dir = True
                    elif tag == "getcontentlength":
                        try: size = int(el.text or 0)
                        except Exception: pass
                    elif tag == "getlastmodified" and el.text:
                        try:
                            import email.utils
                            mtime = int(email.utils.parsedate_to_datetime(el.text).timestamp())
                        except Exception: pass
                if not href: continue
                full = urllib.parse.urljoin(cur, href)
                if full.rstrip("/") == cur.rstrip("/"): continue
                name = urllib.parse.unquote(full.rstrip("/").split("/")[-1])
                if not name or name in (".",".."): continue
                rel = (rel_dir + "/" + name).strip("/")
                if is_dir:
                    if full.startswith(base): queue.append(full.rstrip("/") + "/")
                else:
                    entries.append((rel, size, mtime))
        else:  # http 目录列表 (Apache/nginx autoindex)
            with open_remote(cur, user, pw) as r:
                raw = r.read(2 * 1024 * 1024).decode("utf-8", "ignore")
            for href in re.findall(r'href\s*=\s*["\']([^"\']+)["\']', raw, re.I):
                href = html_mod.unescape(href)
                if href.startswith(("?","#","mailto:")) or href in ("../",".."): continue
                full = urllib.parse.urljoin(cur, href)
                if not full.startswith(base): continue
                name = urllib.parse.unquote(full.rstrip("/").split("/")[-1])
                if not name or name in (".",".."): continue
                rel = (rel_dir + "/" + name).strip("/")
                if href.endswith("/"):
                    queue.append(full.rstrip("/") + "/")
                else:
                    entries.append((rel, 0, 0))
    return entries

def tracks_from_entries(src, entries, url_of, smb=False):
    by_dir = {}
    for rel, size, mtime in entries:
        by_dir.setdefault("/".join(rel.split("/")[:-1]), []).append(rel)
    def sibling(rel, exts, prefs=None):
        d = "/".join(rel.split("/")[:-1]); cands = by_dir.get(d, [])
        if prefs:
            for pref in prefs:
                hit = [c for c in cands if os.path.splitext(c.split("/")[-1])[0].lower().startswith(pref)
                       and os.path.splitext(c)[1].lower() in exts]
                if hit: return sorted(hit)[0]
            imgs = [c for c in cands if os.path.splitext(c)[1].lower() in exts]
            return imgs[0] if len(imgs) == 1 else None
        stem = os.path.splitext(rel)[0].lower()
        for c in cands:
            if os.path.splitext(c)[0].lower() == stem and os.path.splitext(c)[1].lower() in exts:
                return c
        return None
    tracks = []
    for rel, size, mtime in entries:
        if os.path.splitext(rel)[1].lower() not in AUDIO: continue
        cov = sibling(rel, (".jpg",".jpeg",".png",".webp"), ("cover","folder","front","album","artwork"))
        lrc = sibling(rel, (".lrc",))
        tracks.append(make_track(src["id"], src["name"], rel, size, mtime,
            url=None if smb else url_of(rel),
            cover_url=None if (smb or not cov) else url_of(cov),
            lrc_url=None if (smb or not lrc) else url_of(lrc),
            smb_path=rel if smb else None,
            cover=cov if smb else None, lrc=lrc if smb else None))
        if len(tracks) >= 30000: break
    return tracks

def scan_remote_source(src):
    if src["type"] in ("webdav","http"):
        entries = remote_entries(src)
        base = src["url"]
        return tracks_from_entries(src, entries,
            lambda rel: base + urllib.parse.quote(rel))
    if src["type"] == "smb":
        if smb2_mod is None: raise ValueError("SMB 模块缺失")
        entries = []
        with smb2_mod.SMB2(src["host"], src["share"], src.get("user",""),
                           src.get("pass",""), src.get("domain",""), timeout=20) as c:
            queue = [src.get("subpath","")]
            seen = set()
            while queue and len(seen) < 2000 and len(entries) < 40000:
                cur = queue.pop(0)
                if cur in seen: continue
                seen.add(cur)
                for it in c.listdir(cur):
                    rel = ((cur[len(src.get("subpath","")):].strip("/") + "/" + it["name"]).strip("/")
                           if src.get("subpath") else (cur + "/" + it["name"]).strip("/"))
                    full = (cur + "/" + it["name"]).strip("/")
                    if it["dir"]: queue.append(full)
                    else: entries.append((rel, it["size"], it["mtime"], full))
        # smbPath 需含 subpath 前缀
        tracks = tracks_from_entries(src, [(r, s, m) for r, s, m, _ in entries], None, smb=True)
        full_map = {r: f for r, s, m, f in entries}
        for t in tracks:
            t["smbPath"] = full_map.get(t["rel"], t["rel"])
            if t.get("cover"): t["cover"] = full_map.get(t["cover"], t["cover"])
            if t.get("lrc"): t["lrc"] = full_map.get(t["lrc"], t["lrc"])
        return tracks
    if src["type"] == "local":
        return scan_local_dir(src["path"], src["id"], src["name"])
    return []

def test_source(src):
    if src["type"] == "local":
        n = sum(1 for _, _, fs in os.walk(src["path"]) for f in fs
                if os.path.splitext(f)[1].lower() in AUDIO)
        return f"路径可读，约 {n} 首音频"
    if src["type"] == "smb":
        if smb2_mod is None: raise ValueError("SMB 模块缺失")
        with smb2_mod.SMB2(src["host"], src["share"], src.get("user",""),
                           src.get("pass",""), src.get("domain",""), timeout=15) as c:
            items = c.listdir(src.get("subpath",""))
        return f"SMB 连接成功，这一层 {len(items)} 项"
    entries = remote_entries(src)
    n = sum(1 for r, _, _ in entries if os.path.splitext(r)[1].lower() in AUDIO)
    return f"连接成功，找到 {n} 首音频"

scanning=False
def scan():
    global scanning
    if scanning: return
    scanning=True
    try:
        _scan()
    finally:
        scanning=False
def _scan():
    try: os.nice(10)
    except Exception: pass
    tracks = scan_local_dir(MUSIC, "local", "本地音乐")
    for t in tracks: t["cat"] = "music"
    old_by_src = {}
    for t in index["tracks"]:
        old_by_src.setdefault(t.get("src","local"), []).append(t)
    for src in list(data.get("sources", [])):
        if not src.get("enabled", True):
            src["count"] = 0; continue
        try:
            got = scan_remote_source(src)
            for t in got:
                t["cat"] = src.get("category") or "music"
                if t["cat"] == "mixed":
                    t["cat"] = "music"
                    for f in src.get("folders") or []:
                        sp = f.get("subpath") or ""
                        if sp and (t["rel"] == sp or t["rel"].startswith(sp + "/")):
                            t["cat"] = f["cat"]; break
            tracks += got
            src["count"] = len(got); src["lastScan"] = int(time.time()); src["lastError"] = ""
        except Exception as e:
            tracks += old_by_src.get(src["id"], [])  # 失败保留旧索引，不清空曲库
            src["lastError"] = str(e)[:200]
            print(f"source {src.get('name')} scan failed: {e}", flush=True)
    with lock:
        index["tracks"] = tracks; index["ts"] = int(time.time())
        rebuild_by_id(); save_json(INDEX_F, index); save_json(DATA_F, data)
    print(f"index: {len(tracks)} tracks", flush=True)

def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120000).hex()

def public_track(t):
    out = {k: t.get(k) for k in ("id","title","artist","album","ext","playable","size","mtime","codec")}
    out["source"] = t.get("srcName") or "本地音乐"
    ov = data.get("overrides", {}).get(t["id"])
    if ov:
        for k in ("title","artist","album"):
            if ov.get(k): out[k] = ov[k]
    out["hasLrc"] = bool(t.get("lrc"))
    return out

def embedded_cover(path, ext):
    """轻量提取内嵌封面：FLAC PICTURE / MP3 APIC / M4A covr，只读头部。"""
    try:
        with open(path, "rb") as f:
            head = f.read(8 * 1024 * 1024)
    except Exception:
        return None
    try:
        if ext == ".flac" and head[:4] == b"fLaC":
            pos = 4
            while pos + 4 <= len(head):
                last = head[pos] & 0x80; typ = head[pos] & 0x7f
                ln = int.from_bytes(head[pos+1:pos+4], "big"); pos += 4
                if typ == 6:
                    blk = head[pos:pos+ln]; p = 4
                    ml = int.from_bytes(blk[p:p+4], "big"); p += 4
                    mime = blk[p:p+ml].decode("ascii", "ignore"); p += ml
                    dl = int.from_bytes(blk[p:p+4], "big"); p += 4 + dl + 16
                    il = int.from_bytes(blk[p:p+4], "big"); p += 4
                    return mime or "image/jpeg", blk[p:p+il]
                pos += ln
                if last: break
        elif ext == ".mp3" and head[:3] == b"ID3":
            size = ((head[6]&0x7f)<<21)|((head[7]&0x7f)<<14)|((head[8]&0x7f)<<7)|(head[9]&0x7f)
            pos = 10; ver = head[3]
            while pos + 10 <= min(len(head), 10 + size):
                fid = head[pos:pos+4].decode("ascii", "ignore")
                if ver >= 4:
                    ln = ((head[pos+4]&0x7f)<<21)|((head[pos+5]&0x7f)<<14)|((head[pos+6]&0x7f)<<7)|(head[pos+7]&0x7f)
                else:
                    ln = int.from_bytes(head[pos+4:pos+8], "big")
                if ln <= 0: break
                if fid == "APIC":
                    blk = head[pos+10:pos+10+ln]; p = 1
                    end = blk.index(b"\x00", p); mime = blk[p:end].decode("ascii","ignore"); p = end + 2
                    enc = blk[0]
                    if enc in (1, 2):
                        end = blk.index(b"\x00\x00", p); p = end + 2
                    else:
                        end = blk.index(b"\x00", p); p = end + 1
                    return mime or "image/jpeg", blk[p:]
                pos += 10 + ln
        elif ext in (".m4a", ".aac"):
            # covr>data atom: size(4)+'data'(4)+type(4)+locale(4)+payload
            # j 指向 'data'，payload 在 j+12（旧代码 j+16 切掉 JPEG 头 4 字节）
            start = 0
            while True:
                i = head.find(b"covr", start)
                if i < 0: break
                j = head.find(b"data", i)
                if j > 0 and j - i < 16:
                    ln = int.from_bytes(head[j-4:j], "big")
                    typ = int.from_bytes(head[j+4:j+8], "big")
                    mime = "image/png" if typ == 14 else "image/jpeg"
                    blob = head[j+12:j-4+ln] if ln > 16 else b""
                    if blob[:3] == b"\xff\xd8\xff" or blob[:8] == b"\x89PNG\r\n\x1a\n":
                        return mime, blob
                start = i + 4
            # moov 可能在文件尾（mdat 在前），按 atom 定位后只读 moov
            try:
                with open(path, "rb") as f:
                    size = os.path.getsize(path); pos = 0
                    while pos + 8 <= size:
                        f.seek(pos); h = f.read(8)
                        if len(h) < 8: break
                        ln = int.from_bytes(h[:4], "big"); typ = h[4:8]
                        if ln == 1:
                            ln = int.from_bytes(f.read(8), "big")
                        if ln < 8: break
                        if typ == b"moov" and ln <= 16 * 1024 * 1024:
                            f.seek(pos); moov = f.read(ln)
                            i = moov.find(b"covr")
                            if i > 0:
                                j = moov.find(b"data", i)
                                if j > 0 and j - i < 16:
                                    dl = int.from_bytes(moov[j-4:j], "big")
                                    typ2 = int.from_bytes(moov[j+4:j+8], "big")
                                    blob = moov[j+12:j-4+dl] if dl > 16 else b""
                                    if blob[:3] == b"\xff\xd8\xff" or blob[:8] == b"\x89PNG\r\n\x1a\n":
                                        return ("image/png" if typ2 == 14 else "image/jpeg"), blob
                            break
                        pos += ln
            except Exception:
                pass
    except Exception:
        return None
    return None

# ---------- lyrics: embedded + lyricsd ----------
LYRICSD = os.environ.get("LYRICSD", "").rstrip("/")  # 可选歌词服务，未配置则跳过
CACHE_DIR = os.path.join(DATA_DIR, "lyrics-cache")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")

def read_tags(path, ext):
    """读文件标签 TITLE/ARTIST/ALBUM/LYRICS（FLAC/MP3/M4A），只读头部。"""
    tags = {}
    try:
        if ext == ".flac":
            with open(path, "rb") as f:
                if f.read(4) != b"fLaC": return tags
                while True:
                    h = f.read(4)
                    if len(h) < 4: break
                    last = h[0] & 0x80; typ = h[0] & 0x7f
                    ln = int.from_bytes(h[1:4], "big")
                    if typ == 4:
                        blk = f.read(ln); o = 0
                        vl = struct.unpack_from("<I", blk, o)[0]; o += 4 + vl
                        cnt = struct.unpack_from("<I", blk, o)[0]; o += 4
                        for _ in range(cnt):
                            el = struct.unpack_from("<I", blk, o)[0]; o += 4
                            e = blk[o:o+el].decode("utf-8", "replace"); o += el
                            if "=" in e:
                                k, v = e.split("=", 1); tags[k.upper()] = v
                    else:
                        f.seek(ln, 1)
                    if last: break
        elif ext == ".mp3":
            with open(path, "rb") as f: data = f.read(4*1024*1024)
            if data[:3] == b"ID3":
                size = ((data[6]&0x7f)<<21)|((data[7]&0x7f)<<14)|((data[8]&0x7f)<<7)|(data[9]&0x7f)
                ver = data[3]; off = 10; end = min(10+size, len(data))
                while off + 10 <= end:
                    fid = data[off:off+4]
                    if fid.strip(b"\x00") == b"": break
                    if ver >= 4:
                        fs = ((data[off+4]&0x7f)<<21)|((data[off+5]&0x7f)<<14)|((data[off+6]&0x7f)<<7)|(data[off+7]&0x7f)
                    else:
                        fs = struct.unpack_from(">I", data, off+4)[0]
                    payload = data[off+10:off+10+fs]
                    key = {b"TIT2":"TITLE", b"TPE1":"ARTIST", b"TALB":"ALBUM"}.get(fid)
                    if key and payload:
                        codec = {0:"latin-1",1:"utf-16",2:"utf-16-be",3:"utf-8"}.get(payload[0], "utf-8")
                        tags[key] = payload[1:].decode(codec, "replace").strip("\x00")
                    elif fid == b"USLT" and len(payload) > 4:
                        codec = {0:"latin-1",1:"utf-16",2:"utf-16-be",3:"utf-8"}.get(payload[0], "utf-8")
                        rest = payload[4:]
                        sep = b"\x00\x00" if payload[0] in (1,2) else b"\x00"
                        i = rest.find(sep)
                        if i >= 0: rest = rest[i+len(sep):]
                        tags["LYRICS"] = rest.decode(codec, "replace").strip("\x00")
                    off += 10 + fs
        elif ext in (".m4a", ".aac"):
            with open(path, "rb") as f: data = f.read(6*1024*1024)
            want = {b"\xa9nam":"TITLE", b"\xa9ART":"ARTIST", b"\xa9alb":"ALBUM", b"\xa9lyr":"LYRICS"}
            for typ, name in want.items():
                i = data.find(typ)
                if i > 0:
                    j = data.find(b"data", i)
                    if 0 < j and j - i < 16:
                        sz = struct.unpack_from(">I", data, j-4)[0]
                        if 16 < sz < 2*1024*1024:
                            tags[name] = data[j+12:j-4+sz].decode("utf-8", "replace")
    except Exception:
        pass
    return tags

def embedded_lyrics(path, ext):
    tags = read_tags(path, ext)
    for k in ("LYRICS", "UNSYNCEDLYRICS", "UNSYNCED LYRICS"):
        if tags.get(k) and tags[k].strip(): return tags[k]
    return ""

def lyricsd_candidates(title, artist, album=""):
    if not LYRICSD: return []
    q = urllib.parse.urlencode({"title": title, "artist": artist, "album": album})
    req = urllib.request.Request(LYRICSD + "/jsonapi?" + q, headers={"User-Agent": "music-player"})
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read(2*1024*1024)
    try: arr = json.loads(raw.decode("utf-8", "ignore"))
    except Exception: return []
    if isinstance(arr, dict): arr = arr.get("data") or arr.get("results") or [arr]
    out = []
    for c in arr if isinstance(arr, list) else []:
        if isinstance(c, dict) and (c.get("lyrics") or c.get("lrc")):
            out.append({"title": c.get("title",""), "artist": c.get("artist",""),
                        "album": c.get("album",""), "cover": c.get("cover",""),
                        "lyrics": c.get("lyrics") or c.get("lrc"), "source": "lyricsd"})
    return out[:8]

def all_lyrics_candidates(title, artist, album=""):
    """内置四源(网易云/酷狗/QQ/LRCLIB)+可选 lyricsd 合并去重,按匹配度排序。"""
    out, seen = [], set()
    groups = []
    if lyrics_online:
        try: groups.append(lyrics_online.candidates(title, artist, album))
        except Exception: pass
    try: groups.append(lyricsd_candidates(title, artist, album))
    except Exception: pass
    for lst in groups:
        for c in lst:
            sig = hashlib.sha1((c.get("lyrics") or "").encode()).hexdigest()
            if sig in seen: continue
            seen.add(sig); out.append(c)
    if lyrics_online:
        out.sort(key=lambda c: -lyrics_online.score(c, title, artist, album))
    return out[:10]

def backup_file(src, kind, tid):
    os.makedirs(os.path.join(BACKUP_DIR, kind), exist_ok=True)
    dst = os.path.join(BACKUP_DIR, kind, f"{int(time.time())}-{tid}-{os.path.basename(src)}.bak")
    with open(src, "rb") as a, open(dst, "wb") as b:
        while True:
            chunk = a.read(131072)
            if not chunk: break
            b.write(chunk)
    return dst

# ---------- tag writing (adapted from proven tagfix/tagedit2, 2026-12-11) ----------
def _stream_copy(src_f, dst_f, nbytes=None):
    remaining = nbytes
    while True:
        to_read = 262144 if remaining is None else min(262144, remaining)
        if to_read <= 0: break
        buf = src_f.read(to_read)
        if not buf: break
        dst_f.write(buf)
        if remaining is not None: remaining -= len(buf)

def edit_flac(path, updates):
    with open(path, "rb") as f:
        assert f.read(4) == b"fLaC"
        blocks = []
        while True:
            h = f.read(4); last = h[0] & 0x80; typ = h[0] & 0x7f
            ln = int.from_bytes(h[1:4], "big"); blocks.append([typ, f.read(ln)])
            if last: break
        audio_start = f.tell(); vendor = b"music-player"; entries = []
        for typ, payload in blocks:
            if typ == 4:
                o = 0; vl = struct.unpack_from("<I", payload, o)[0]; o += 4
                vendor = payload[o:o+vl]; o += vl
                cnt = struct.unpack_from("<I", payload, o)[0]; o += 4
                for _ in range(cnt):
                    el = struct.unpack_from("<I", payload, o)[0]; o += 4
                    entries.append(payload[o:o+el].decode("utf-8", "replace")); o += el
        done = set(); new_entries = []
        for e in entries:
            k = e.split("=", 1)[0].upper() if "=" in e else ""
            if k in updates:
                if k not in done: new_entries.append(k + "=" + updates[k]); done.add(k)
            else: new_entries.append(e)
        for k, v in updates.items():
            if k not in done: new_entries.append(k + "=" + v)
        vc = struct.pack("<I", len(vendor)) + vendor + struct.pack("<I", len(new_entries))
        for e in new_entries:
            b = e.encode("utf-8"); vc += struct.pack("<I", len(b)) + b
        out_blocks = []; vc_done = False
        for typ, payload in blocks:
            if typ == 4:
                if not vc_done: out_blocks.append([4, vc]); vc_done = True
            elif typ == 1: continue
            else: out_blocks.append([typ, payload])
        if not vc_done: out_blocks.insert(1, [4, vc])
        out_blocks.append([1, b"\x00"*4096])
        tmp = path + ".tagedit-tmp"
        with open(tmp, "wb") as out:
            out.write(b"fLaC")
            for i, (typ, payload) in enumerate(out_blocks):
                last = 0x80 if i == len(out_blocks)-1 else 0
                out.write(bytes([last|typ]) + len(payload).to_bytes(3, "big") + payload)
            f.seek(audio_start); _stream_copy(f, out)
    os.replace(tmp, path)

def _parse_atoms(data, start, end):
    atoms = []; off = start
    while off + 8 <= end:
        size = struct.unpack_from(">I", data, off)[0]; typ = data[off+4:off+8]; header = 8
        if size == 1: size = struct.unpack_from(">Q", data, off+8)[0]; header = 16
        elif size == 0: size = end - off
        if size < header or off + size > end: break
        atoms.append([typ, off, size, header]); off += size
    return atoms

def edit_mp4(path, updates):
    fsize = os.path.getsize(path)
    with open(path, "rb") as f:
        top = []; off = 0
        while off + 8 <= fsize:
            f.seek(off); h = f.read(16)
            size = struct.unpack_from(">I", h, 0)[0]; typ = h[4:8]; header = 8
            if size == 1: size = struct.unpack_from(">Q", h, 8)[0]; header = 16
            elif size == 0: size = fsize - off
            if size < header: break
            top.append([typ, off, size, header]); off += size
        moov = next(a for a in top if a[0] == b"moov")
        mdat = next((a for a in top if a[0] == b"mdat"), None)
        f.seek(moov[1]); moov_data = bytearray(f.read(moov[2]))
        def find(parent, typ, extra=0):
            for a in _parse_atoms(moov_data, parent[1]+parent[3]+extra, parent[1]+parent[2]):
                if a[0] == typ: return a
            return None
        moov_rel = [b"moov", 0, moov[2], moov[3]]
        udta = find(moov_rel, b"udta"); meta = find(udta, b"meta"); ilst = find(meta, b"ilst", 4)
        keymap = {"ARTIST": b"\xa9ART", "TITLE": b"\xa9nam", "ALBUM": b"\xa9alb", "LYRICS": b"\xa9lyr"}
        items = _parse_atoms(moov_data, ilst[1]+8, ilst[1]+ilst[2])
        def make_item(typ, payload): return struct.pack(">I", 8+len(payload)) + typ + payload
        def make_data(flags, raw): return make_item(b"data", struct.pack(">II", flags, 0) + raw)
        new_items = []; done = set()
        for typ, ioff, size, header in items:
            field = [k for k, v in keymap.items() if v == typ]
            if field and field[0] in updates:
                if field[0] not in done:
                    new_items.append(make_item(typ, make_data(1, updates[field[0]].encode("utf-8")))); done.add(field[0])
            else:
                new_items.append(bytes(moov_data[ioff:ioff+size]))
        for k, v in updates.items():
            if k in keymap and k not in done:
                new_items.append(make_item(keymap[k], make_data(1, v.encode("utf-8"))))
        new_ilst = make_item(b"ilst", b"".join(new_items))
        delta = len(new_ilst) - ilst[2]
        new_moov = moov_data[:ilst[1]] + new_ilst + moov_data[ilst[1]+ilst[2]:]
        for anc in (meta, udta, moov_rel):
            struct.pack_into(">I", new_moov, anc[1], anc[2] + delta)
        if delta != 0 and mdat and moov[1] < mdat[1]:
            def walk(start, end):
                for typ, aoff, size, header in _parse_atoms(new_moov, start, end):
                    if typ in (b"stco", b"co64"):
                        count = struct.unpack_from(">I", new_moov, aoff+header+4)[0]
                        pp = aoff + header + 8
                        for _ in range(count):
                            if typ == b"stco":
                                v = struct.unpack_from(">I", new_moov, pp)[0]
                                struct.pack_into(">I", new_moov, pp, v + delta); pp += 4
                            else:
                                v = struct.unpack_from(">Q", new_moov, pp)[0]
                                struct.pack_into(">Q", new_moov, pp, v + delta); pp += 8
                    elif typ in (b"moov", b"trak", b"mdia", b"minf", b"stbl", b"udta", b"edts", b"dinf"):
                        walk(aoff+header, aoff+size)
            walk(8, len(new_moov))
        tmp = path + ".tagedit-tmp"
        with open(tmp, "wb") as out:
            for typ, aoff, size, header in top:
                if typ == b"moov": out.write(new_moov)
                else: f.seek(aoff); _stream_copy(f, out, size)
    os.replace(tmp, path)

def edit_mp3(path, updates):
    with open(path, "rb") as f:
        head = f.read(10); frames = []; audio_start = 0
        if head[:3] == b"ID3":
            size = ((head[6]&0x7f)<<21)|((head[7]&0x7f)<<14)|((head[8]&0x7f)<<7)|(head[9]&0x7f)
            tag = f.read(size); ver = head[3]; off = 0
            while off + 10 <= size:
                fid = tag[off:off+4]
                if fid.strip(b"\x00") == b"": break
                if ver >= 4:
                    fs = ((tag[off+4]&0x7f)<<21)|((tag[off+5]&0x7f)<<14)|((tag[off+6]&0x7f)<<7)|(tag[off+7]&0x7f)
                else:
                    fs = struct.unpack_from(">I", tag, off+4)[0]
                frames.append((fid, tag[off+10:off+10+fs])); off += 10 + fs
            audio_start = 10 + size
        keymap = {"ARTIST": b"TPE1", "TITLE": b"TIT2", "ALBUM": b"TALB"}
        done = set(); new_frames = []
        for fid, payload in frames:
            field = [k for k, v in keymap.items() if v == fid]
            if field and field[0] in updates:
                if field[0] not in done:
                    new_frames.append((fid, b"\x03" + updates[field[0]].encode("utf-8"))); done.add(field[0])
            elif fid == b"USLT" and "LYRICS" in updates:
                if "LYRICS" not in done:
                    new_frames.append((b"USLT", b"\x03chi\x00" + updates["LYRICS"].encode("utf-8"))); done.add("LYRICS")
            else:
                new_frames.append((fid, payload))
        for k, v in updates.items():
            if k in keymap and k not in done:
                new_frames.append((keymap[k], b"\x03" + v.encode("utf-8")))
        if "LYRICS" in updates and "LYRICS" not in done:
            new_frames.append((b"USLT", b"\x03chi\x00" + updates["LYRICS"].encode("utf-8")))
        body = b""
        for fid, payload in new_frames:
            body += fid + struct.pack(">I", len(payload)) + b"\x00\x00" + payload
        size = len(body)
        header = b"ID3\x03\x00\x00" + bytes([(size>>21)&0x7f,(size>>14)&0x7f,(size>>7)&0x7f,size&0x7f])
        tmp = path + ".tagedit-tmp"
        with open(tmp, "wb") as out:
            out.write(header + body); f.seek(audio_start); _stream_copy(f, out)
    os.replace(tmp, path)

def write_tags(path, ext, updates):
    """updates: TITLE/ARTIST/ALBUM/LYRICS。返回是否写了文件。"""
    if ext == ".flac": edit_flac(path, updates); return True
    if ext in (".m4a", ".aac"): edit_mp4(path, updates); return True
    if ext == ".mp3": edit_mp3(path, updates); return True
    return False


# ---------- 播客 / 有声书 v20261230-1710  ----------
CURATED_PODCASTS = [
 # 2026-12-30 按 Apple 播客2026中国区年度热门/垂类榜 + 小宇宙12月热榜整理;
 # 全部在路由器实测可拉取(item+enclosure,近期更新)。小宇宙 feed.xyzfm.space
 # 返回403的节目(岩中花述/天真不天真/知行小酒馆等)不收,免得点了订阅失败。
 {"name":"声动早咖啡","author":"声动活泼","cat":"年度热门","url":"https://www.ximalaya.com/album/51076156.xml"},
 {"name":"凹凸电波","author":"凹凸电波","cat":"年度热门","url":"http://www.ximalaya.com/album/19206382.xml"},
 {"name":"搞钱女孩","author":"就是小辉","cat":"年度热门","url":"https://www.ximalaya.com/album/74797134.xml"},
 {"name":"故事FM","author":"寇爱哲","cat":"年度热门","url":"https://feeds.storyfm.cn/storyfm.xml"},
 {"name":"文化有限","author":"文化有限","cat":"年度热门","url":"https://s1.proxy.wavpub.com/weknownothing.xml"},
 {"name":"日谈公园","author":"日谈公园","cat":"年度热门","url":"http://www.ximalaya.com/album/5574153.xml"},
 {"name":"忽左忽右","author":"JustPod","cat":"年度热门","url":"http://www.ximalaya.com/album/12817863.xml"},
 {"name":"纵横四海","author":"携隐Melody","cat":"年度热门","url":"https://www.ximalaya.com/album/67531569.xml"},
 {"name":"不开玩笑 Jokes Aside","author":"不开玩笑JokesAside","cat":"喜剧","url":"https://proxy.wavpub.com/jokes-aside.xml"},
 {"name":"谐星聊天会","author":"单立人喜剧","cat":"喜剧","url":"https://feeds.danlirencomedy.com/xxlth.xml"},
 {"name":"肥话连篇","author":"肥杰","cat":"喜剧","url":"http://www.ximalaya.com/album/56109512.xml"},
 {"name":"发发大王","author":"发发大王","cat":"喜剧","url":"https://s2.proxy.wavpub.com/fafadawang.xml"},
 {"name":"跑题大会","author":"跑题大会","cat":"喜剧","url":"http://www.ximalaya.com/album/14641355.xml"},
 {"name":"浪里个浪","author":"浪里个浪","cat":"喜剧","url":"https://www.ximalaya.com/album/78283517.xml"},
 {"name":"出逃在即","author":"出逃studio","cat":"喜剧","url":"http://www.ximalaya.com/album/23362550.xml"},
 {"name":"三言两语","author":"三言两语播客","cat":"喜剧","url":"https://www.ximalaya.com/album/51231816.xml"},
 {"name":"怡乐播客","author":"怡楽播客","cat":"喜剧","url":"https://s2.proxy.wavpub.com/yeelokradio.xml"},
 {"name":"半拿铁","author":"潇磊&刘飞","cat":"商业科技","url":"https://proxy.wavpub.com/caffebreve.xml"},
 {"name":"三五环","author":"刘飞Lufy","cat":"商业科技","url":"https://proxy.wavpub.com/35huan.xml"},
 {"name":"贝望录","author":"Withinlink","cat":"商业科技","url":"http://www.ximalaya.com/album/42715423.xml"},
 {"name":"商业就是这样","author":"商业就是这样","cat":"商业科技","url":"http://www.ximalaya.com/album/46587439.xml"},
 {"name":"疯投圈","author":"黄海、Rio","cat":"商业科技","url":"https://crazy.capital/feed"},
 {"name":"科技早知道","author":"声动活泼","cat":"商业科技","url":"https://feeds.fireside.fm/guiguzaozhidao/rss"},
 {"name":"晚点聊","author":"晚点 LatePost","cat":"商业科技","url":"https://feeds.fireside.fm/latetalk/rss"},
 {"name":"硅谷101","author":"硅谷101","cat":"商业科技","url":"https://feeds.fireside.fm/sv101/rss"},
 {"name":"声东击西","author":"ETW Studio","cat":"商业科技","url":"https://feeds.fireside.fm/shengdongjixi/rss"},
 {"name":"展开讲讲","author":"展开讲讲编辑部","cat":"文化生活","url":"http://www.ximalaya.com/album/24672021.xml"},
 {"name":"大内密谈","author":"大内密谈","cat":"文化生活","url":"http://rss.lizhi.fm/rss/14275.xml"},
 {"name":"没理想编辑部","author":"看理想新媒体部","cat":"文化生活","url":"https://api.vistopia.com.cn/rss/program/116.xml"},
 {"name":"限时肤浅","author":"限时肤浅","cat":"文化生活","url":"http://www.ximalaya.com/album/41317943.xml"},
 {"name":"东腔西调","author":"大观天下志","cat":"文化生活","url":"https://www.ximalaya.com/album/41153937.xml"},
 {"name":"不把天聊si","author":"我要WhatYouNeed","cat":"文化生活","url":"http://www.ximalaya.com/album/51103902.xml"},
 {"name":"银杏树下","author":"银杏树下FM","cat":"文化生活","url":"http://www.ximalaya.com/album/51007459.xml"},
 {"name":"螺丝在拧紧","author":"吴琦","cat":"文化生活","url":"http://www.ximalaya.com/album/47008946.xml"},
]
pod_cache = {}  # url -> (ts, show, episodes)
def pod_user(name):
    return data.setdefault("podcasts", {}).setdefault(name,
        {"subs": [], "progress": {}, "prefs": {"speed": 1.25, "sleep": 0}})
def book_user(name):
    return data.setdefault("books", {}).setdefault(name,
        {"progress": {}, "hidden": [], "prefs": {"speed": 1.25, "sleep": 0, "autoNext": True}})
def public_url_ok(url):
    u = urllib.parse.urlparse(url or "")
    if u.scheme not in ("http","https") or not u.hostname or u.username or u.password:
        raise ValueError("RSS 地址不合法")
    host = u.hostname
    try:
        infos = socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)
        ips = [ipaddress.ip_address(i[4][0]) for i in infos]
    except Exception:
        raise ValueError("RSS 域名解析失败")
    blocked = [ipaddress.ip_network(n) for n in
        ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","127.0.0.0/8",
         "169.254.0.0/16","100.64.0.0/10","0.0.0.0/8","224.0.0.0/4")]
    for ip in ips:
        if any(ip in net for net in blocked):
            raise ValueError("RSS 地址不允许指向局域网")
    return u
def fetch_public(url, timeout=12, max_bytes=8*1024*1024):
    for _ in range(4):
        public_url_ok(url)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 music-player podcast", "Accept-Encoding": "gzip"})
        try:
            r = _opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (301,302,303,307,308) and e.headers.get("Location"):
                url = urllib.parse.urljoin(url, e.headers["Location"]); continue
            raise ValueError(f"RSS 返回 {e.code}")
        with r:
            raw = r.read(max_bytes)
            if (r.headers.get("Content-Encoding") or "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                try: raw = gzip.decompress(raw)
                except Exception: raise ValueError("RSS gzip 解压失败")
                if len(raw) > 16*1024*1024: raise ValueError("RSS 太大")
            return raw
    raise ValueError("重定向太多")
def _txt(el, names):
    for name in names:
        for ch in el:
            if ch.tag.split("}")[-1] == name and (ch.text or "").strip():
                return ch.text.strip()
    return ""
def _desc(el, names):
    best = ""
    for name in names:
        v = strip_html(_txt(el, (name,)))
        if len(v) > len(best): best = v
    return best
def _attr(el, name, attr):
    for ch in el:
        if ch.tag.split("}")[-1] == name and ch.get(attr):
            return ch.get(attr)
    return ""
def parse_duration(v):
    v = (v or "").strip()
    if not v: return 0
    try:
        parts = [float(x) for x in v.split(":")]
        sec = 0
        for x in parts: sec = sec*60 + x
        return int(sec)
    except Exception: return 0
def strip_html(v):
    v = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</div>|</h[1-6]>", "\n", v or "")
    v = html_mod.unescape(re.sub(r"<[^>]+>", " ", v))
    lines = [re.sub(r"[ \t\u3000]+", " ", x).strip() for x in v.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()[:6000]
# 播客单集落盘缓存 SWR:有缓存秒回、过期后台低速刷新,重启不冷;失败保留旧缓存。
POD_CACHE_DIR = os.path.join(DATA_DIR if "DATA_DIR" in globals() else BASE, "podcast-cache")
POD_TTL = 6*3600
pod_refreshing = set(); pod_refresh_lock = threading.Lock()
def _pod_cache_file(url):
    return os.path.join(POD_CACHE_DIR, hashlib.sha1(url.encode()).hexdigest() + ".json")
def _pod_disk_load(url):
    d = load_json(_pod_cache_file(url), None)
    if isinstance(d, dict) and d.get("url") == url and isinstance(d.get("show"), dict) and d.get("episodes"):
        return (d.get("ts") or 0, d["show"], d["episodes"])
    return None
def _pod_store(url, show, eps):
    ts = time.time(); pod_cache[url] = (ts, show, eps)
    try:
        os.makedirs(POD_CACHE_DIR, exist_ok=True)
        save_json(_pod_cache_file(url), {"ts": ts, "url": url, "show": show, "episodes": eps})
    except Exception: pass
    return ts
def _pod_cached(url):
    hit = pod_cache.get(url)
    if hit: return hit
    hit = _pod_disk_load(url)
    if hit: pod_cache[url] = hit
    return hit
def _fetch_podcast_remote(url):
    raw = fetch_public(url)
    try: root = ET.fromstring(raw)
    except Exception: raise ValueError("RSS 解析失败，不是有效的播客订阅源")
    ch = root.find("channel")
    if ch is None: raise ValueError("RSS 里没有 channel")
    show = {"id": "p" + hashlib.sha1(url.encode()).hexdigest()[:12], "url": url,
            "title": _txt(ch, ("title",)) or "未命名节目",
            "author": _txt(ch, ("author","managingEditor")),
            "desc": _desc(ch, ("description","summary","subtitle"))[:2000],
            "image": _attr(ch, "image", "href")}
    if not show["image"]:
        img = ch.find("image")
        if img is not None: show["image"] = _txt(img, ("url",))
    eps = []
    for it in ch.findall("item"):
        enc = None
        for ch2 in it:
            if ch2.tag.split("}")[-1] == "enclosure" and ch2.get("url"):
                enc = ch2; break
        if enc is None: continue
        guid = _txt(it, ("guid",)) or enc.get("url")
        date = _txt(it, ("pubDate",))
        try:
            import email.utils as _eu
            ts = int(_eu.parsedate_to_datetime(date).timestamp())
        except Exception: ts = 0
        eps.append({"id": "e" + hashlib.sha1((url+"|"+guid).encode()).hexdigest()[:16],
            "title": _txt(it, ("title",)) or "未命名单集",
            "desc": _desc(it, ("encoded","description","summary","subtitle"))[:1000],
            "date": date, "ts": ts,
            "dur": parse_duration(_txt(it, ("duration",))),
            "audio": enc.get("url"),
            "image": _attr(it, "image", "href") or show["image"]})
        if len(eps) >= 500: break
    if not eps: raise ValueError("RSS 里没有可播的单集")
    _pod_store(url, show, eps)
    if any(c["url"] == url for c in CURATED_PODCASTS):
        try:
            _curated_store(url, show, eps); save_json(CURATED_CACHE_F, curated_cache)
        except Exception: pass
    return show, eps
def _pod_refresh_bg(url):
    with pod_refresh_lock:
        if url in pod_refreshing: return
        pod_refreshing.add(url)
    def run():
        try: _fetch_podcast_remote(url)
        except Exception: pass
        finally:
            with pod_refresh_lock: pod_refreshing.discard(url)
    threading.Thread(target=run, daemon=True).start()
def fetch_podcast(url, force=False):
    hit = _pod_cached(url)
    if hit and not force:
        if time.time() - hit[0] >= POD_TTL: _pod_refresh_bg(url)
        return hit[1], hit[2]
    try:
        return _fetch_podcast_remote(url)
    except Exception:
        if hit: return hit[1], hit[2]
        raise
def pod_page(show, eps, q):
    # 默认最近100集,简介已截1000字;offset/limit/order/q 分页按需。
    try: offset = max(0, int((q.get("offset") or [0])[0]))
    except Exception: offset = 0
    try: limit = min(500, max(1, int((q.get("limit") or [100])[0])))
    except Exception: limit = 100
    items = list(eps)
    kw = ((q.get("q") or [""])[0] or "").strip().lower()
    if kw: items = [e for e in items if kw in (e.get("title") or "").lower()]
    if (q.get("order") or [""])[0] == "asc": items = items[::-1]
    return {"show": show, "episodes": items[offset:offset+limit],
            "total": len(items), "offset": offset, "limit": limit,
            "hasMore": offset + limit < len(items)}

# v20261230-1950 热门封面/介绍 : 内置热门此前只有名字,封面是渐变字块。
# 服务端后台逐个拉 RSS 取封面/介绍落盘缓存,接口只读缓存不阻塞;
# 过期(24h)/缺失时后台低速刷新(逐个+间隔,不影响上网/下载)。
CURATED_CACHE_F = os.path.join(DATA_DIR, "curated-cache.json")
curated_cache = load_json(CURATED_CACHE_F, {"ts": 0, "items": {}})
if not isinstance(curated_cache.get("items"), dict): curated_cache = {"ts": 0, "items": {}}
curated_warming = False
def curated_enriched():
    items = curated_cache.get("items") or {}
    out = []
    for c in CURATED_PODCASTS:
        m = items.get(c["url"]) or {}
        out.append({**c, "image": m.get("image") or "", "desc": m.get("desc") or "",
                    "author": m.get("author") or c["author"],
                    "latest": m.get("latest") or ""})
    return out
def _curated_store(url, show, eps):
    curated_cache.setdefault("items", {})[url] = {
        "image": show.get("image") or "", "desc": (show.get("desc") or "")[:2000],
        "author": show.get("author") or "",
        "latest": eps[0]["title"] if eps else ""}
def _curated_warm_bg():
    # 后台低速预取热门34档+全部已订阅:串行+间隔,不抢上网/下载。
    global curated_warming
    try:
        urls = [c["url"] for c in CURATED_PODCASTS]
        try:
            for pu in (data.get("podcasts") or {}).values():
                for sub in (pu.get("subs") or []):
                    if sub.get("url") and sub["url"] not in urls: urls.append(sub["url"])
        except Exception: pass
        for url in urls:
            hit = _pod_cached(url)
            if hit and time.time() - hit[0] < POD_TTL: continue
            try: _fetch_podcast_remote(url)
            except Exception: pass
            time.sleep(2)
        curated_cache["ts"] = int(time.time())
        save_json(CURATED_CACHE_F, curated_cache)
    finally:
        curated_warming = False
def pod_prefetch_loop():
    time.sleep(15)
    while True:
        curated_maybe_warm(force=True)
        time.sleep(POD_TTL)
def curated_maybe_warm(force=False):
    global curated_warming
    if curated_warming:
        return
    curated_warming = True
    threading.Thread(target=_curated_warm_bg, daemon=True).start()

# v20261230-1880 有声书加载优化: 索引落盘+过期先返回旧索引后台刷新(封面/列表不再等全盘扫描),
# scandir 遍历且不逐文件 getsize(4932 讲的听书扫描明显更快)。
BOOKS_CACHE_F = os.path.join(DATA_DIR, "books-cache.json")
book_cache = load_json(BOOKS_CACHE_F, {"ts": 0, "books": []})
if not isinstance(book_cache.get("books"), list): book_cache = {"ts": 0, "books": []}
book_scanning = False
def scan_books(force=False):
    global book_scanning
    age = time.time() - (book_cache.get("ts") or 0)
    if not force and book_cache["books"]:
        if age >= 600 and not book_scanning:
            book_scanning = True
            threading.Thread(target=_scan_books_bg, daemon=True).start()
        return book_cache["books"]
    if book_scanning and book_cache["books"]:
        return book_cache["books"]
    book_scanning = True
    try: return _scan_books_now()
    finally: book_scanning = False
def _scan_books_bg():
    global book_scanning
    try: _scan_books_now()
    except Exception: pass
    finally: book_scanning = False
def _scan_books_now():
    books = []
    if os.path.isdir(BOOKS_DIR):
        for name in sorted(os.listdir(BOOKS_DIR)):
            root = os.path.join(BOOKS_DIR, name)
            if not os.path.isdir(root) or name.startswith("."): continue
            chapters, covers = [], []
            stack = [root]
            while stack and len(chapters) < 8000:
                cur = stack.pop()
                try: entries = list(os.scandir(cur))
                except Exception: continue
                dirs = []
                for e in entries:
                    if e.name.startswith("."): continue
                    try: is_dir = e.is_dir(follow_symlinks=False)
                    except Exception: continue
                    if is_dir: dirs.append(e.path); continue
                    ext = os.path.splitext(e.name)[1].lower()
                    rel = os.path.relpath(e.path, BOOKS_DIR).replace(os.sep, "/")
                    if ext in PLAYABLE:
                        chapters.append({"id": "b" + hashlib.sha1(rel.encode()).hexdigest()[:16],
                            "title": os.path.splitext(e.name)[0], "rel": rel, "size": 0})
                    elif ext in (".jpg",".jpeg",".png",".webp") and cur == root:
                        covers.append(rel)
                stack.extend(sorted(dirs, reverse=True))
            chapters.sort(key=lambda c: c["rel"])
            cover = None
            for pref in ("cover","folder","front","album","artwork"):
                hit = [c for c in covers if os.path.splitext(os.path.basename(c))[0].lower() == pref]
                if hit: cover = sorted(hit)[0]; break
            if not cover and covers: cover = sorted(covers)[0]
            cover_ver = ""
            if cover:
                try:
                    st = os.stat(os.path.join(BOOKS_DIR, cover))
                    cover_ver = "%d-%d" % (int(st.st_mtime), st.st_size)
                except Exception: pass
            if chapters:
                books.append({"id": "bk" + hashlib.sha1(name.encode()).hexdigest()[:12],
                    "title": name, "author": "本地有声书", "source": "本地音乐",
                    "count": len(chapters), "coverRel": cover, "coverVer": cover_ver,
                    "chapters": chapters})
    # 来源归类为有声书的曲目（已在索引里）
    groups = {}
    for t in index["tracks"]:
        if t.get("cat") == "book" and t.get("playable"):
            key = (t.get("srcName") or "来源") + "|" + (t.get("artist") or "") + "|" + (t.get("album") or "")
            groups.setdefault(key, []).append(t)
    for key, ts in sorted(groups.items()):
        ts.sort(key=lambda t: t["rel"])
        books.append({"id": "bk" + hashlib.sha1(key.encode()).hexdigest()[:12],
            "title": ts[0].get("album") or ts[0].get("artist") or "有声书",
            "author": ts[0].get("artist") or "", "source": ts[0].get("srcName") or "",
            "count": len(ts), "coverRel": None, "coverVer": "",
            "chapters": [{"id": t["id"], "title": t["title"], "rel": t["rel"],
                          "size": t.get("size",0), "trackId": t["id"]} for t in ts]})
    book_cache.update({"ts": time.time(), "books": books})
    try: save_json(BOOKS_CACHE_F, book_cache)
    except Exception: pass
    return books
def book_public(b, prog):
    p = prog.get(b["id"], {})
    return {"id": b["id"], "title": b["title"], "author": b["author"],
            "source": b["source"], "count": b["count"],
            "cover": ("/api/books/cover?id=" + b["id"] + ("&v=" + b["coverVer"] if b.get("coverVer") else "")) if b.get("coverRel") else "",
            "progress": p}

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    _gz_cache = {}
    def log_message(self, *a): pass

    def send_text_file(self, fn, mime, cache):
        # 首页/JS/CSS 走 gzip（外网慢链路少传 4-5 倍），压缩结果按 mtime 缓存，路由器不重复压
        p = os.path.join(BASE, fn)
        try:
            st = os.stat(p)
            with open(p, "rb") as f: body = f.read()
        except Exception:
            return False
        gz = len(body) > 4096 and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if gz:
            hit = H._gz_cache.get(fn)
            if hit and hit[0] == st.st_mtime and hit[1] == st.st_size:
                body = hit[2]
            else:
                body = gzip.compress(body, 6)
                H._gz_cache[fn] = (st.st_mtime, st.st_size, body)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        if gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers(); self.wfile.write(body)
        return True

    def send_json(self, obj, code=200, extra=None):
        body = json.dumps(obj, ensure_ascii=False).encode()
        gz = len(body) > 8192 and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if gz: body = gzip.compress(body, 6)
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if gz: self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra:
            for k, v in extra.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def body_json(self):
        ln = min(int(self.headers.get("Content-Length") or 0), 524288)
        try: return json.loads(self.rfile.read(ln) or b"{}")
        except Exception: return {}

    def user(self):
        cookie = self.headers.get("Cookie") or ""
        m = re.search(r"msess=([A-Za-z0-9_-]+)", cookie)
        if not m: return None
        s = data["sessions"].get(m.group(1))
        if not s or s["exp"] < time.time(): return None
        return s["user"]

    def need_user(self):
        u = self.user()
        if not u: self.send_json({"error": "未登录"}, 401)
        return u

    def make_session(self, name):
        tok = secrets.token_urlsafe(32)
        with lock:
            data["sessions"][tok] = {"user": name, "exp": int(time.time()) + 30*86400}
            data["sessions"] = {k: v for k, v in data["sessions"].items() if v["exp"] > time.time()}
            save_json(DATA_F, data)
        return {"Set-Cookie": f"msess={tok}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000"}

    def is_admin(self, name):
        return bool(name and data["users"].get(name, {}).get("admin"))

    def proxy_remote(self, url, user, pw, range_hdr=None, max_bytes=None):
        headers = {}
        if range_hdr: headers["Range"] = range_hdr
        try:
            r = open_remote(url, user, pw, headers=headers, timeout=30)
        except urllib.error.HTTPError as e:
            self.send_json({"error": f"来源返回 {e.code}"}, 502); return
        except Exception as e:
            self.send_json({"error": "来源连接失败：" + str(e)[:120]}, 502); return
        with r:
            code = getattr(r, "status", 200) or 200
            self.send_response(code)
            for h in ("Content-Type","Content-Length","Content-Range","Accept-Ranges"):
                v = r.headers.get(h)
                if v: self.send_header(h, v)
            if not r.headers.get("Accept-Ranges"):
                self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            left = max_bytes
            while True:
                chunk = r.read(131072 if left is None else min(131072, left))
                if not chunk: break
                try: self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError): break
                if left is not None:
                    left -= len(chunk)
                    if left <= 0: break

    def source_of(self, t):
        return next((x for x in data.get("sources", []) if x["id"] == t.get("src")), None)

    def track_file(self, t):
        if t.get("file"): return t["file"]
        if t.get("src", "local") == "local": return os.path.join(MUSIC, t["rel"])
        return None

    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query); path = u.path
        if path in ("/", "/index.html"):
            if self.send_text_file("index.html", "text/html; charset=utf-8", "no-store"): return
            body = b"<h1>music player</h1>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers(); self.wfile.write(body); return
        STATIC = {"/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
                  "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
                  "/tingting-192.png": ("tingting-192.png", "image/png"),
                  "/tingting-512.png": ("tingting-512.png", "image/png"),
                  "/tingting-maskable-512.png": ("tingting-maskable-512.png", "image/png"),
                  "/tingting-touch-180.png": ("tingting-touch-180.png", "image/png"),
                  "/favicon.png": ("favicon.png", "image/png"),
                  "/favicon.ico": ("favicon.png", "image/png"),
                  "/alt.js": ("alt.js", "text/javascript; charset=utf-8"),
                  "/alt.css": ("alt.css", "text/css; charset=utf-8")}
        if path in STATIC:
            fn, mime = STATIC[path]
            if mime.startswith(("text/", "application/manifest")):
                if self.send_text_file(fn, mime, "no-cache" if fn == "sw.js" else "public, max-age=86400"): return
                self.send_json({"error": "无"}, 404); return
            try:
                with open(os.path.join(BASE, fn), "rb") as f: body = f.read()
            except Exception:
                self.send_json({"error": "无"}, 404); return
            etag = '"' + hashlib.md5(body).hexdigest() + '"'
            if self.headers.get("If-None-Match") == etag:
                self.send_response(304); self.send_header("ETag", etag)
                self.send_header("Cache-Control", "no-cache"); self.end_headers(); return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
            self.end_headers(); self.wfile.write(body); return
        if path in ("/admin", "/admin.html"):
            if self.send_text_file("admin.html", "text/html; charset=utf-8", "no-store"): return
            body = b"<h1>admin</h1>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers(); self.wfile.write(body); return
        if path == "/api/me":
            name = self.user()
            self.send_json({"user": name, "admin": bool(name and data["users"].get(name, {}).get("admin")),
                            "needSetup": not data["users"], "tracks": len(index["tracks"]),
                            "onboard": bool(name and data["users"].get(name, {}).get("onboard", True)),
                            "appearance": data.get("appearance", {}).get(name) if name else None,
                            "version": updater_mod.CURRENT if updater_mod else None,
                            "indexTs": index["ts"]}); return
        name = self.need_user()
        if not name: return
        if path in ("/api/admin/update/check","/api/admin/update/status"):
            if not self.is_admin(name):
                self.send_json({"error":"仅管理员"},403); return
            if not updater_mod:
                self.send_json({"error":"升级模块缺失"},500); return
            if path.endswith("/status"):
                self.send_json(updater_mod.status()); return
            try: self.send_json(updater_mod.check())
            except Exception as e: self.send_json({"error":"检查失败: "+str(e)},502)
            return
        if path == "/api/sync/state":
            with sync_lock:
                st = sync_states.get(name)
            self.send_json(st or {"rev": 0}); return
        if path == "/api/sync/events":
            # SSE: 连接即发当前状态，之后每次状态变更推送；25s 心跳注释
            # 防中间层断开。ThreadingHTTPServer 每连接一线程，设备数少可接受。
            q = queue_mod.Queue(maxsize=64)
            with sync_lock:
                sync_subs.setdefault(name, set()).add(q)
                st = sync_states.get(name)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                self.connection.settimeout(90)
                if st:
                    self.wfile.write(b"data: " + json.dumps(st, ensure_ascii=False).encode() + b"\n\n")
                    self.wfile.flush()
                while True:
                    try:
                        item = q.get(timeout=25)
                        self.wfile.write(b"data: " + json.dumps(item, ensure_ascii=False).encode() + b"\n\n")
                    except queue_mod.Empty:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except Exception:
                pass
            finally:
                with sync_lock:
                    s = sync_subs.get(name)
                    if s:
                        s.discard(q)
                        if not s: sync_subs.pop(name, None)
                self.close_connection = True
            return
        if path == "/api/session/state":
            with sync_lock:
                st = play_sessions.get(name)
            self.send_json(st or {"seq": 0}); return
        if path == "/api/session/events":
            q = queue_mod.Queue(maxsize=64)
            with sync_lock:
                session_subs.setdefault(name, set()).add(q)
                st = play_sessions.get(name)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                self.connection.settimeout(90)
                if st:  # 重连即补最新状态
                    self.wfile.write(b"data: " + json.dumps(st, ensure_ascii=False).encode() + b"\n\n")
                    self.wfile.flush()
                while True:
                    try:
                        item = q.get(timeout=15)
                        self.wfile.write(b"data: " + json.dumps(item, ensure_ascii=False).encode() + b"\n\n")
                    except queue_mod.Empty:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except Exception:
                pass
            finally:
                with sync_lock:
                    s3 = session_subs.get(name)
                    if s3:
                        s3.discard(q)
                        if not s3: session_subs.pop(name, None)
                self.close_connection = True
            return
        if path == "/api/alt-sync/state":
            with sync_lock:
                st = alt_sync_states.get(name)
            self.send_json(st or {"rev": 0}); return
        if path == "/api/alt-sync/events":
            q = queue_mod.Queue(maxsize=64)
            with sync_lock:
                alt_sync_subs.setdefault(name, set()).add(q)
                st = alt_sync_states.get(name)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                self.connection.settimeout(90)
                if st:
                    self.wfile.write(b"data: " + json.dumps(st, ensure_ascii=False).encode() + b"\n\n")
                    self.wfile.flush()
                while True:
                    try:
                        item = q.get(timeout=25)
                        self.wfile.write(b"data: " + json.dumps(item, ensure_ascii=False).encode() + b"\n\n")
                    except queue_mod.Empty:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except Exception:
                pass
            finally:
                with sync_lock:
                    s2 = alt_sync_subs.get(name)
                    if s2:
                        s2.discard(q)
                        if not s2: alt_sync_subs.pop(name, None)
                self.close_connection = True
            return
        if path == "/api/library":
            self.send_json({"tracks": [public_track(t) for t in index["tracks"] if t.get("cat","music")=="music"]}); return
        if path == "/api/home":
            hist = data["history"].get(name, [])
            recent, seen = [], set()
            for h in reversed(hist):
                if h["id"] in by_id and h["id"] not in seen:
                    seen.add(h["id"]); recent.append(public_track(by_id[h["id"]]))
                if len(recent) >= 20: break
            counts, acounts = {}, {}
            for h in hist:
                counts[h["id"]] = counts.get(h["id"], 0) + 1
                if h["id"] in by_id:
                    a = by_id[h["id"]]["artist"]; acounts[a] = acounts.get(a, 0) + 1
            top = [public_track(by_id[i]) for i, _ in sorted(counts.items(), key=lambda x: -x[1]) if i in by_id][:20]
            top_artists = [a for a, _ in sorted(acounts.items(), key=lambda x: -x[1])][:12]
            fav = set(top_artists[:5]); played = set(counts)
            rec = [public_track(t) for t in index["tracks"]
                   if t["playable"] and t["artist"] in fav and t["id"] not in played][:30]
            if len(rec) < 10:
                rest = [public_track(t) for t in index["tracks"] if t["playable"] and t["id"] not in played]
                secrets.SystemRandom().shuffle(rest); rec += rest[:30-len(rec)]
            favs=[public_track(by_id[i]) for i in reversed(data["favorites"].get(name,[])) if i in by_id]
            self.send_json({"recent": recent, "top": top, "topArtists": top_artists, "recommend": rec, "favorites": favs,
                            "layout": clean_layout(data.get("homeLayout", {}).get(name))}); return
        if path == "/api/transcode":
            t = by_id.get((q.get("id") or [""])[0])
            if not t: self.send_json({"error": "无"}, 404); return
            self.send_json({"codec": track_codec(t), "status": tc_ensure(t),
                            "transcoder": bool(FFMPEG)}); return
        if path == "/api/stream":
            t = by_id.get((q.get("id") or [""])[0])
            if not t or not t["playable"]: self.send_json({"error": "不可播"}, 404); return
            if (q.get("fmt") or [""])[0] == "flac":
                if tc_ready(t): self.serve_file(tc_path(t)); return
                st = tc_ensure(t)
                self.send_json({"error": "转码中" if st=="pending" else "转码缓存未就绪",
                                "status": st}, 503); return
            f = self.track_file(t)
            if f: self.serve_file(f); return
            src = self.source_of(t)
            if t.get("url") and src:
                self.proxy_remote(t["url"], src.get("user",""), src.get("pass",""),
                                  self.headers.get("Range")); return
            if t.get("smbPath") and src and smb2_mod:
                self.serve_smb(t, src); return
            self.send_json({"error": "来源不可用"}, 502); return
        if path == "/api/cover":
            t = by_id.get((q.get("id") or [""])[0])
            if not t: self.send_json({"error": "无"}, 404); return
            src = self.source_of(t)
            if t.get("coverUrl") and src:
                self.proxy_remote(t["coverUrl"], src.get("user",""), src.get("pass",""),
                                  max_bytes=4*1024*1024); return
            if t.get("cover") and t.get("smbPath") and src and smb2_mod:
                self.serve_smb({"size": 0, "rel": t["cover"]}, src, path=t["cover"]); return
            if t.get("cover"):
                pth = t["cover"] if os.path.isabs(t["cover"]) else os.path.join(MUSIC, t["cover"])
                if os.path.exists(pth): self.serve_file(pth); return
            ext = os.path.splitext(t["rel"])[1].lower()
            got = None
            f = self.track_file(t)
            if f and os.path.exists(f):
                got = embedded_cover(f, ext)
            elif t.get("url") and src:
                try:
                    with open_remote(t["url"], src.get("user",""), src.get("pass",""),
                                     headers={"Range": "bytes=0-8388607"}, timeout=20) as r:
                        head = r.read(8*1024*1024)
                    tmpf = os.path.join(DATA_DIR, "covers-cache", "head-" + t["id"] + ext)
                    os.makedirs(os.path.dirname(tmpf), exist_ok=True)
                    with open(tmpf, "wb") as fh: fh.write(head)
                    got = embedded_cover(tmpf, ext)
                    try: os.remove(tmpf)
                    except Exception: pass
                except Exception:
                    got = None
            elif t.get("smbPath") and src and smb2_mod:
                try:
                    with smb2_mod.SMB2(src["host"], src["share"], src.get("user",""),
                                       src.get("pass",""), src.get("domain",""), timeout=20) as c:
                        head, _ = c.read_range(t["smbPath"], 0, 8*1024*1024)
                    tmpf = os.path.join(DATA_DIR, "covers-cache", "head-" + t["id"] + ext)
                    os.makedirs(os.path.dirname(tmpf), exist_ok=True)
                    with open(tmpf, "wb") as fh: fh.write(head)
                    got = embedded_cover(tmpf, ext)
                    try: os.remove(tmpf)
                    except Exception: pass
                except Exception:
                    got = None
            if not got:
                for sib in index["tracks"]:
                    if sib["id"] == t["id"] or sib["artist"] != t["artist"] or sib["album"] != t["album"]:
                        continue
                    if sib.get("coverUrl") and self.source_of(sib):
                        ss = self.source_of(sib)
                        self.proxy_remote(sib["coverUrl"], ss.get("user",""), ss.get("pass",""),
                                          max_bytes=4*1024*1024); return
                    if sib.get("cover") and not sib.get("smbPath"):
                        pth = sib["cover"] if os.path.isabs(sib["cover"]) else os.path.join(MUSIC, sib["cover"])
                        if os.path.exists(pth): self.serve_file(pth); return
                    sf = self.track_file(sib)
                    if sf and os.path.exists(sf):
                        got = embedded_cover(sf, os.path.splitext(sib["rel"])[1].lower())
                        if got: break
            if not got:
                try:
                    pt = public_track(t)
                    key = hashlib.sha1((pt["artist"]+"|"+pt["album"]).encode()).hexdigest()[:16]
                    cdir = os.path.join(DATA_DIR, "covers-cache"); os.makedirs(cdir, exist_ok=True)
                    cf = os.path.join(cdir, key + ".img")
                    if os.path.exists(cf):
                        self.serve_file(cf); return
                    if not os.path.exists(cf + ".none"):
                        cands = all_lyrics_candidates(pt["title"], pt["artist"], pt["album"])
                        cands.sort(key=lambda c: 0 if c.get("album") == pt["album"] else 1)
                        for c in cands:
                            url = c.get("cover") or ""
                            if not url.startswith(("http://","https://")): continue
                            req = urllib.request.Request(url, headers={"User-Agent":"music-player"})
                            with urllib.request.urlopen(req, timeout=8) as r:
                                blob = r.read(2*1024*1024)
                            if blob[:3] == b"\xff\xd8\xff" or blob[:8] == b"\x89PNG\r\n\x1a\n":
                                with open(cf, "wb") as fh: fh.write(blob)
                                got = ("image/jpeg" if blob[:3]==b"\xff\xd8\xff" else "image/png", blob)
                                break
                        if not got:
                            open(cf + ".none", "w").close()
                except Exception:
                    pass
            if got:
                mime, blob = got
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(blob)))
                self.send_header("Cache-Control", "private, max-age=86400")
                self.end_headers(); self.wfile.write(blob); return
            self.send_json({"error": "无封面"}, 404); return
        if path == "/api/lyrics":
            t = by_id.get((q.get("id") or [""])[0])
            if not t: self.send_json({"lrc": "", "source": ""}); return
            off = data["lyricOffsets"].get(name,{}).get(t["id"],0)
            def send_lrc(text, source):
                self.send_json({"lrc": text, "source": source, "offset": off})
            src = self.source_of(t)
            raw = None
            try:
                if t.get("lrcUrl") and src:
                    with open_remote(t["lrcUrl"], src.get("user",""), src.get("pass",""), timeout=15) as r:
                        raw = r.read(262144)
                elif t.get("lrc") and t.get("smbPath") and src and smb2_mod:
                    with smb2_mod.SMB2(src["host"], src["share"], src.get("user",""),
                                       src.get("pass",""), src.get("domain",""), timeout=15) as c:
                        raw, _ = c.read_range(t["lrc"], 0, 262144)
                elif t.get("lrc"):
                    pth = t["lrc"] if os.path.isabs(t["lrc"]) else os.path.join(MUSIC, t["lrc"])
                    if os.path.exists(pth):
                        with open(pth, "rb") as fh: raw = fh.read(262144)
            except Exception:
                raw = None
            if raw:
                text = None
                for enc in ("utf-8", "gb18030"):
                    try: text = raw.decode(enc); break
                    except Exception: pass
                if text and text.strip():
                    send_lrc(text, "文件 .lrc"); return
            ext = os.path.splitext(t["rel"])[1].lower()
            f = self.track_file(t)
            if f and os.path.exists(f):
                emb = embedded_lyrics(f, ext)
                if emb.strip():
                    send_lrc(emb, "内嵌歌词"); return
            cache_f = os.path.join(CACHE_DIR, t["id"] + ".lrc")
            if os.path.exists(cache_f):
                with open(cache_f, encoding="utf-8", errors="ignore") as f: text = f.read(262144)
                if text.strip():
                    self.send_json({"lrc": text, "source": "在线歌词缓存", "offset": data["lyricOffsets"].get(name,{}).get(t["id"],0)}); return
            pt = public_track(t)
            try:
                cands = all_lyrics_candidates(pt["title"], pt["artist"], pt["album"])
            except Exception:
                cands = []
            if cands:
                text = cands[0]["lyrics"]
                try:
                    os.makedirs(CACHE_DIR, exist_ok=True)
                    with open(cache_f, "w", encoding="utf-8") as f: f.write(text)
                except Exception: pass
                self.send_json({"lrc": text, "source": "在线歌词 · " + (cands[0].get("source") or "内置"), "offset": data["lyricOffsets"].get(name,{}).get(t["id"],0)}); return
            self.send_json({"lrc": "", "source": ""}); return
        if path == "/api/lyrics/search":
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            try:
                cands = all_lyrics_candidates((q.get("title") or [""])[0],
                    (q.get("artist") or [""])[0], (q.get("album") or [""])[0])
            except Exception as e:
                self.send_json({"error": "歌词搜索失败：" + str(e)[:120]}, 502); return
            self.send_json({"candidates": cands}); return
        if path == "/api/tags":
            t = by_id.get((q.get("id") or [""])[0])
            if not t: self.send_json({"error": "无"}, 404); return
            ext = os.path.splitext(t["rel"])[1].lower()
            _f = self.track_file(t)
            ft = read_tags(_f, ext) if _f and os.path.exists(_f) else {}
            pt = public_track(t)
            self.send_json({"display": {k: pt[k] for k in ("title","artist","album")},
                "file": {"title": ft.get("TITLE",""), "artist": ft.get("ARTIST",""),
                         "album": ft.get("ALBUM","")},
                "ext": t["ext"], "hasLrc": bool(t.get("lrc")),
                "writable": bool(_f) and ext in (".flac", ".m4a", ".aac", ".mp3")}); return

        if path == "/api/podcasts":
            pu = pod_user(name)
            curated_maybe_warm()
            self.send_json({"subs": pu["subs"], "curated": curated_enriched(),
                            "progress": pu["progress"], "prefs": pu["prefs"]}); return
        if path == "/api/podcasts/preview":
            # v20261230-1950 热门独立介绍页:未订阅也能看介绍+试听单集。
            # 只允许内置热门的 RSS(任意地址走订阅流程),防拿预览当抓取代理。
            url = (q.get("url") or [""])[0]
            if not any(c["url"] == url for c in CURATED_PODCASTS):
                self.send_json({"error": "只能预览内置热门节目"}, 400); return
            try:
                show, eps = fetch_podcast(url, force=(q.get("refresh") or [""])[0] == "1")
            except Exception as e:
                self.send_json({"error": str(e)[:200]}, 502); return
            out = pod_page(show, eps, q)
            out["subscribed"] = any(x["url"] == url for x in pod_user(name)["subs"])
            out["progress"] = pod_user(name)["progress"]
            self.send_json(out); return
        if path == "/api/podcasts/episodes":
            sid = (q.get("id") or [""])[0]
            sub = next((x for x in pod_user(name)["subs"] if x["id"] == sid), None)
            if not sub: self.send_json({"error": "未订阅这个节目"}, 404); return
            try:
                show, eps = fetch_podcast(sub["url"], force=(q.get("refresh") or [""])[0] == "1")
            except Exception as e:
                self.send_json({"error": str(e)[:200]}, 502); return
            out = pod_page(show, eps, q)
            out["progress"] = pod_user(name)["progress"]
            self.send_json(out); return
        if path == "/api/podcasts/latest":
            # 服务端汇总缓存:只读落盘/内存缓存秒回,缺失/过期后台刷新。
            items = []
            for sub in pod_user(name)["subs"][:20]:
                hit = _pod_cached(sub.get("url") or "")
                if not hit or time.time() - hit[0] >= POD_TTL:
                    if sub.get("url"): _pod_refresh_bg(sub["url"])
                if hit:
                    for e in hit[2][:3]: items.append({"show": hit[1], "ep": e})
            items.sort(key=lambda x: x["ep"].get("ts") or 0, reverse=True)
            self.send_json({"items": items[:40],
                            "progress": pod_user(name)["progress"]}); return
        if path == "/api/books":
            bu = book_user(name)
            books = scan_books(force=(q.get("refresh") or [""])[0] == "1")
            self.send_json({"books": [book_public(b, bu["progress"]) for b in books],
                            "hidden": bu["hidden"], "prefs": bu["prefs"],
                            "dir": os.path.basename(os.path.normpath(BOOKS_DIR)) or BOOKS_DIR}); return
        if path == "/api/books/chapters":
            bid = (q.get("id") or [""])[0]
            b = next((x for x in scan_books() if x["id"] == bid), None)
            if not b: self.send_json({"error": "没有这本书"}, 404); return
            self.send_json({"book": book_public(b, book_user(name)["progress"]),
                            "chapters": [{k: c.get(k) for k in ("id","title","size","trackId")}
                                         for c in b["chapters"]]}); return
        if path == "/api/books/cover":
            bid = (q.get("id") or [""])[0]
            b = next((x for x in scan_books() if x["id"] == bid), None)
            if not b or not b.get("coverRel"): self.send_json({"error": "无封面"}, 404); return
            pth = os.path.realpath(os.path.join(BOOKS_DIR, b["coverRel"]))
            if not pth.startswith(os.path.realpath(BOOKS_DIR) + os.sep):
                self.send_json({"error": "路径不合法"}, 400); return
            self.serve_file(pth, cache=True); return
        if path == "/api/books/stream":
            bid = (q.get("id") or [""])[0]; cid = (q.get("ch") or [""])[0]
            b = next((x for x in scan_books() if x["id"] == bid), None)
            c = next((x for x in (b or {}).get("chapters", []) if x["id"] == cid), None)
            if not c: self.send_json({"error": "没有这一讲"}, 404); return
            if c.get("trackId"):
                t = by_id.get(c["trackId"])
                if not t: self.send_json({"error": "来源不可用"}, 404); return
                f = self.track_file(t)
                if f: self.serve_file(f); return
                src = self.source_of(t)
                if t.get("url") and src:
                    self.proxy_remote(t["url"], src.get("user",""), src.get("pass",""),
                                      self.headers.get("Range")); return
                if t.get("smbPath") and src and smb2_mod:
                    self.serve_smb(t, src); return
                self.send_json({"error": "来源不可用"}, 502); return
            pth = os.path.realpath(os.path.join(BOOKS_DIR, c["rel"]))
            if not pth.startswith(os.path.realpath(BOOKS_DIR) + os.sep):
                self.send_json({"error": "路径不合法"}, 400); return
            self.serve_file(pth); return
        if path == "/api/sources":
            if not self.is_admin(name):
                self.send_json({"error": "仅管理员"}, 403); return
            self.send_json({"scanning": scanning,
                "local": {"name": "本地音乐", "path": MUSIC,
                          "count": sum(1 for t in index["tracks"] if t.get("src","local") == "local")},
                "sources": [source_public(x) for x in data.get("sources", [])]}); return
        if path == "/api/admin/invites":
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            self.send_json({"invites": data["invites"],
                            "users": sorted(data["users"].keys())}); return
        if path == "/api/admin/overview":
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            tracks=index["tracks"]; exts={}
            for t in tracks: exts[t["ext"]]=exts.get(t["ext"],0)+1
            now=time.time(); sess={}
            for v in data["sessions"].values():
                if v.get("exp",0)>now: sess[v["user"]]=sess.get(v["user"],0)+1
            users=[{"name":u,"admin":bool(r.get("admin")),
                    "plays":len(data["history"].get(u,[])),
                    "favorites":len(data["favorites"].get(u,[])),
                    "sessions":sess.get(u,0)} for u,r in sorted(data["users"].items())]
            self.send_json({"scanning":scanning,"invites":data["invites"],"users":users,
              "stats":{"tracks":len(tracks),"playable":sum(1 for t in tracks if t["playable"]),
              "artists":len({t["artist"] for t in tracks}),
              "albums":len({(t["artist"],t["album"]) for t in tracks}),
              "sizeGB":round(sum(t.get("size",0) for t in tracks)/1e9,1),
              "exts":dict(sorted(exts.items(),key=lambda x:-x[1])),"indexTs":index["ts"]}}); return
        self.send_json({"error": "404"}, 404)

    def serve_smb(self, t, src, path=None, mime=None):
        size = t.get("size") or 0
        start, end, code = 0, (size - 1 if size else 0), 200
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and (m.group(1) or m.group(2)) and size:
            if m.group(1): start = int(m.group(1))
            if m.group(2): end = min(int(m.group(2)), size - 1)
            code = 206
        try:
            c = smb2_mod.SMB2(src["host"], src["share"], src.get("user",""),
                              src.get("pass",""), src.get("domain",""), timeout=30).open()
        except Exception as e:
            self.send_json({"error": "SMB 连接失败：" + str(e)[:120]}, 502); return
        try:
            if not size:
                _, size = c.read_range(path or t["smbPath"], 0, 1)
                end = size - 1
            ext = os.path.splitext(path or t["rel"])[1].lower()
            mime = mime or {".flac":"audio/flac",".m4a":"audio/mp4",".mp3":"audio/mpeg",
                    ".wav":"audio/wav",".aac":"audio/aac",".jpg":"image/jpeg",
                    ".jpeg":"image/jpeg",".png":"image/png",".webp":"image/webp"}.get(ext, "application/octet-stream")
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(max(0, end - start + 1)))
            if code == 206: self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            pos = start
            while pos <= end:
                data_chunk, _ = c.read_range(path or t["smbPath"], pos, min(1048576, end - pos + 1))
                if not data_chunk: break
                try: self.wfile.write(data_chunk)
                except (BrokenPipeError, ConnectionResetError): break
                pos += len(data_chunk)
        except Exception:
            pass
        finally:
            c.close()

    def serve_file(self, p, cache=False):
        if not os.path.isfile(p): self.send_json({"error": "404"}, 404); return
        size = os.path.getsize(p)
        mime = mimetypes.guess_type(p)[0] or "application/octet-stream"
        ext = os.path.splitext(p)[1].lower()
        mime = {".flac":"audio/flac",".m4a":"audio/mp4",".mp3":"audio/mpeg",
                ".wav":"audio/wav",".aac":"audio/aac"}.get(ext, mime)
        start, end = 0, size - 1
        rng = self.headers.get("Range") or ""
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        code = 200
        if m and (m.group(1) or m.group(2)):
            if m.group(1): start = int(m.group(1))
            if m.group(2): end = min(int(m.group(2)), size - 1)
            if start > end or start >= size:
                self.send_response(416); self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0"); self.end_headers(); return
            code = 206
        etag = ""
        if cache:
            try:
                st = os.stat(p); etag = '"%d-%d"' % (int(st.st_mtime), st.st_size)
            except Exception: pass
            if etag and (self.headers.get("If-None-Match") or "") == etag:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", "private, max-age=86400")
                self.send_header("Content-Length", "0"); self.end_headers(); return
        self.send_response(code)
        self.send_header("Content-Type", mime)
        if cache:
            self.send_header("Cache-Control", "private, max-age=86400")
            if etag: self.send_header("ETag", etag)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if code == 206: self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with open(p, "rb") as f:
            f.seek(start); left = end - start + 1
            while left > 0:
                chunk = f.read(min(131072, left))
                if not chunk: break
                try: self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError): break
                left -= len(chunk)

    def do_POST(self):
        path = urlparse(self.path).path
        b = self.body_json()
        if path == "/api/setup":
            if data["users"]: self.send_json({"error": "已初始化"}, 400); return
            name = (b.get("user") or "").strip(); pw = b.get("pass") or ""
            if not name or len(pw) < 4: self.send_json({"error": "用户名/密码太短"}, 400); return
            salt = secrets.token_hex(16)
            with lock:
                data["users"][name] = {"salt": salt, "hash": hash_pw(pw, salt), "admin": True, "onboard": False}
                save_json(DATA_F, data)
            self.send_json({"ok": True}, extra=self.make_session(name)); return
        if path == "/api/login":
            name = (b.get("user") or "").strip(); pw = b.get("pass") or ""
            rec = data["users"].get(name)
            if not rec or hash_pw(pw, rec["salt"]) != rec["hash"]:
                self.send_json({"error": "用户名或密码不对"}, 401); return
            self.send_json({"ok": True}, extra=self.make_session(name)); return
        if path == "/api/register":
            name = (b.get("user") or "").strip(); pw = b.get("pass") or ""
            code = (b.get("invite") or "").strip().upper()
            if not name or len(pw) < 4: self.send_json({"error": "用户名/密码太短"}, 400); return
            if name in data["users"]: self.send_json({"error": "用户名已存在"}, 400); return
            with lock:
                inv = next((i for i in data["invites"]
                            if i["code"] == code and i["used"] < i["times"]
                            and (not i["exp"] or i["exp"] > time.time())), None)
                if not inv: self.send_json({"error": "邀请码无效或已用完"}, 400); return
                inv["used"] += 1; inv.setdefault("usedBy", []).append(name)
                salt = secrets.token_hex(16)
                data["users"][name] = {"salt": salt, "hash": hash_pw(pw, salt), "admin": False}
                save_json(DATA_F, data)
            self.send_json({"ok": True}, extra=self.make_session(name)); return
        name = self.need_user()
        if not name: return
        if path == "/api/onboard":
            with lock:
                if name in data["users"]:
                    data["users"][name]["onboard"] = bool(b.get("done", True))
                    save_json(DATA_F, data)
            self.send_json({"ok": True}); return
        if path == "/api/logout":
            self.send_json({"ok": True}, extra={"Set-Cookie": "msess=; Path=/; Max-Age=0"}); return
        if path == "/api/sync/state":
            dev = str(b.get("deviceId") or "")[:64]
            active = str(b.get("activeDevice") or dev)[:64]
            if not dev:
                self.send_json({"error": "no device"}, 400); return
            qids = [i for i in (b.get("queueIds") or []) if i in by_id][:500]
            tid = b.get("trackId") if b.get("trackId") in by_id else (qids[0] if qids else None)
            if not tid:
                self.send_json({"error": "no track"}, 400); return
            try: qi = int(b.get("qi") or 0)
            except Exception: qi = 0
            qi = max(0, min(qi, len(qids) - 1)) if qids else 0
            if qids and qids[qi] != tid and tid in qids:
                qi = qids.index(tid)
            try: pos = max(0.0, float(b.get("position") or 0))
            except Exception: pos = 0.0
            try: dur = max(0.0, float(b.get("duration") or 0))
            except Exception: dur = 0.0
            try: mode = int(b.get("mode") or 0)
            except Exception: mode = 0
            mode = mode if mode in (0, 1, 2) else 0
            with sync_lock:
                prev = sync_states.get(name)
                # 心跳只是位置刷新：若期间已有更新的状态（例如另一台
                # 设备刚点了暂停），拒绝覆盖并把当前状态回给它应用。
                if b.get("heartbeat") and prev and (
                        prev.get("activeDevice") != dev
                        or int(b.get("baseRev") or 0) != prev.get("rev", 0)):
                    tr0 = by_id.get(tid) or {}
                    session_update(name, "music", dev, active,
                                   str(b.get("deviceName") or "")[:32],
                                   bool(b.get("playing")), pos, dur,
                                   str(tr0.get("title") or "")[:200],
                                   str(tr0.get("artist") or "")[:200], tid, True)
                    self.send_json({"ok": False, "rev": prev["rev"], "state": prev})
                    return
                st = {"rev": (prev["rev"] + 1) if prev else 1,
                      "origin": dev, "activeDevice": active,
                      "deviceName": str(b.get("deviceName") or "")[:32],
                      "trackId": tid, "queueIds": qids, "qi": qi,
                      "position": round(pos, 2), "duration": round(dur, 2),
                      "playing": bool(b.get("playing")), "mode": mode,
                      "updatedAt": int(time.time() * 1000)}
                sync_states[name] = st
            sync_broadcast(name, st)
            tr = by_id.get(tid) or {}
            session_update(name, "music", dev, active, st["deviceName"],
                           st["playing"], pos, dur,
                           str(tr.get("title") or "")[:200],
                           str(tr.get("artist") or "")[:200], tid,
                           bool(b.get("heartbeat")))
            self.send_json({"ok": True, "rev": st["rev"]}); return
        if path == "/api/alt-sync/state":
            dev = str(b.get("deviceId") or "")[:64]
            if not dev or b.get("kind") not in ("podcast", "book"):
                self.send_json({"error": "bad state"}, 400); return
            def _s(v, n=500): return str(v or "")[:n]
            def _f(v):
                try: return max(0.0, float(v or 0))
                except Exception: return 0.0
            payload = {}
            if b["kind"] == "podcast":
                sh, ep = b.get("show") or {}, b.get("ep") or {}
                if not ep.get("id") or not ep.get("audio"):
                    self.send_json({"error": "no ep"}, 400); return
                payload = {"show": {"id": _s(sh.get("id"),128), "title": _s(sh.get("title"),200),
                                    "image": _s(sh.get("image"),1000), "url": _s(sh.get("url"),1000)},
                           "ep": {"id": _s(ep.get("id"),128), "title": _s(ep.get("title"),300),
                                  "audio": _s(ep.get("audio"),1000), "image": _s(ep.get("image"),1000),
                                  "desc": _s(ep.get("desc"),2000), "date": _s(ep.get("date"),40)}}
            else:
                bk = b.get("book") or {}
                if not bk.get("id"):
                    self.send_json({"error": "no book"}, 400); return
                payload = {"book": {"id": _s(bk.get("id"),128), "title": _s(bk.get("title"),200),
                                    "cover": _s(bk.get("cover"),1000)},
                           "chIndex": max(0, int(b.get("chIndex") or 0)),
                           "chId": _s(b.get("chId"),128), "chTitle": _s(b.get("chTitle"),300)}
            with sync_lock:
                prev = alt_sync_states.get(name)
                if b.get("heartbeat") and prev and (
                        prev.get("activeDevice") != dev
                        or int(b.get("baseRev") or 0) != prev.get("rev", 0)):
                    if b["kind"] == "podcast":
                        _t0 = payload["ep"]["title"]; _s0 = payload["show"]["title"]; _i0 = payload["ep"]["id"]
                    else:
                        _t0 = payload["chTitle"]; _s0 = payload["book"]["title"]
                        _i0 = payload["book"]["id"] + ":" + str(payload["chIndex"])
                    session_update(name, b["kind"], dev,
                                   str(b.get("activeDevice") or dev)[:64],
                                   _s(b.get("deviceName"), 32),
                                   bool(b.get("playing")),
                                   _f(b.get("position")), _f(b.get("duration")),
                                   _t0, _s0, _i0, True)
                    self.send_json({"ok": False, "rev": prev["rev"], "state": prev})
                    return
                st = {"rev": (prev["rev"] + 1) if prev else 1,
                      "origin": dev,
                      "activeDevice": str(b.get("activeDevice") or dev)[:64],
                      "deviceName": _s(b.get("deviceName"), 32),
                      "kind": b["kind"], "position": round(_f(b.get("position")), 2),
                      "duration": round(_f(b.get("duration")), 2),
                      "playing": bool(b.get("playing")),
                      "speed": min(3.0, max(0.5, _f(b.get("speed")) or 1.25)),
                      "updatedAt": int(time.time() * 1000), **payload}
                alt_sync_states[name] = st
            sync_broadcast(name, st, alt_sync_subs)
            if b["kind"] == "podcast":
                _t, _s2, _i = st["ep"]["title"], st["show"]["title"], st["ep"]["id"]
            else:
                _t, _s2, _i = st["chTitle"], st["book"]["title"], st["book"]["id"] + ":" + str(st["chIndex"])
            session_update(name, b["kind"], dev, st["activeDevice"],
                           st["deviceName"], st["playing"],
                           st["position"], st["duration"], _t, _s2, _i,
                           bool(b.get("heartbeat")))
            self.send_json({"ok": True, "rev": st["rev"]}); return
        if path == "/api/played":
            tid = b.get("id")
            if tid in by_id:
                with lock:
                    h = data["history"].setdefault(name, [])
                    h.append({"id": tid, "ts": int(time.time())})
                    data["history"][name] = h[-2000:]
                    save_json(DATA_F, data)
            self.send_json({"ok": True}); return
        if path == "/api/favorite":
            tid=b.get("id")
            if tid not in by_id: self.send_json({"error":"无此歌"},404); return
            with lock:
                favs=data["favorites"].setdefault(name,[])
                if b.get("on"):
                    if tid not in favs: favs.append(tid)
                elif tid in favs: favs.remove(tid)
                save_json(DATA_F,data)
            self.send_json({"ok":True,"favorites":data["favorites"].get(name,[])}); return
        if path == "/api/favorites/merge":
            ids=[i for i in (b.get("ids") or []) if i in by_id][:2000]
            with lock:
                favs=data["favorites"].setdefault(name,[])
                for i in ids:
                    if i not in favs: favs.append(i)
                save_json(DATA_F,data)
            self.send_json({"ok":True,"favorites":data["favorites"].get(name,[])}); return
        if path == "/api/admin/invite":
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            code = "-".join(secrets.token_hex(2).upper() for _ in range(3))
            days = int(b.get("days") or 30); times = max(1, int(b.get("times") or 1))
            inv = {"code": code, "used": 0, "times": times,
                   "exp": int(time.time()) + days*86400 if days else 0, "usedBy": []}
            with lock:
                data["invites"].append(inv); save_json(DATA_F, data)
            self.send_json({"invite": inv}); return
        if path == "/api/lyrics/offset":
            tid=b.get("id")
            if tid not in by_id: self.send_json({"error":"无此歌"},404); return
            try: off=max(-10.0,min(10.0,round(float(b.get("offset") or 0),1)))
            except Exception: off=0
            with lock:
                m=data["lyricOffsets"].setdefault(name,{})
                if off: m[tid]=off
                else: m.pop(tid,None)
                save_json(DATA_F,data)
            self.send_json({"ok":True,"offset":off}); return
        if path == "/api/lyrics/save":
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            t = by_id.get(b.get("id") or "")
            text = b.get("lrc") or ""
            if not t or not text.strip():
                self.send_json({"error": "歌词为空"}, 400); return
            if len(text) > 262144:
                self.send_json({"error": "歌词太长"}, 400); return
            backed = None
            _f = self.track_file(t)
            with lock:
                if _f:
                    p = os.path.splitext(_f)[0] + ".lrc"
                    if os.path.exists(p): backed = backup_file(p, "lyrics", t["id"])
                    tmp = p + ".tmp"
                    with open(tmp, "w", encoding="utf-8") as fh: fh.write(text)
                    os.replace(tmp, p)
                    t["lrc"] = os.path.relpath(p, MUSIC) if t.get("src","local") == "local" else p
                    save_json(INDEX_F, index)
                    cache_f = os.path.join(CACHE_DIR, t["id"] + ".lrc")
                    if os.path.exists(cache_f):
                        try: os.remove(cache_f)
                        except Exception: pass
                else:
                    # 远程源只写本地歌词缓存，不回写 NAS
                    os.makedirs(CACHE_DIR, exist_ok=True)
                    with open(os.path.join(CACHE_DIR, t["id"] + ".lrc"), "w", encoding="utf-8") as fh:
                        fh.write(text)
            self.send_json({"ok": True, "backup": backed}); return
        if path == "/api/tags/save":
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            t = by_id.get(b.get("id") or "")
            if not t: self.send_json({"error": "无"}, 404); return
            title = (b.get("title") or "").strip()
            artist = (b.get("artist") or "").strip()
            album = (b.get("album") or "").strip()
            if not title or not artist:
                self.send_json({"error": "歌名/歌手不能为空"}, 400); return
            ext = os.path.splitext(t["rel"])[1].lower()
            path_f = self.track_file(t)
            updates = {"TITLE": title, "ARTIST": artist, "ALBUM": album}
            wrote = False; backed = None; err = ""
            with lock:
                # 备份原文件标签区信息（旧标签 JSON），大文件不整份复制
                os.makedirs(os.path.join(BACKUP_DIR, "tags"), exist_ok=True)
                log_f = os.path.join(BACKUP_DIR, "tags",
                    f"{int(time.time())}-{t['id']}.json")
                with open(log_f, "w", encoding="utf-8") as f:
                    json.dump({"rel": t["rel"],
                               "old": read_tags(path_f, ext) if path_f else {},
                               "new": updates, "ts": int(time.time())}, f, ensure_ascii=False)
                backed = log_f
                if path_f:
                    try:
                        wrote = write_tags(path_f, ext, updates)
                    except Exception as e:
                        err = str(e)[:160]
                data.setdefault("overrides", {})[t["id"]] = {
                    "title": title, "artist": artist, "album": album}
                save_json(DATA_F, data)
                if path_f and os.path.exists(path_f):
                    t["size"] = os.path.getsize(path_f); save_json(INDEX_F, index)
            self.send_json({"ok": True, "wroteFile": wrote, "backup": backed,
                            "error": err}); return
        if path in ("/api/admin/invite/revoke","/api/admin/user/admin","/api/admin/user/delete"):
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            with lock:
                if path.endswith("revoke"):
                    data["invites"]=[i for i in data["invites"] if i["code"]!=(b.get("code") or "")]
                else:
                    u=(b.get("user") or "").strip()
                    if u not in data["users"]:
                        self.send_json({"error":"无此用户"},404); return
                    admins=[x for x,r in data["users"].items() if r.get("admin")]
                    if path.endswith("/admin"):
                        if not b.get("on") and len(admins)<=1:
                            self.send_json({"error":"至少保留一个管理员"},400); return
                        data["users"][u]["admin"]=bool(b.get("on"))
                    else:
                        if u==name:
                            self.send_json({"error":"不能删除自己"},400); return
                        if data["users"][u].get("admin") and len(admins)<=1:
                            self.send_json({"error":"至少保留一个管理员"},400); return
                        del data["users"][u]
                        data["history"].pop(u,None); data["favorites"].pop(u,None)
                        data["lyricOffsets"].pop(u,None)
                        data.get("homeLayout",{}).pop(u,None)
                        data.get("appearance",{}).pop(u,None)
                        data["sessions"]={k:v for k,v in data["sessions"].items() if v.get("user")!=u}
                save_json(DATA_F,data)
            self.send_json({"ok":True}); return

        if path in ("/api/podcasts/subscribe","/api/podcasts/unsubscribe",
                    "/api/podcasts/progress","/api/podcasts/prefs",
                    "/api/books/progress","/api/books/prefs","/api/books/hidden"):
            if path == "/api/podcasts/subscribe":
                url = (b.get("url") or "").strip()
                try:
                    show, eps = fetch_podcast(url)
                except Exception as e:
                    self.send_json({"error": "订阅失败：" + str(e)[:200]}, 400); return
                with lock:
                    pu = pod_user(name)
                    if not any(x["url"] == url for x in pu["subs"]):
                        pu["subs"].append({**show, "added": int(time.time()),
                                           "latest": eps[0]["title"] if eps else ""})
                        save_json(DATA_F, data)
                self.send_json({"ok": True, "show": show, "count": len(eps)}); return
            with lock:
                if path == "/api/podcasts/unsubscribe":
                    pu = pod_user(name)
                    pu["subs"] = [x for x in pu["subs"] if x["id"] != b.get("id")]
                elif path == "/api/podcasts/progress":
                    pu = pod_user(name)
                    pu["progress"][str(b.get("epId"))[:40]] = {
                        "showId": b.get("showId"), "title": str(b.get("title") or "")[:200],
                        "showTitle": str(b.get("showTitle") or "")[:120],
                        "image": str(b.get("image") or "")[:500],
                        "audio": str(b.get("audio") or "")[:1000],
                        "pos": max(0, float(b.get("pos") or 0)),
                        "dur": max(0, float(b.get("dur") or 0)), "ts": int(time.time())}
                    if len(pu["progress"]) > 500:
                        for k in sorted(pu["progress"], key=lambda k: pu["progress"][k].get("ts",0))[:-500]:
                            pu["progress"].pop(k, None)
                elif path == "/api/podcasts/prefs":
                    pod_user(name)["prefs"] = {k: b.get(k) for k in
                        ("speed","sleep","silence","voice","autoNext","bookmarks","epOrder") if k in b}
                elif path == "/api/books/progress":
                    bu = book_user(name)
                    bu["progress"][str(b.get("bookId"))[:40]] = {
                        "chId": b.get("chId"), "chTitle": str(b.get("chTitle") or "")[:200],
                        "chIndex": int(b.get("chIndex") or 0),
                        "pos": max(0, float(b.get("pos") or 0)),
                        "dur": max(0, float(b.get("dur") or 0)), "ts": int(time.time())}
                elif path == "/api/books/prefs":
                    book_user(name)["prefs"] = {k: b.get(k) for k in
                        ("speed","sleep","autoNext","bookmarks") if k in b}
                elif path == "/api/books/hidden":
                    bu = book_user(name); bid = str(b.get("bookId") or "")
                    if b.get("hidden") and bid not in bu["hidden"]: bu["hidden"].append(bid)
                    if not b.get("hidden"): bu["hidden"] = [x for x in bu["hidden"] if x != bid]
                save_json(DATA_F, data)
            self.send_json({"ok": True}); return
        if path == "/api/appearance":
            mode = b.get("mode")
            if mode not in ("auto", "light", "dark"):
                self.send_json({"error": "bad mode"}, 400); return
            with lock:
                data.setdefault("appearance", {})[name] = mode
                save_json(DATA_F, data)
            self.send_json({"ok": True, "mode": mode}); return
        if path == "/api/home-layout":
            layout = clean_layout(b.get("layout"))
            with lock:
                data.setdefault("homeLayout", {})[name] = layout
                save_json(DATA_F, data)
            self.send_json({"ok": True, "layout": layout}); return
        if path in ("/api/sources/save", "/api/sources/delete",
                    "/api/sources/test", "/api/sources/scan"):
            if not self.is_admin(name):
                self.send_json({"error": "仅管理员能编辑播放源"}, 403); return
            if path == "/api/sources/scan":
                threading.Thread(target=scan, daemon=True).start()
                self.send_json({"ok": True}); return
            if path == "/api/sources/delete":
                sid = b.get("id") or ""
                with lock:
                    data["sources"] = [x for x in data.get("sources", []) if x["id"] != sid]
                    save_json(DATA_F, data)
                threading.Thread(target=scan, daemon=True).start()
                self.send_json({"ok": True}); return
            existing = next((x for x in data.get("sources", [])
                             if x["id"] == (b.get("id") or "")), None)
            try:
                src = validate_source(b, existing)
            except ValueError as e:
                self.send_json({"error": str(e)}, 400); return
            if path == "/api/sources/test":
                try:
                    msg = test_source(src)
                except Exception as e:
                    self.send_json({"error": "测试失败：" + str(e)[:200]}, 400); return
                self.send_json({"ok": True, "msg": msg}); return
            def src_key(x):
                return (x.get("type"), x.get("path") or x.get("url") or
                        ((x.get("host") or "") + "/" + (x.get("share") or "") + "/" + (x.get("subpath") or "")))
            if any(src_key(x) == src_key(src) and x["id"] != src["id"]
                   for x in data.get("sources", [])):
                self.send_json({"error": "这个文件夹已经添加过了，不要重复归类串库"}, 400); return
            with lock:
                lst = data.setdefault("sources", [])
                if existing:
                    lst[lst.index(existing)] = src
                else:
                    if len(lst) >= 12:
                        self.send_json({"error": "播放源最多 12 个"}, 400); return
                    lst.append(src)
                save_json(DATA_F, data)
            threading.Thread(target=scan, daemon=True).start()
            self.send_json({"ok": True, "source": source_public(src)}); return
        if path == "/api/admin/update/apply":
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            if not updater_mod:
                self.send_json({"error": "升级模块缺失"}, 500); return
            self.send_json(updater_mod.apply_async(BASE, DATA_F)); return
        if path == "/api/admin/rescan":
            if not data["users"].get(name, {}).get("admin"):
                self.send_json({"error": "仅管理员"}, 403); return
            threading.Thread(target=scan, daemon=True).start()
            self.send_json({"ok": True}); return
        self.send_json({"error": "404"}, 404)

def main():
    if not index["tracks"]:
        threading.Thread(target=scan, daemon=True).start()
    threading.Thread(target=lambda: scan_books(force=not book_cache["books"]), daemon=True).start()
    threading.Thread(target=pod_prefetch_loop, daemon=True).start()
    servers = []
    for bind in BINDS:
        bind = bind.strip()
        if not bind: continue
        try:
            s = ThreadingHTTPServer((bind, PORT), H)
            s.daemon_threads = True
            servers.append(s)
            print(f"listen {bind}:{PORT}", flush=True)
        except Exception as e:
            print(f"bind {bind} failed: {e}", flush=True)
    if not servers: sys.exit(1)
    for s in servers[1:]:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    servers[0].serve_forever()

if __name__ == "__main__":
    main()
