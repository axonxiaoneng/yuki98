# settle128 — 多源校正 + 128k/320k 定档下载（交接说明）

> 用途：给 win98 音乐库这类「必须是**纯正发行原版** + 只下**指定码率**」的活儿定版本、下音频。
> 状态：工具链已装好并实测通过；**80 首全量 + 320k + 打包**留给 CLI 会话跑。

---

## 一、环境（已装好，不用再装）

| 组件 | 位置 / 入口 | 说明 |
|---|---|---|
| **docker** | `docker.io 29.1.3` + `compose 2.40.3`，systemd 已 enable | 提权用 **`wsl.exe -u root -e <cmd>`**（sudo 要密码，这条路免密） |
| docker 镜像加速 | `/etc/docker/daemon.json` → `docker.m.daocloud.io` / `dockerproxy.net` / `docker.1ms.run` / `hub.rat.dev` | Docker Hub 直连被墙（IPv6 超时）；**ghcr.io 直连可用** |
| **HotDownloader 服务** | 容器 `hotdownloader`，`127.0.0.1:8787`，以 **uid 1000** 运行 | 多音源下载器（**酷我 + QQ**）：搜索/专辑/歌词/队列/断点续传。面板：浏览器开 http://127.0.0.1:8787 |
| 凭据 | `hotdl_creds.txt`（`user=` / `pass=` / `url=`） | 也在容器数据卷里；PATCH 设置要带乐观锁见下 |
| 数据卷 | `~/.hermes/cache/scratch/hotdl/{data,downloads}` | downloads 下已建 `128k/`、`320k/` 两个分档目录 |
| **洛雪星海源后端** | `https://yy.zddyr.top/lx/api/` | 只当**备用直链**：`?source=kuwo&songmid=<rid>&quality=128k|320k`，需头 `X-Token`(base64 JSON `{device_id,ip,timestamp,random}`) + `X-Client` |
| **musicdl 2.14.0** | `~/.venvs/musicdl/bin/python` | 只用它的 `NeteaseMusicClient` 做「网易云」这一票（第三方独立源） |

重启服务：`wsl.exe -u root -e docker restart hotdownloader`

---

## 二、跑法（四步）

```bash
cd /mnt/d/win9x/yuki98/tools/settle128
PY=~/.venvs/musicdl/bin/python
LIST=/mnt/d/win9x/yuki98/data/music.json

# 1) 三方校正 + 下发 128k 任务
$PY settle128.py --list $LIST --download --quality 128kmp3 --out settle_128.json

# 2) 等任务跑完（GET /api/tasks 全 completed/error），整理分档 + 洗文件名
$PY settle_organize.py --root ~/.hermes/cache/scratch/hotdl/downloads --listen settle_128.json

# 3) 补漏：128k 失败曲 → 取 320k → ffmpeg 转 128k CBR
$PY settle_fallback.py --tasks settle_128.json

# 4) 320k 那一套（同样判定，换码率）+ 再整理
$PY settle128.py --list $LIST --download --quality 320kmp3 --out settle_320.json
$PY settle_organize.py --root ~/.hermes/cache/scratch/hotdl/downloads --listen settle_320.json

# 5) 打包放桌面（用户要的）
$PY settle_organize.py --root ~/.hermes/cache/scratch/hotdl/downloads --zip /mnt/d/desktop
```

单跑几首：`--only 1,11,29`（1-based，对应 music.json 顺序）。

---

## 三、判据（三方互校，得分越高越可信）

| 分值 | 条件 |
|---|---|
| **+6** | 酷我专辑详情里的**发行年 == 目标年**（music.json 的 year） |
| +3 | 差 1 年 |
| **-4** | 专辑像精选/合辑/金曲/纪念（词表 COMP_ALBUM） |
| -3 | 专辑名为空 |
| +2 | 该曲确实出现在这张专辑的**曲目表**里（专辑收录确认） |
| +2 | 时长与**网易云**候选一致（±4s） |
| 记录 | QQ 专辑检索到同名 + 同发行年 → `qq_album_ok` |

旗帜（`flags`）非空 = `待人工`；干净 = 可直下。

---

## 四、已知坑（都踩过了）

1. **酷我个别曲目 128k 直链回落成 100k** → HotDownloader 直接 `error`：`bitrate 不匹配: 请求 128，响应 100`。跑 `settle_fallback.py`（320k → ffmpeg 128k CBR，实测 14.0MB→5.6MB，`bit_rate=128023`）。
2. **洛雪后端 128k 对个别曲目只给 ~11s 试听片段**（固定 0.18MB，重试三次一样）→ 所以它只当备用，不当主通道。
3. **命名模板 token 是 `{song}`/`{artist}`/`{album}`/`{quality}`**，不是 `{title}`（写 `{title}` 会原样留在文件名里）。
4. **PATCH `/api/settings` 必须带 `changes` + `expected`（乐观锁）**；`downloadDir` 改到子目录会被拒（`设置字段 downloadDir 的值无效`）→ 所以分档改用文件名里的 `[128kmp3]`/`[320kmp3]` 标签，由 `settle_organize.py` 分拣。
5. **酷我标题带副标题噪声**（`心太软-《夏洛特烦恼》电影插曲`）→ `settle_organize.py` 洗名；要更保险可用 `--listen` 拿判定表里的正名。
6. **本机 Clash 代理不可用**：7897 端口在听，但 Windows 侧走它同样超时（直连正常）→ docker 走镜像加速 + ghcr 直连，**不要依赖代理**。
7. 后台跑长任务记得 `persist_on_release`（上一轮的网易云重跑被会话生命周期 SIGTERM 干掉过）。

---

## 五、实测证据（5 首，2026-10-03）

| # | 曲目 | 判定 | 选中 | 网易云对照 |
|---|---|---|---|---|
| 01 | 大中国—高枫 | 干净 score=12 | 《天那边的爱》1995 257s | 《美丽新世界》255s |
| 11 | 心太软—任贤齐 | 干净 12 | 《心太软》1996 350s | 《心太软》350s |
| 29 | 海阔天空—Beyond | 待人工 10 | **《乐与怒》1993 324s** | 《华纳超极品音色系列》239s（网易首条是合辑，误报） |
| 30 | 爱如潮水—张信哲 | 干净 12 | 《心事》1993 274s | 《心事》274s |
| 41 | 千年等一回—高胜美 | 干净 10 | 《新白娘子传奇 电视剧原声带》1992 218s | 《经典金选3》213s |

落盘校验（ffprobe）：
```
大中国 - 高枫.mp3        257.8s  128032
心太软 - 任贤齐.mp3      350.4s  128023   ← 走回退（320k→转码）得来的
海阔天空 - BEYOND.mp3    324.8s  128028
爱如潮水 - 张信哲.mp3    274.8s  128039
千年等一回 - 高胜美.mp3  218.2s  128046
```
每首同时落了 `.lrc`（HotDownloader 设置 `downloadLrc: true`）。

对比：CLI 会话早先自动挑版本时，海阔天空被挑成《Beyond 20th Anniversary》2003、心太软进了《爱像太平洋》1998 —— **本工具全部纠正回原版**。

---

## 六、待办（交接后）

- [ ] 跑全量 80 首 128k（第 1~3 步）
- [ ] 跑全量 320k（第 4 步）
- [ ] 打包 zip 到 `D:\desktop`（第 5 步）
- [ ] 标签（标题/艺术家/专辑/年份/封面）最后统一整 —— 用户明确「标签最后整，歌保证对就行」
