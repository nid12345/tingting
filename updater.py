#!/usr/bin/env python3
# 听听一键升级：只认 GitHub 官方仓库 nid12345/tingting 的 Release。
# 下载校验(大小/SHA256/包内白名单/路径穿越/新代码 import 自检)→
# 备份当前程序+data.json 副本→只替换程序文件(永不覆盖 data.json/
# config.json/index.json/曲库)→exec 重启自身。任一步失败自动回滚。
import os, sys, json, time, hashlib, shutil, tarfile, threading
import urllib.request, urllib.parse, subprocess

CURRENT = "0.3.1"
REPO = "nid12345/tingting"
API = "https://api.github.com/repos/%s/releases/latest" % REPO
ALLOWED_HOSTS = {"github.com", "api.github.com",
                 "objects.githubusercontent.com",
                 "release-assets.githubusercontent.com"}
PROGRAM_FILES = ["server.py", "updater.py", "lyrics_online.py", "smb2.py",
                 "index.html", "admin.html", "alt.js", "alt.css", "sw.js",
                 "manifest.webmanifest", "favicon.png", "tingting-192.png",
                 "tingting-512.png", "tingting-maskable-512.png",
                 "tingting-touch-180.png", "README.md", "LICENSE",
                 "Dockerfile", "docker-compose.yml", "tingting.service"]
MAX_PKG = 40 * 1024 * 1024
_state = {"phase": "idle", "msg": "", "pct": 0, "latest": None, "error": None}
_lock = threading.Lock()

def _ver(s):
    out = []
    for p in str(s).lstrip("v").split("."):
        n = "".join(c for c in p if c.isdigit())
        out.append(int(n) if n else 0)
    return tuple(out)

def _open(url, timeout=20):
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in ALLOWED_HOSTS:
        raise ValueError("不允许的下载来源: " + host)
    req = urllib.request.Request(url, headers={
        "User-Agent": "TingTing-Updater/" + CURRENT,
        "Accept": "application/vnd.github+json"})
    resp = urllib.request.urlopen(req, timeout=timeout)
    final = urllib.parse.urlparse(resp.geturl()).hostname or ""
    if final not in ALLOWED_HOSTS:
        resp.close(); raise ValueError("重定向到不允许的来源: " + final)
    return resp

def check():
    with _open(API) as r:
        rel = json.loads(r.read(2 * 1024 * 1024).decode("utf-8"))
    tag = rel.get("tag_name") or ""
    asset = None
    for a in rel.get("assets") or []:
        if a.get("name", "").endswith(".tar.gz"):
            asset = a; break
    info = {"current": CURRENT, "latest": tag.lstrip("v"),
            "hasUpdate": _ver(tag) > _ver(CURRENT),
            "notes": (rel.get("body") or "")[:4000],
            "url": rel.get("html_url") or "",
            "asset": (asset or {}).get("name"),
            "size": (asset or {}).get("size"),
            "digest": (asset or {}).get("digest")}
    with _lock:
        _state["latest"] = info
    return info

def status():
    with _lock:
        return dict(_state)

def _set(phase, msg, pct):
    with _lock:
        _state.update(phase=phase, msg=msg, pct=pct)

def _download(url, dst):
    with _open(url, timeout=60) as r, open(dst, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        if total > MAX_PKG: raise ValueError("升级包过大")
        got = 0
        while True:
            chunk = r.read(65536)
            if not chunk: break
            got += len(chunk)
            if got > MAX_PKG: raise ValueError("升级包过大")
            f.write(chunk)
            if total: _set("download", "下载升级包…", 5 + int(35 * got / total))
    return got

def _extract(pkg, stage):
    os.makedirs(stage, exist_ok=True)
    found = {}
    with tarfile.open(pkg, "r:gz") as tf:
        for m in tf.getmembers():
            name = m.name.replace("\\", "/").lstrip("./")
            parts = [p for p in name.split("/") if p not in ("", ".")]
            if ".." in parts or not m.isfile(): continue
            base = parts[-1]
            if base not in PROGRAM_FILES: continue
            # 只接受根目录或 tingting/ 一层,防深层伪造
            if len(parts) > 2: continue
            src = tf.extractfile(m)
            if src is None: continue
            data = src.read()
            if len(data) > 8 * 1024 * 1024: raise ValueError(base + " 过大")
            with open(os.path.join(stage, base), "wb") as f: f.write(data)
            found[base] = len(data)
    for need in ("server.py", "index.html"):
        if need not in found: raise ValueError("升级包缺少 " + need)
    return found

def _backup(base_dir, data_f):
    ts = time.strftime("%Y%m%d-%H%M%S")
    bdir = os.path.join(base_dir, "backups", "upgrade-" + ts)
    os.makedirs(bdir, exist_ok=True)
    saved = []
    for fn in PROGRAM_FILES:
        p = os.path.join(base_dir, fn)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(bdir, fn)); saved.append(fn)
    if data_f and os.path.isfile(data_f):
        shutil.copy2(data_f, os.path.join(bdir, "data.json.bak"))
    with open(os.path.join(bdir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"from": CURRENT, "ts": ts, "files": saved}, f)
    return bdir, saved

def _restore(base_dir, bdir, saved):
    for fn in saved:
        src = os.path.join(bdir, fn)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(base_dir, fn))

def apply(base_dir, data_f, restart=True, pkg_path=None, info=None):
    """同步执行升级(供线程调用)。pkg_path 仅本地模拟测试用。"""
    with _lock:
        if _state["phase"] not in ("idle", "done", "error"):
            return {"error": "升级进行中"}
        _state.update(phase="check", msg="检查最新版…", pct=2, error=None)
    bdir = saved = None
    try:
        info = info or check()
        if not pkg_path and not info.get("hasUpdate"):
            _set("done", "已是最新版 v" + CURRENT, 100)
            return {"ok": True, "msg": "已是最新版"}
        work = os.path.join(base_dir, ".upgrade-work")
        shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
        pkg = pkg_path or os.path.join(work, "pkg.tar.gz")
        if not pkg_path:
            asset_url = None
            with _open(API) as r:
                rel = json.loads(r.read(2 * 1024 * 1024).decode("utf-8"))
            for a in rel.get("assets") or []:
                if a.get("name", "").endswith(".tar.gz"):
                    asset_url = a.get("browser_download_url"); break
            if not asset_url: raise ValueError("最新 Release 没有升级包")
            _download(asset_url, pkg)
        _set("verify", "校验升级包…", 45)
        digest = (info or {}).get("digest") or ""
        if digest.startswith("sha256:"):
            h = hashlib.sha256()
            with open(pkg, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""): h.update(chunk)
            if h.hexdigest() != digest[7:]:
                raise ValueError("SHA256 校验不通过，已中止")
        stage = os.path.join(work, "stage")
        found = _extract(pkg, stage)
        _set("verify", "新代码自检…", 55)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "-c",
                            "import server, updater; print(updater.CURRENT)"],
                           cwd=stage, capture_output=True, timeout=60, env=env)
        if r.returncode != 0:
            raise ValueError("新版自检失败: " +
                             r.stderr.decode("utf-8", "ignore")[-300:])
        _set("backup", "备份当前版与数据…", 65)
        bdir, saved = _backup(base_dir, data_f)
        _set("install", "替换程序文件…", 80)
        for fn in found:
            tmp = os.path.join(base_dir, fn + ".new")
            shutil.copy2(os.path.join(stage, fn), tmp)
            os.replace(tmp, os.path.join(base_dir, fn))
        for stale in ("index.html.gz", "alt.js.gz", "alt.css.gz", "sw.js.gz"):
            try: os.remove(os.path.join(base_dir, stale))
            except OSError: pass
        shutil.rmtree(work, ignore_errors=True)
        _set("restart", "升级完成，重启服务…", 95)
        if restart:
            def _re():
                time.sleep(1.0)
                try: os.execv(sys.executable, [sys.executable] + sys.argv)
                except Exception: os._exit(0)  # procd/systemd/docker 会拉起
            threading.Thread(target=_re, daemon=True).start()
        _set("done", "已升级，服务重启中，稍后刷新", 100)
        return {"ok": True, "backup": bdir, "files": sorted(found)}
    except Exception as e:
        if bdir and saved:
            try: _restore(base_dir, bdir, saved)
            except Exception: pass
        with _lock:
            _state.update(phase="error", msg="升级失败已回滚: " + str(e),
                          pct=0, error=str(e))
        return {"error": str(e), "rolledBack": bool(bdir)}

def apply_async(base_dir, data_f):
    with _lock:
        if _state["phase"] not in ("idle", "done", "error"):
            return {"error": "升级进行中"}
    threading.Thread(target=lambda: apply(base_dir, data_f), daemon=True).start()
    return {"ok": True}
