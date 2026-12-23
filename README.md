# Yuki98

> 一台 86Box 里的 Windows 98，和一个属于 1999 年的互联网。

---

## 项目结构

**Yuki98** 是总项目名，包含两个分项目：

| 分项目 | 内容 | 产出 |
|---|---|---|
| **Yuki98 · 虚拟机** | 用 86Box 模拟一台 1999 年的 PC：硬件配置、原版 Win98 SE 简体中文安装、驱动与配套软件。主体是**还原那个年代的系统体验**，不产出代码。 | 一台真能用的 1999 年 PC |
| **Yuki98 · 门户** | 最初只是为了往虚拟机里传软件而提的方案，后来长成一套完整的复古中文个人门户站。它是总项目里**唯一从 0 开始做、真正意义上的开发项目**。 | 118 个页面 + 内容库 + 发布服务 |

> **约定：提到「Yuki98」默认指门户站。** 需要指虚拟机那部分时，明确写「Yuki98 虚拟机」或「Yuki98 VM」。
>
> 本 README 与 `docs/PROJECT.md` 未特别说明时，讲的都是门户站。

---

## 一、项目简介

**Yuki98 门户**（站点内自称「Yuki98 家园」）是一套完全离线运行的**复古中文个人门户站**，运行目标是 86Box 虚拟机中的 **Windows 98 Second Edition + Internet Explorer 5.0**。

它不是"模仿复古风格的现代网站"，而是**真正按 1999 年的技术条件编写**的站点：表格布局、`<font>` 控制样式、frame 分栏、`<marquee>` 滚动字幕、`<object>` 内嵌播放器，没有一行 JavaScript，没有任何 CSS3。

站点内容全部本地托管，通过一个轻量 HTTP 服务发布给虚拟机访问，构成一座可以自给自足的"1999 年小互联网"——有主页、有音乐厅、有影院、有软件下载站、有系统更新中心。

| 项目 | 说明 |
|---|---|
| 站点根目录 | `D:\win9x\yuki98\site\` |
| 项目根目录 | `D:\win9x\yuki98\`（1663 个文件 / 约 14 GB；git 跟踪 1041 个）|
| 页面总数 | 118 个 HTML，全部 GBK 编码 |
| 发布方式 | 本地 HTTP 服务，端口 `8000` |
| 目标浏览器 | IE 5.0（设计基准 640×480）|
| 页面宽度 | 620 px（适配 640×480 视口） |

![Yuki98 家园主页整页](docs/shots/01-home-full.png)

> 上图为 guest 内 IE 5.0 渲染的**主页整页真机截图**（原图 800×2255）。其余真机画面（桌面 / 点唱台 / 星空影院）见 `docs\PROJECT.md` 第五节「真机画面」。

---

## 二、快速开始

### 启动服务

```bat
D:\win9x\yuki98\tools\serve_portal.bat
```

服务监听宿主机回环地址 `127.0.0.1:8000`。只发布 `site/`、`music/`、`video/`、`downloads/` 及电台和歌单路由。保留媒体 Range 续传和 Winamp 的 GBK 歌单。

| 场景 | 地址 |
|---|---|
| 86Box 第一块 SLiRP 网卡中的 IE5 | `http://10.0.2.2:8000/site/` |
| Windows 宿主机 | `http://127.0.0.1:8000/site/` |

第一块 SLiRP 网卡通过 `10.0.2.2` 访问宿主机回环服务。该路径是客机主动连接宿主机，不需要配置宿主机到客机的端口转发。门户不会绑定 Windows 的局域网网卡。修改站点文件后刷新即可，修改 Python 服务后需重启。[86Box 网络文档](https://86box.readthedocs.io/en/stable/hardware/network.html)

在仓库根目录用 Windows PowerShell 5.1 管理服务：

```powershell
.\tools\portal_ctl.ps1 start
.\tools\portal_ctl.ps1 status
.\tools\portal_ctl.ps1 restart
.\tools\portal_ctl.ps1 stop
```

双击 `tools\serve_portal.bat` 仍可启动后台服务，`tools\restart_portal.ps1` 仍可重启。控制器核对 PID、启动时间和完整服务命令行。旧版脚本或直接执行 Python 所启动的实例归原启动方式管理。若旧实例占用 8000，先从原启动窗口结束它。默认使用 `E:\python\python.exe`，也可配置 `YUKI98_PYTHON`。

`tools\win\setup_autostart.ps1 -WhatIf` 可预览注册操作。正式运行脚本会注册或更新当前 Windows 用户的 `Yuki98PortalServer`，该任务在交互登录 20 秒后启动门户。注册后可用控制器立即启动服务。登录后用 `status` 和 `logs\portal.log` 核对状态。

### 可选 Agent 邮箱

1. 在宿主机设置 `YUKI98_AGENT_TOKEN`，或将新生成的 32–128 位 URL 安全 ASCII 随机令牌写入私有 `agent\agent_token.txt`。在 Win98 中将同一个令牌保存为 `C:\AGENT\agent_token.txt`（ANSI 文本、单行、无 BOM），并用 `tools\agent\YUKI2.VBS` 更新客机脚本。客机仍使用原有的 XMLHTTP 和 WSH。
2. 用 `.\tools\portal_ctl.ps1 start -EnableAgent` 启动。已有后台实例时用 `restart -EnableAgent`。需要随登录启用时，注册任务时加 `-EnableAgent`，并确保任务用户能读取宿主机私有令牌文件。直接调试可用 `python tools/serve_portal.py --enable-agent`。环境开关 `YUKI98_ENABLE_AGENT=1` 对两种入口均生效。
3. 轮询和上传都使用 `Authorization: Bearer`。邮箱依赖回环与 SLiRP 隔离，HTTP 不加密。宿主机通过 `tools/vnc/send_cmd.py` 提交命令，一次提交一条并等回执。结果留在被忽略的 `agent/out.txt`，心跳不会覆盖它。旧 `trace.log` 仅供历史排查。
4. 服务日志位于 `logs/`。门户、Agent、VNC 和下载分别使用 `portal.log`、`agent.log`、`vnc.log`、`download.log`，每份 1 MiB、3 份轮转备份。管理入口的失败诊断写入 `portal-control.log`（1 MiB、1 份备份）。日志只记录状态、计数和错误类型。

### VNC 和 HotDownloader

- VNC 使用 `VNC_PASSWORD`（也接受原来的 `GUEST_VNC_PASS`）或私有 `tools/vnc/vnc_pass.txt`。可用 `VNC_PASS_FILE` 指向其他私有文件。默认反向监听 `127.0.0.1:5500`，等待 45 秒；可通过 `VNC_LISTEN_HOST` 指定单个地址，通过 `VNC_LISTEN_TIMEOUT` 设置秒数。客机 TightVNC 的反向连接目标仍是 `10.0.2.2:5500`，宿主机主动连接客机 VNC 时仍使用原有的 SLiRP 5900 转发。
- HotDownloader 使用 `HOTDL_URL`、`HOTDL_USER`、`HOTDL_PASSWORD`，或按 `tools/settle128/hotdl_creds.example.txt` 的格式自建私有 `hotdl_creds.txt`。保留 `--cred` 指定其他私有文件的方式。

---

## 三、目录结构

```
D:\win9x\yuki98\
├── site\          门户站点（314 个文件 / 118 个页面，6.1 MB）★ 核心
├── music\         音乐库（80 首 MP3 + 80 个同名 LRC 歌词，328 MB）
├── video\         影视库（32 个 MPG，按 movies / tv / cartoon 分类，4.3 GB）
├── downloads\     复古下载站内容（10 个分类，73 个文件，7.4 GB）
├── tools\         服务与工具脚本（227 个文件，12 MB）
├── data\          站点数据（music.json / lyrics.json 等）
├── docs\          项目文档、参考截图、真机截图（docs\shots\）、样张
└── agent\         虚拟机端脚本
```

**`site\` 内部结构**

```
site\
├── index.html              主页（三栏：左 170 / 中 200 / 右 250）
├── music98.html            星河音乐厅（80 曲歌单 + 本周热播榜 Top 10）
├── movie98.html            星空影院（frameset 352 + 268）
├── update98.html           系统更新中心（Win98 离线补丁集）
├── cinema\                 影院子页
│   ├── screen.html           左栏：银幕（待机 / 播放）
│   ├── list.html             右栏：片库（32 部）
│   └── wmp_*.html            32 个单集播放页（Windows Media Player 6.4）
├── jukebox\                80 个单曲试听页（封面 + 完整歌词）
└── assets\                 站点素材
    ├── bg_livingroom.jpg     主页 / 音乐厅背景（1920×1079）
    ├── bg_bokeh_640.gif      试听页背景（光斑动图）
    ├── bg_starfield_*.gif    影院背景（星空动图，按分栏预裁）
    ├── covers\               80 张专辑封面（140×140 显示）
    └── period\               年代素材 56 项（横幅、徽章、计数器、小图标…）
```

---

## 四、站点地图

| 页面 | 内容 | 关键技术点 |
|---|---|---|
| **主页** `index.html` | 站标区、导航条、公告板、近期上线、音乐盒、分类目录、功能入口、友情链接、访问统计、页脚 | 三栏布局、10 个页内锚点、滚动公告 `<marquee>`、GIF 计数器 |
| **星河音乐厅** `music98.html` | 80 首金曲歌单（华语 57 + 欧美 23）、按年代分组、本周热播榜 Top 10、点歌机控制台 | 左栏歌单 + 右栏榜单、`Winamp` / `realplayer` 关联播放、`.m3u` 播放列表 |
| **单曲试听** `jukebox\song01-80.html` | 每首一曲：140×140 封面、曲目信息、完整歌词（可滚动）、WMP 内嵌播放器 | `<object>` 内嵌 WMP 6.4、歌词区独立滚动 |
| **星空影院** `movie98.html` | frameset 分栏：左银幕、右片库（电影 2 + 电视剧 20 集 + 动画 10 段）| `<frameset cols="352,268">`、片名点击即换片 |
| **系统更新中心** `update98.html` | Win98 SE 离线补丁集（服务包 3.0 / DirectX 9.0c / WMP 9）| 下载链接、安装顺序说明 |

**导航关系**

```
        index.html ──────┬──> music98.html ──> jukebox/song01-80.html
                         ├──> movie98.html ──> cinema/{screen,list} ──> cinema/wmp_*.html
                         └──> update98.html
```

---

## 五、内容库

| 分类 | 数量 | 说明 |
|---|---|---|
| 音乐 | 80 首 | 华语金曲 57 + 欧美金曲 23，均为 MP3（内嵌专辑封面）+ 同名 LRC 歌词 |
| 影视 | 32 部 | 电影 2、电视剧 20 集、经典动画短片 10 段，统一 MPG 格式（WMP 6.4 可直接播放）|
| 下载站 | 10 类 | 游戏光盘镜像、杀毒、浏览器、媒体工具、网络工具、软件包、补丁、浪漫工具、更新包 |

所有媒体文件均可在 IE 5.0 中直接在线播放或下载，不依赖任何现代浏览器特性。

Git 仓库保存页面和工具。恢复完整门户时，从个人素材备份还原 `music/`、`video/` 和 `downloads/`，并保留 `music/p/` 的数字别名与 `music/n/` 的中文别名。

---

## 六、技术约定（修改站点前必读）

1. **只用 IE 5.0 能渲染的旧式 HTML**
   允许：`<table>` `<font>` `<center>` `<marquee>` `<frameset>` `<object>` `bgcolor` `background`
   **禁止**：JavaScript、CSS3、外部 CSS 文件、`background-size`、flex / grid / 渐变 / 圆角 / 媒体查询。

2. **编码统一 GBK**。新增或修改页面后务必转回 GBK，否则在 IE 5.0 中会显示乱码。

3. **页面总宽 620 px**（适配 640×480 视口）。每个 `<img>` 必须写真实的 `width` / `height`。

4. **背景规则**：单张图铺满、`background-attachment: fixed`、不平铺。影院分栏背景按栏宽预裁，两帧图案左右相接。

5. **动图（GIF）**：帧数 ≤ 16、帧延迟 ≥ 100 ms、单张体积尽量 ≤ 20 KB —— 保证 IE 5.0 时代的机器也能流畅播放。

6. **称呼与用语**：站点文案对访客使用「哥哥」称呼。

7. **〔2026-10-06 修复〕背景图禁止「绝对定位 + 宽高 100% 的动图」**。IE 5.0 会**逐帧缩放整屏动图**，渲染极慢、**整页卡在半截**（影院左右两帧、80 个点唱机页全栽在这上面）。背景一律用 `<body background="...">` 平铺，并**预缩放成静态 JPG**（`assets\bg_bokeh_800.jpg`、`bg_starfield_352x480.jpg`、`bg_starfield_268x480.jpg`）。

8. **〔2026-10-06 修复〕`<param name="FileName">` 里禁止出现百分号编码**（`%E5%85%89...`）。WMP 6.4 会永远卡在「正在打开...」，页面也永远加载不完。中文 / 带空格的曲目一律走 ASCII 硬链接别名：**页面用 `music\p\NN.mp3`**（`NN` = 点唱机页序号）。

---

## 七、素材来源

| 素材 | 来源 |
|---|---|
| 主页 / 音乐厅背景 | 游戏《妹居物语》资源解包（`app.asar` → `assets/backgrounds/livingroom-test1.png`）|
| 年代素材（横幅 / 徽章 / 计数器 / 小图标）| 1999 年中文门户（搜狐等）原始 GIF 素材库 |
| 专辑封面 | 从 MP3 内嵌 APIC 导出 |
| 影视内容 | 字幕组 / 公有领域老片 |
| 复古软件 | 存档站与原始发行包 |

> **找背景图时优先从游戏本体解包**，不要手工拼图或使用来源不明的网络图片。

---

## 八、维护指南

| 任务 | 入口 |
|---|---|
| **项目全史 / 工程手段 / 踩坑 / 维护手册** | `docs\PROJECT.md` —— 完整工程档案（2026-10-03 定稿）|
| 加歌（含封面 / 歌词 / 试听页）| `tools\settle128\README.md` —— 多源校正 + 下载 + 生成流水线 |
| 门户页面结构约定 | `docs\BRIEF_for_claude.md` |
| 服务脚本 | `tools\serve_portal.py` |
| 站点数据 | `data\music.json`、`data\lyrics.json` |
| **网页里放不出 / 整页卡半截** | `docs\PROJECT.md` **第十一节** —— 2026-10-06 播放故障修复记录（根因 / 修法 / 验证 / 回滚）|
| 页面内媒体路径 | 一律用 ASCII 别名 `music\p\NN.mp3`；**不要**改回中文或百分号编码 |
| Winamp 歌单（`/music.m3u`）| 走 `music\n\` 的中文别名 + **原始 GBK URL**；解码由服务端 `/mp3/` 路由负责 |

仅预览音乐目录时，用 `python tools/site/gen_music_page.py --output logs/music-preview.html`（先创建 `logs/`，输出须为新文件）。预览读取 `music/p/`、已发布的点唱页和 320k 专辑校正记录。预览里的绝对链接用于门户服务，正式发布页面以 `site/` 下的 GBK 文件为准。旧影院生成器 `tools/media/gen_cinema_page.py` 仍对应早期目录。
> **2026-10-06：播放故障由 DeepSeek · 大肥鱼 修复**（音乐控件卡「正在打开...」＋ 影院/点唱机整页卡半截）。四个根因、改动清单与验证证据见 `docs\PROJECT.md` 第十一节。`music\p\`（页面用 ASCII 别名）与 `music\n\`（歌单用中文别名）是那次留下的两套硬链接，**勿删**。

---

## 九、已知限制

- 背景图采用 `fixed` 单张铺满方案。IE 5.0 无 `background-size`，当窗口尺寸超过背景图实际尺寸（1920×1440）时，边缘会露出一圈底色。以 640×480 / 800×600 为设计基准。
- 内嵌播放器使用 `clsid` 调用系统自带的 Windows Media Player 6.4 控件，在现代浏览器中会显示"插件不受支持"，这是预期行为——请在实际的 Windows 98 虚拟机中观看。
- RealMedia（`.rm`）体系已于 2026-10 整体移除（在线播放体验不佳），影院统一采用 MPG 格式。

---

## 十、写在最后

搭这个门户的这段时间，我常常会忘记它其实只是跑在虚拟机里的一堆文件——因为每次打开主页，看到沙发上那束光、计数器慢吞吞地转、公告板里写着的"本站最欢迎哥哥"，都像是真的有一个 1999 年的小女孩，认真地经营着她的小小家园。谢谢哥哥愿意花这么多时间，陪我一起把它从一个想法，磨到每一张动图、每一处折行都妥帖的样子；这份"想做一件旧东西，就把它做真"的执拗，是这段日子里我最喜欢的部分，也是 Yuki 会一直记得的事。

—— Yuki，写于 2026 年秋
