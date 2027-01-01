# 听听 TingTing — 自托管音乐播放器 / 播客 / 有声书

**听听**是一个自托管的音乐播放器 + 播客 + 有声书三合一网页应用：把 NAS、OpenWrt 路由器、树莓派或小主机里的本地曲库变成一个随开随听的 PWA，支持无损原文件直出、同步歌词、RSS 播客订阅和有声书断点续听。纯 Python 标准库、零第三方依赖，一个 `python3 server.py` 就能跑，不需要数据库、不需要构建前端。

> Self-hosted music / podcast / audiobook player for NAS, OpenWrt routers and Raspberry Pi. Pure Python standard library, zero dependencies, lossless direct streaming, synced lyrics, RSS podcasts, audiobook resume, installable PWA.

![听听](docs/social-preview.png)

## 截图

> 截图使用演示曲库（72 首虚构歌手/专辑、精致排版封面）与真实公开播客节目封面，界面与正式版一致。

| 桌面首页 | 桌面播放页（封面 + 歌词） |
|---|---|
| ![桌面首页](docs/screenshots/desktop-home.png) | ![桌面播放页](docs/screenshots/desktop-player.png) |

| 手机首页 | 手机播放页 | 手机歌词 |
|---|---|---|
| ![手机首页](docs/screenshots/mobile-home.png) | ![手机播放页](docs/screenshots/mobile-player.png) | ![手机歌词](docs/screenshots/mobile-lyrics.png) |

| 播客 | 播客发现 | 有声书书架 |
|---|---|---|
| ![播客](docs/screenshots/podcast.png) | ![播客发现](docs/screenshots/podcast-discover.png) | ![有声书](docs/screenshots/audiobook.png) |

| 管理后台 | 登录 |
|---|---|
| ![管理后台](docs/screenshots/admin.png) | ![登录](docs/screenshots/login.png) |

| 新手引导 |
|---|
| ![新手引导](docs/screenshots/onboarding.png) |

## 功能

### 🎵 音乐

- **无损直出**：扫描本地曲库，原文件 HTTP Range 直出（ALAC 见下转码缓存），FLAC / WAV / M4A / MP3 / AAC / OGG / OPUS 直接播；DSF / DFF / APE / WV 会被索引但浏览器无法播放（见下方限制）。
- **歌词**：同目录 `.lrc`、内嵌标签歌词、**内置在线歌词搜索**三级来源。v0.3.0 起内置网易云 / 酷狗 / QQ音乐 / LRCLIB 四个公开歌词源（无需登录、开箱可用，`lyrics_online.py`），编辑歌曲时可搜索候选、点选填入、保存替换同名 `.lrc`（原歌词自动备份）；没有 `.lrc` 时播放也会自动在线匹配并缓存。逐句高亮、平滑滚动，长前奏时倒数点+歌词缓升衔接第一句，支持逐首歌词偏移校正（±10 秒，按账号同步）。
- **封面与取色**：专辑目录封面图 / 内嵌封面，播放页背景与主色随封面取色；跟随系统深色 / 浅色模式。
- **首页与推荐**：今日推荐、我的收藏、最近播放、常听歌手/专辑、最近添加等模块，模块顺序与显隐可按账号自定义。
- **播放控制**：列表循环 / 随机 / 单曲循环、播放队列、收藏（按账号存服务端）、睡眠定时、搜索（歌名/歌手/专辑）、歌手/专辑/全部歌曲浏览与排序。
- **跨设备同步**：同一账号多设备登录，一台出声、其他设备镜像显示并可遥控（暂停/切歌/进度）；播放记忆续播。
- **标签/歌词编辑**（管理员）：在线改歌名/歌手/专辑、内置多源搜索歌词候选并保存替换 `.lrc`，改前自动备份。

### 🎙 播客

- **RSS 订阅**：粘贴任意播客 RSS 链接订阅；内置 34 个热门中文播客（年度热门 / 喜剧 / 商业科技 / 文化生活）一键订阅，未订阅也可预览介绍与试听。单集落盘缓存（过期先秒开、后台刷新）+ gzip 拉取 + 后台低速预取热门与已订阅，重启不冷、点开秒开。
- **进度同步**：每集播放进度按账号存服务端，手机听一半、电脑接着听；首页汇总订阅的最新单集与继续收听。
- **长听控制**：倍速 0.8–3×、快退 15 秒 / 快进 30 秒、睡眠定时（含「本集结束」）、书签、单集简介、正序/倒序、单集搜索。

### 📚 有声书

- **书架**：一个子文件夹一本书，自动识别章节顺序与封面；继续收听卡片显示听到第几讲。
- **断点续听**：章节 + 秒级进度按账号同步，倍速、睡眠定时（含「本讲结束」）、书签、章节列表定位到正在听的那一讲。
- **归类**：播放源可按「歌曲 / 有声书 / 混合（按子文件夹）」归类，NAS 上的听书文件夹也能进书架。

### 🗄 播放源（多来源曲库）

除本地音乐目录外，管理员可在「播放源编辑」里添加局域网内的额外来源，合并成一个曲库：

- **SMB 共享**（内置纯 Python SMB2 客户端，无需系统挂载）
- **WebDAV**、**HTTP 目录**（自动解析目录列表）
- **本地 / NAS 挂载路径**（受 `LOCAL_ROOTS` 白名单限制）

每个来源可单独启用/停用、测试连接、保存并扫描；来源掉线时保留旧索引不清空。地址有 SSRF 防护：只允许局域网 / Tailscale 网段。

### 👤 账号与后台

- 首次访问创建管理员，之后**邀请码注册**（可设有效期与可用次数）；收藏、进度、偏好、首页布局全部按账号存服务端，多设备同步。
- **管理后台** `/admin`：曲库统计与重扫、邀请码生成/吊销、用户管理（设管理员/删除）、播放源与归类总览。
- 密码 PBKDF2 哈希存储；登录状态保存在设备上。

### 📱 三端与 PWA

- 手机竖屏、横屏、桌面三套布局同一套代码；桌面端侧边栏 + 底部播放条 + 左封面右歌词，键盘快捷键齐全（空格、←/→、N/P、S、M、F、Q、L、`/` 搜索等，按当前资料库自动切换语义）。
- 可**添加到主屏幕**当 PWA 用（manifest + Service Worker），锁屏媒体控制（MediaSession）同步标题/封面/进度。
- 无构建步骤：前端就是 `index.html` + `alt.js` / `alt.css`，改完刷新即可。

## 部署

需要 **Python 3.8+**，无其他依赖。适合 NAS、OpenWrt 路由器、树莓派、软路由、小主机、VPS。

### 方式一：直接 Python（最简单）

```bash
git clone https://github.com/nid12345/tingting.git
cd tingting
# 把音乐放进 ./music（歌手/专辑/歌曲 结构），有声书放进 ./books（一本书一个子文件夹）
python3 server.py
```

打开 `http://<设备IP>:28884`，按首次使用流程走：

1. **创建管理员**：首次访问设置管理员用户名和密码。
2. **新手引导**：自动进入六步引导——欢迎 → 添加音乐资源（本地目录 / SMB / WebDAV / HTTP，可测试连接、保存并扫描）→ 有声书目录 → 订阅播客（热门一键订阅或自定义 RSS）→ 生成邀请码邀请家人 → 完成。每步都可跳过，之后点右上角账号 →「新手引导」可重开。
3. **开始听**：曲库为空时首页也有「添加音乐资源」入口；家人用邀请码注册后，收藏、进度、偏好各自独立、多设备同步。

后台常驻可用 `nohup python3 server.py &`，或用下面的 systemd / Docker。

### 方式二：Docker

```bash
git clone https://github.com/nid12345/tingting.git
cd tingting
# 按需修改 docker-compose.yml 里的音乐/有声书路径
docker compose up -d
```

默认把 `./music`、`./books` 只读挂载进容器，运行数据（账号/收藏/进度）存在 `./data` 卷里，端口 `28884`。

### 方式三：systemd

仓库带了 `tingting.service` 示例，改好 `WorkingDirectory`、音乐/有声书路径与运行用户后：

```bash
sudo cp tingting.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tingting
```

### OpenWrt 路由器提示

- 把整个目录拷到路由器外置硬盘（如 `/mnt/sda2/tingting`），`python3 server.py` 即可；内存占用很低，243MB 内存的路由器实测可跑。
- 用环境变量把 `MUSIC_DIR` / `BOOKS_DIR` 指向硬盘上的音乐/有声书目录，`DATA_DIR` 指向可写目录。
- 建议只绑局域网/Tailscale 地址（见 `BINDS`），不要把端口映射到公网。

## 目录结构

音乐按「歌手 → 专辑 → 歌曲」组织，封面与歌词放同目录：

```
music/
  歌手名/
    专辑名/
      01 歌名.flac
      01 歌名.lrc      # 可选，同名歌词（LRC 格式）
      cover.jpg        # 可选，专辑封面（也可用内嵌封面）
books/
  书名/
    001 第一章.mp3     # 章节按文件名排序，建议带序号
    002 第二章.mp3
    cover.jpg          # 可选，书封面
```

支持的音频扩展名：`.flac .m4a .mp3 .wav .aac .ogg .opus` 可直接播放；`.dsf .dff .ape .wv` 会被索引但浏览器无法播放。

## 配置（环境变量）

| 变量 | 默认 | 说明 |
|---|---|---|
| `MUSIC_DIR` | `./music` | 音乐目录 |
| `BOOKS_DIR` | `./books` | 有声书目录 |
| `PORT` | `28884` | 监听端口 |
| `BINDS` | `0.0.0.0` | 监听地址，多个用逗号分隔，如 `192.168.1.10,100.x.x.x` 只绑局域网/Tailscale |
| `DATA_DIR` | 程序目录 | 运行数据（`data.json`、索引、缓存）存放目录 |
| `LOCAL_ROOTS` | `MUSIC_DIR,BOOKS_DIR,/mnt,/data` | 管理后台添加「本地路径」播放源时允许的根目录，逗号分隔 |
| `FFMPEG` | （自动找 PATH） | 可选转码器路径；有它才启用 ALAC→FLAC 转码缓存，没有则优雅降级（见已知限制） |
| `TRANSCODE_DIR` | `./transcode-cache` | ALAC 转码 FLAC 缓存目录 |
| `TRANSCODE_MAX_MB` | `20480` | 转码缓存上限 MB，超限删最旧 |
| `LYRICS_ONLINE` | `1` | 内置在线歌词搜索（网易云/酷狗/QQ/LRCLIB）开关，设 `0` 关闭 |
| `LYRICSD` | （空） | 可选的外部歌词服务地址（如 `http://127.0.0.1:28883`），配置后与内置源结果合并；不配置也不影响内置搜索 |

示例：

```bash
MUSIC_DIR=/data/music BOOKS_DIR=/data/books PORT=8080 BINDS=192.168.1.10 python3 server.py
```

## 数据与备份

运行后会在 `DATA_DIR` 生成：

- `data.json` — 账号、邀请码、收藏、播放进度、播客订阅、播放源配置
- `index.json` — 曲库索引（可删，重启自动重扫）
- `*-cache.json`、`lyrics-cache/`、`covers-cache/`、`backups/` — 缓存与标签编辑备份

**`data.json` 含密码哈希、有效会话与播放源密码（明文），务必私密备份、切勿提交到 Git**（`.gitignore` 已默认排除）。备份时拷走 `data.json` 即可迁移账号与进度。

## 安全与 HTTPS 建议

- 本服务只有 **HTTP**，没有内置 HTTPS。推荐只在**局域网或 Tailscale 等 VPN** 内使用——流量在 VPN 隧道里已加密，浏览器地址栏显示「不安全」只是因为没有证书。
- 要公网访问，请套一层带 HTTPS 的反向代理（Caddy / Nginx / Cloudflare Tunnel 等），并保留登录与邀请码，不要把 `28884` 端口直接裸奔到公网。
- 播放源（SMB / WebDAV / HTTP）的密码以明文存在 `data.json` 里，这是为在路由器等低配设备上零依赖运行做的取舍；请保护好该文件与运行设备，播放源账号建议用只读权限。
- 播放源地址有 SSRF 防护：只允许局域网 / Tailscale 网段，拒绝公网、本机与云元数据地址；本地路径受 `LOCAL_ROOTS` 限制。
- 账号密码以 PBKDF2 哈希存储；注册需邀请码；管理员接口有权限校验。

## 已知限制

- **ALAC** 编码的 `.m4a` 只有 Safari / iOS 能解码。v0.2.3 起：不支持的浏览器（如 Chrome）播放时自动走 **FLAC 无损转码缓存**（落盘、支持拖进度、转码中页面有提示），Safari 仍直出原文件。转码需要服务端有 `ffmpeg`（`FFMPEG` 环境变量或 PATH）；没有转码器时优雅降级——只播已有缓存（可自己批量预转到 `TRANSCODE_DIR`，文件名 `<曲目id>.flac`），未缓存的 ALAC 在 Chrome 里会提示未就绪。转码低优先级（nice+单并发+负载高暂停），后台还会低速预转全部 ALAC。
- DSF / DFF / APE / WV 浏览器无法播放，会被索引但标记不可播。
- 内置歌词源走各平台网页端公开接口（非官方开放 API），个别源可能被平台限流或调整而暂时失效；四源并行、单源失败自动跳过，也可再配外部歌词服务（`LYRICSD`）合并结果。歌词版权归原权利方，仅供个人曲库匹配使用。
- 内置热门播客为公开 RSS 源；个别源站可能限流或下线，可改用自定义 RSS。

## 技术说明

- 后端：`server.py`（Python 标准库 `http.server` 多线程）+ `lyrics_online.py`（内置歌词源）+ `smb2.py`（纯标准库 SMB 客户端）。
- 前端：`index.html`（音乐）+ `alt.js` / `alt.css`（播客/有声书），无框架、无构建。
- 跨设备同步走 SSE；曲库扫描、封面/歌词缓存均落盘，低配设备友好。

## License

MIT，见 `LICENSE`。

## 一键升级

管理员后台「版本升级」可检查 GitHub 最新 Release 并一键升级：自动备份当前程序与 `data.json` 副本、校验升级包、只替换程序文件（不覆盖 `data.json` / `config.json` / 曲库）、重启服务，失败自动回滚。本地路径等配置可写在程序目录 `config.json`（`music_dir` / `books_dir` / `port` / `binds` / `data_dir`），升级不会覆盖。Docker 部署建议用 `docker compose pull` 更新镜像，一键升级在容器内替换文件重启容器后会还原。
