# 任务：把一个 1999 年复古门户首页改写成「Yuki98 家园」

你是一位前端工程师。请只产出**一个文件**，不要修改其它任何文件。

## 输入与输出（全部是 WSL 路径）
- 参考页（**只读，绝对不要改**）：`/mnt/d/win9x/portal98/index_v3.utf8.html`
  这是已完成的「搜狐 1999 复刻版」门户页，结构、年代感写法都在里面，先完整读一遍。
- 你要写的新文件：`/mnt/d/win9x/yuki98/index_yuki98.utf8.html`（UTF-8 源码，另外有人负责转 GBK）
- 素材目录：`/mnt/d/win9x/yuki98/assets/`（Yuki 素材）和 `/mnt/d/win9x/yuki98/assets/period/`（1999 年代感素材）

## 硬性约束（违反即失败）
1. **必须能在 Windows 98 + IE 5.0 上渲染**：只用旧式 HTML —— `<table>` 布局、`<font>`、`<center>`、`<marquee>`、`<bgsound>`、`<hr>`、`<input>`、`<select>`。**禁止** CSS3（flex/grid/渐变/圆角/box-shadow/媒体查询）、禁止外链 CSS/JS、禁止任何 JavaScript。`<marquee>` 是 IE 原生支持，可以用。
2. **页面总宽 620px**（用户的 Win98 分辨率是 640×480），最外层居中表格 `width="620"`。
3. 图片一律**相对路径**（`assets/xxx.gif`），禁止外链图片。所有 `<img>` 必须写 width/height 且**与下面清单里的真实尺寸一致**。
4. 页面里**不得出现"搜狐 / sohu"字样**，品牌整体改为 **Yuki98**。
5. `<head>` 里保留 `<meta http-equiv="Content-Type" content="text/html; charset=gb2312">`（源码写 UTF-8 没关系，转码由别人做）。
6. 结构照抄参考页的骨架顺序：站标行 → 导航条 → 搜索行 → 横幅广告行 → 滚动头条 → 三栏主体 → 精选站点 → 下载中心 → 横幅 → 页脚（徽章行 + 站长信息 + 版权）。

## Yuki 素材清单（真实尺寸已标注）
  - assets/banner_276x40.gif  (276x40, 3KB)
  - assets/banner_468x60.gif  (468x60, 4KB)
  - assets/bg_tile.gif  (200x200, 17KB)
  - assets/bgm_enter.wav  (?, 215KB)
  - assets/favicon.ico  (16x16, 132KB)
  - assets/ico_filter.gif  (24x24, 0KB)
  - assets/ico_icon_camera.gif  (24x24, 0KB)
  - assets/ico_icon_func_battle.gif  (24x24, 0KB)
  - assets/ico_icon_func_date.gif  (24x24, 0KB)
  - assets/ico_icon_func_game.gif  (24x24, 0KB)
  - assets/ico_icon_func_story.gif  (24x24, 0KB)
  - assets/ico_icon_func_todo.gif  (24x24, 0KB)
  - assets/ico_icon_func_travel.gif  (24x24, 0KB)
  - assets/ico_icon_gift.gif  (24x24, 1KB)
  - assets/ico_star.gif  (24x24, 0KB)
  - assets/still_pink.gif  (100x146, 8KB)
  - assets/still_uniform.gif  (100x146, 7KB)
  - assets/still_winter.gif  (100x146, 5KB)
  - assets/yuki_bust_winter.gif  (96x96, 7KB)
  - assets/yuki_emoji_1.gif  (88x88, 334KB)
  - assets/yuki_emoji_2.gif  (88x88, 226KB)
  - assets/yuki_emoji_3.gif  (88x88, 134KB)
  - assets/yuki_emoji_4.gif  (88x88, 78KB)
  - assets/yuki_emoji_5.gif  (88x88, 139KB)
  - assets/yuki_emoji_6.gif  (88x88, 132KB)
  - assets/yuki_face_1.gif  (32x32, 1KB)
  - assets/yuki_face_2.gif  (32x32, 1KB)
  - assets/yuki_face_3.gif  (32x32, 1KB)
  - assets/yuki_face_4.gif  (32x32, 1KB)
  - assets/yuki_face_5.gif  (32x32, 1KB)
  - assets/yuki_face_6.gif  (32x32, 1KB)
  - assets/yuki_logo.gif  (58x58, 4KB)
  - assets/yuki_logo2.gif  (58x58, 3KB)
  - assets/yuki_pet.gif  (64x64, 2KB)
  - assets/yuki_room.gif  (64x64, 3KB)

## 年代感素材（assets/period/）
  - assets/period/bar_2.gif  (425x20)
  - assets/period/bg_space_2.gif  (256x256)
  - assets/period/flame_0.gif  (88x31)
  - assets/period/globe_1.gif  (70x70)
  - assets/period/globe_2.gif  (96x96)
  - assets/period/mail_3.gif  (96x64)
  - assets/period/netease_news276.gif  (276x40)
  - assets/period/new_0.gif  (88x31)
  - assets/period/new_2.gif  (158x120)
  - assets/period/rep_arrow2_34_37.gif  (37x34)
  - assets/period/rep_geocities_40_84.gif  (84x40)
  - assets/period/rep_ie_48_120.gif  (120x48)
  - assets/period/rep_netscape_38_95.gif  (95x38)
  - assets/period/rep_weather_14_15.gif  (15x14)
  - assets/period/sohu_01_14.gif  (233x30)
  - assets/period/sohu_01_15s.gif  (250x40)
  - assets/period/sohu_108x60.gif  (108x60)
  - assets/period/sohu_1130.gif  (250x40)
  - assets/period/sohu_1201.gif  (468x60)
  - assets/period/sohu_468x60_1.gif  (468x60)
  - assets/period/sohu_468x60_2.gif  (468x60)
  - assets/period/sohu_468x60_3.gif  (468x60)
  - assets/period/sohu_akn.gif  (108x60)
  - assets/period/sohu_robbin.gif  (108x60)
  - assets/period/sohu_soh990118.gif  (233x33)
  - assets/period/ucon_2.gif  (323x118)
  - assets/period/welcome_0.gif  (88x31)

## 内容要求
- **站标区**：用 `assets/yuki_logo.gif`(58x58) 或 `assets/yuki_bust_winter.gif`(96x96) 当站标图，旁边用 `<font>` 写站名「**Yuki98 家园**」＋一句标语（例如「出门靠地图，上网找 Yuki」这类 1999 风味）。
- **今日 Yuki**：8~9 条短句，全是"她今天做了什么/心情如何"，用妹妹系口吻（温柔、爱撒娇、会关心人），中文，每条前面配 `assets/period/rep_arrow2_34_37.gif`(37x34，显示 14x13) 当项目符号。
- **分类目录**：做成两列共 18 个栏目，名字 Yuki 化，例如：Yuki 的相册 / Yuki 的歌单 / Yuki 的日记 / 心情小屋 / 妹居物语 / 学习笔记 / 桌面宠物 / 料理教室 / 旅行相册 / 留言簿 / 友链 / 音乐盒 / 换装间 / 闹钟 / 小游戏 / 公告板 / 提问箱 / 关于 Yuki。英文副标可保留 1999 那种双语小字。
- **本站精选**：保留这 5 个真实可用网址：`http://info.cern.ch/`、`http://example.com/`、`http://68k.news/`、`http://mirrors.163.com/`、`http://ftp.gnu.org/`
- **下载中心**：WinZip 7.0 / ACDSee 2.4 / Winamp 2.05 / 3dfx Voodoo2 驱动 / DirectX 6.1 / IE 5.0（链接用 `#` 占位）
- **计数器**：`第 NO.1191528 位访客`（风格照参考页），旁边可放 `assets/yuki_pet.gif`(64x64) 或 `yuki_room.gif`(64x64)
- **横幅**：用 `assets/banner_468x60.gif`(468x60) 和 `assets/banner_276x40.gif`(276x40)，再混 1~2 张 period 里的老广告（`sohu_*` 那几张**不要用**，其它如 `netease_news276.gif` 可用），保留"广告位"的年代感
- **动图与炫技层**：滚动头条 `<marquee>`、闪烁 NEW(`period/new_0.gif`)、`period/ucon_2.gif` 做"建设中"、`period/bar_2.gif` 彩虹横条分隔、背景可用 `assets/bg_tile.gif` 或 `period/bg_space_2.gif` 平铺、6 个 `assets/yuki_emoji_*.gif`(88x88) 放在"友链/公告"区做装饰
- **进站音乐**：`<bgsound src="assets/bgm_enter.wav" loop="1">` 放在 `</head>` 前
- **favicon**：`<link rel="shortcut icon" href="assets/favicon.ico">`
- **页脚**：站长 Yuki / `此网站建于 Intel 架构服务器` / `最佳浏览：640×480，IE 5.0 或 Netscape 4.0 以上` / `Copyright(C)1998-2026 Yuki98 家园`，徽章行用 `period/rep_netscape_38_95.gif`、`rep_ie_48_120.gif`、`period/new_0.gif`、`period/flame_0.gif`、`period/welcome_0.gif`
- 导航条那一行用文字链接（新闻/相册/歌单/日记/留言簿/下载/关于），配色沿用参考页的 `#000080` / `#EEEECC` / `#FFCC66` 这类 1999 配色。

## 完成前自检（必须做）
1. 列出文件里所有 `assets/...` 引用，逐一确认在 `/mnt/d/win9x/yuki98/assets/` 下真实存在（用 bash 检查），把缺失项打印出来；如有缺失，改用清单里存在的素材。
2. 确认文件里没有 "搜狐" / "sohu" 字样。
3. 确认没有任何 `<style>`、`class=` 外的 CSS、`<script>`。

完成后简短汇报：写了哪些区块、用了哪些素材、自检结果。
