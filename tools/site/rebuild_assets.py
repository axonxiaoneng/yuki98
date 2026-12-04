#!/usr/bin/env python3
"""重建 Yuki98 家园素材（PIL 版，避开 ffmpeg 无限源 + palettegen 的内存坑）

v2 修正（用户反馈）：
  - 抠图"扣过头"：Q 版头像的脸是白色、与白色背景连通 -> floodfill 连脸一起抠了。
    改为「严格阈值 + 孔洞填充」：只抠与图像边界连通的纯色底，被人物包围的白色区域恢复不透明。
  - 页面背景：改成整块房间图 cover 铺满（不重复、不留白），横向镜像无缝。
  - 不再生成页面内展示用的 bg_room.jpg / room_small.jpg（用户要求去掉"Yuki 的房间"区块）。
"""
from PIL import Image, ImageDraw, ImageEnhance
import numpy as np, os, glob

SRC = "/mnt/d/win9x/yuki98/src/assets"
OUT = "/mnt/d/win9x/yuki98/assets"
os.makedirs(OUT, exist_ok=True)


def fill_holes(mask_bg):
    """从边界开始传播，返回 mask_bg 中"真正与边界连通"的部分"""
    reach = np.zeros_like(mask_bg)
    reach[0, :] |= mask_bg[0, :]
    reach[-1, :] |= mask_bg[-1, :]
    reach[:, 0] |= mask_bg[:, 0]
    reach[:, -1] |= mask_bg[:, -1]
    while True:
        new = reach.copy()
        new[1:, :] |= reach[:-1, :] & mask_bg[1:, :]
        new[:-1, :] |= reach[1:, :] & mask_bg[:-1, :]
        new[:, 1:] |= reach[:, :-1] & mask_bg[:, 1:]
        new[:, :-1] |= reach[:, 1:] & mask_bg[:, :-1]
        if np.array_equal(new, reach):
            return reach
        reach = new


def key_bg(im, thresh=10):
    """抠纯色底：严格 floodfill + 孔洞填充（救回被人物包住的白色区域，如脸）"""
    im = im.convert("RGBA")
    W, H = im.size
    for pt in [(0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)]:
        try:
            ImageDraw.floodfill(im, pt, (0, 0, 0, 0), thresh=thresh)
        except Exception as e:
            print("   floodfail", pt, e)
    arr = np.array(im)
    bg = arr[:, :, 3] == 0                      # 被抠掉的
    if not bg.any():
        return im
    reach = fill_holes(bg)
    holes = bg & ~reach                         # 被人物围住的"伪背景" -> 恢复
    if holes.any():
        arr[holes, 3] = 255
        im = Image.fromarray(arr, "RGBA")
    return im


def bleed(rgb, mask, iters=12):
    """把被透明像素污染的边缘 RGB 用最近的有效像素颜色填掉"""
    out = rgb.astype(np.float32)
    valid = mask.copy()
    for _ in range(iters):
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sh = np.roll(np.roll(out, dy, 0), dx, 1)
            sv = np.roll(np.roll(valid, dy, 0), dx, 1)
            f = (~valid) & sv
            if f.any():
                out[f] = sh[f]
                valid |= f
    return out.astype(np.uint8)


def save_trans_gif(im, path, w, h):
    """RGBA -> 透明 GIF(1bit alpha)，边缘干净"""
    im = im.convert("RGBA").resize((w, h), Image.LANCZOS)
    a = np.array(im)
    al = a[:, :, 3]
    m = al >= 128
    if not m.any():
        print("  !! 全透明: ", path)
        return False
    rgb = bleed(a[:, :, :3], m, 12)
    solid = Image.fromarray(rgb, "RGB").quantize(colors=255, method=Image.MEDIANCUT, dither=Image.NONE)
    pal = list(solid.getpalette() or [])
    while len(pal) < 256 * 3:          # 补足到 256 色；索引 255 留给透明
        pal += [0, 0, 0]
    arr = np.array(solid).copy()
    arr[~m] = 255                      # 透明色索引 = 255
    p = Image.fromarray(arr, "P")
    p.putpalette(pal[: 256 * 3])
    p.save(path, "GIF", transparency=255)
    return True


def mask_gif(im, path, w, h, color=(0, 0, 128)):
    """低 alpha 图标 -> 归一化 + 染成单色实心"""
    a = np.array(im.convert("RGBA"))
    al = a[:, :, 3].astype(np.float32)
    top = float(al.max())
    if top <= 0:
        return False
    al = np.clip(al * (255.0 / top), 0, 255).astype(np.uint8)
    rgb = np.zeros((a.shape[0], a.shape[1], 3), np.uint8)
    rgb[:, :] = color
    im2 = Image.fromarray(np.dstack([rgb, al]), "RGBA").resize((w, h), Image.LANCZOS)
    m2 = np.array(im2)[:, :, 3] >= 128
    if not m2.any():
        return False
    arr = np.full((h, w), 255, np.uint8)
    arr[m2] = 0
    p = Image.fromarray(arr, "P")
    p.putpalette(list(color) + [0] * (256 * 3 - 3))
    p.save(path, "GIF", transparency=255)
    return True


def flat_gif(im, path, w, h, bg=(255, 255, 255)):
    """RGBA -> 实底 GIF，contain + 居中，antialiased"""
    im = im.convert("RGBA")
    r = min(w / im.width, h / im.height)
    nw, nh = max(1, round(im.width * r)), max(1, round(im.height * r))
    s = im.resize((nw, nh), Image.LANCZOS)
    c = Image.new("RGB", (w, h), bg)
    c.paste(s, ((w - nw) // 2, (h - nh) // 2), s)
    c.quantize(colors=256, method=Image.MEDIANCUT, dither=Image.NONE).save(path, "GIF")
    return True


def cover(im, w, h):
    """裁切居中后缩放到精确 w x h（不变形）"""
    r = max(w / im.width, h / im.height)
    s = im.resize((max(w, round(im.width * r)), max(h, round(im.height * r))), Image.LANCZOS)
    l = (s.width - w) // 2
    t = (s.height - h) // 2
    return s.crop((l, t, l + w, t + h))


done, fail = [], []
def rec(ok, name, extra=""):
    (done if ok else fail).append(name + (" " + extra if extra else ""))


YS = f"{SRC}/characters/yuki-space"
ST = f"{SRC}/art/costumes"

print("== 1) 相册立绘 100x146 白底 ==")
for cid, nm in (("0003", "still_winter"), ("0002", "still_uniform"), ("0004", "still_pink")):
    p = f"{ST}/DRS_SUIT_{cid}/still/DRS_SUIT_{cid}_still_normal_v01.png"
    try:
        flat_gif(Image.open(p), f"{OUT}/{nm}.gif", 100, 146, (255, 255, 255))
        rec(True, nm + ".gif")
    except Exception as e:
        rec(False, nm, str(e))

print("== 2) 透明小图（严格抠图 + 孔洞填充）==")
jobs = [
    (key_bg(Image.open(f"{YS}/yuki-3.png"), 10),       "yuki_logo.gif",   58, 58),
    (key_bg(Image.open(f"{YS}/yuki-default.png"), 10), "yuki_logo2.gif",  58, 58),
    (Image.open(f"{SRC}/characters/pet-1.png"),        "yuki_pet.gif",    64, 64),
]
# 房间小人：绿底精灵表 -> 取左上那一帧
sp = Image.open(f"{SRC}/house/idle.png").convert("RGBA")
sp = sp.crop((0, 0, sp.width // 2, sp.height // 2))
jobs.append((key_bg(sp, 60), "yuki_room.gif", 64, 64))
i = 0
for f in sorted(glob.glob(f"{YS}/yuki-*.png")):
    i += 1
    jobs.append((key_bg(Image.open(f), 10), f"yuki_face_{i}.gif", 32, 32))
for im, nm, w, h in jobs:
    try:
        rec(save_trans_gif(im, f"{OUT}/{nm}", w, h), nm)
    except Exception as e:
        rec(False, nm, str(e))

print("== 3) 游戏 UI 图标 24x24 透明 ==")
icondir = f"{SRC}/icon"
# 6 个"淡影"图标（整幅 alpha 只有 77）-> 归一化 + 染成页面主色深蓝
for f in sorted(glob.glob(f"{icondir}/icon_func_*.png")):
    nm = "ico_" + os.path.basename(f)[:-4] + ".gif"
    try:
        rec(mask_gif(Image.open(f), f"{OUT}/{nm}", 24, 24, (0, 0, 128)), nm)
    except Exception as e:
        rec(False, nm, str(e))
for f in [f"{icondir}/star.png", f"{icondir}/icon_gift.png",
          f"{icondir}/filter.png", f"{icondir}/icon_camera.png"]:
    if not os.path.exists(f):
        rec(False, os.path.basename(f), "missing")
        continue
    nm = "ico_" + os.path.basename(f)[:-4] + ".gif"
    try:
        if "icon_camera" in f:            # 正常深色实心图标
            im = Image.open(f).convert("RGBA")
            r = 128 / max(im.size)
            im = im.resize((max(1, round(im.width * r)), max(1, round(im.height * r))), Image.LANCZOS)
            rec(save_trans_gif(im, f"{OUT}/{nm}", 24, 24), nm)
        else:                             # star/filter 纯白图标、gift 淡影 -> 归一化 + 染色
            col = (255, 204, 0) if "star" in f else (0, 0, 128)
            rec(mask_gif(Image.open(f), f"{OUT}/{nm}", 24, 24, col), nm)
    except Exception as e:
        rec(False, nm, str(e))

print("== 4) 页面背景：房间图 cover + 纵向镜像 + 横向镜像（清晰、无缝、铺满）==")
room = Image.open(f"{SRC}/backgrounds/livingroom-test1.png").convert("RGB")     # 2926x1645
A = cover(room, 1280, 1300)                    # 缩小到 0.79 倍 -> 清晰
col = Image.new("RGB", (1280, 2600))
col.paste(A, (0, 0))
col.paste(A.transpose(Image.FLIP_TOP_BOTTOM), (0, 1300))
mir = Image.new("RGB", (2560, 2600))
mir.paste(col, (0, 0))
mir.paste(col.transpose(Image.FLIP_LEFT_RIGHT), (1280, 0))
mir = ImageEnhance.Color(mir).enhance(0.90)
mir = ImageEnhance.Brightness(mir).enhance(1.04)
mir.save(f"{OUT}/bg_page.jpg", quality=82)

print("== 5) 横幅 ==")
b = Image.new("RGB", (468, 60), (0, 0, 128))
st3 = Image.open(f"{ST}/DRS_SUIT_0003/still/DRS_SUIT_0003_still_normal_v01.png").convert("RGBA")
crop = st3.crop((int(st3.width * 0.30), int(st3.height * 0.015), int(st3.width * 0.72), int(st3.height * 0.60)))
h = 58
crop = crop.resize((round(crop.width * h / crop.height), h), Image.LANCZOS)
b.paste(crop, (6, 1), crop)
for x, fn in ((352, "yuki-3.png"), (408, "yuki-default.png")):
    fi = key_bg(Image.open(f"{YS}/{fn}"), 10).resize((56, 56), Image.LANCZOS)
    b.paste(fi, (x, 2), fi)
b.quantize(colors=256, method=Image.MEDIANCUT, dither=Image.NONE).save(f"{OUT}/banner_468x60.gif")

b2 = Image.new("RGB", (276, 40), (238, 238, 255))
for x, fn in ((4, "yuki-3.png"), (238, "yuki-default.png")):
    fi = key_bg(Image.open(f"{YS}/{fn}"), 10).resize((34, 34), Image.LANCZOS)
    b2.paste(fi, (x, 3), fi)
b2.quantize(colors=256, method=Image.MEDIANCUT, dither=Image.NONE).save(f"{OUT}/banner_276x40.gif")

print("\n== 完成 %d / 失败 %d ==" % (len(done), len(fail)))
for d in done:
    print("  OK  ", d)
for f_ in fail:
    print("  FAIL", f_)
