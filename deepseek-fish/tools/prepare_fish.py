# -*- coding: utf-8 -*-
"""把源图切成桌宠要用的几张精灵图（纯标准库，不依赖 Pillow）。

生成的都是透明底 PNG，底边对齐，方便做「Q 弹」挤压回弹动画。
默认一次出三档尺寸，放在 assets/s200、assets/s240、assets/s280，
桌宠设置里可以随时切换：

    fish.png       站立
    fish_sq1.png   压扁（重）
    fish_sq2.png   压扁（轻）
    fish_st1.png   拉长（重）
    fish_st2.png   拉长（轻）

缩放用面积平均（边缘不发黑），缩完再做一次轻度锐化（否则小图会肉）。

用法：
    python tools/prepare_fish.py                  # 默认读 fish_full.png，出 200/240/280
    python tools/prepare_fish.py 新图.png         # 换形象
    python tools/prepare_fish.py 新图.png 260     # 只出一种尺寸
"""
import os
import struct
import sys
import zlib

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(BASE_DIR, "assets")

# name, 宽比例, 高比例
FRAMES = [
    ("fish.png",     1.000, 1.000),
    ("fish_sq1.png", 1.125, 0.900),
    ("fish_sq2.png", 1.050, 0.963),
    ("fish_st1.png", 0.913, 1.113),
    ("fish_st2.png", 0.975, 1.056),
]

# 尺寸阶梯：设置面板的滑条会在这些档之间吸附
LADDER = [160, 200, 240, 280, 320, 360, 400, 440, 480, 560, 640, 720]
MASTER_SIDE = 1080         # 主图放大到 1080：高 DPI 屏要 720 档，主图小了就该糊了


# ---------------- PNG 读写 ----------------
def read_png(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("不是 PNG 文件：%s" % path)

    pos, idat, w = 8, bytearray(), None
    h = depth = ctype = None
    while pos < len(data):
        (ln,) = struct.unpack(">I", data[pos:pos + 4])
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if interlace:
                raise ValueError("不支持隔行扫描 PNG，请另存为普通 PNG")
            if depth != 8:
                raise ValueError("只支持 8 位通道的 PNG（当前 %d 位）" % depth)
            if ctype not in (2, 6):
                raise ValueError("只支持 RGB / RGBA 的 PNG（当前类型 %d）" % ctype)
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            break

    raw = zlib.decompress(bytes(idat))
    ch = 4 if ctype == 6 else 3
    stride = w * ch
    out = bytearray(w * h * 4)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:                       # Sub
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xFF
        elif ft == 2:                     # Up
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:                     # Average
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ft == 4:                     # Paeth
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        prev = line

        o = y * w * 4
        if ch == 4:
            out[o:o + w * 4] = line
        else:
            for x in range(w):
                out[o + x * 4] = line[x * 3]
                out[o + x * 4 + 1] = line[x * 3 + 1]
                out[o + x * 4 + 2] = line[x * 3 + 2]
                out[o + x * 4 + 3] = 255
    return w, h, out


def write_png(path, w, h, px):
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw += px[y * stride:(y + 1) * stride]

    def chunk(typ, body):
        return (struct.pack(">I", len(body)) + typ + body
                + struct.pack(">I", zlib.crc32(typ + body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


# ---------------- 图像处理 ----------------
def trim(w, h, px, thr=6):
    x1, y1, x2, y2 = w, h, -1, -1
    for y in range(h):
        row = y * w * 4
        for x in range(w):
            if px[row + x * 4 + 3] > thr:
                if x < x1:
                    x1 = x
                if x > x2:
                    x2 = x
                if y < y1:
                    y1 = y
                if y > y2:
                    y2 = y
    if x2 < 0:
        return 0, 0, w, h
    return x1, y1, x2 + 1, y2 + 1


def resize(sw, sh, src, tw, th):
    """面积平均缩放，先乘 alpha 再还原，边缘不会发黑。"""
    out = bytearray(tw * th * 4)
    xr = sw / tw
    yr = sh / th
    for ty in range(th):
        y0, y1 = int(ty * yr), max(int((ty + 1) * yr), int(ty * yr) + 1)
        for tx in range(tw):
            x0, x1 = int(tx * xr), max(int((tx + 1) * xr), int(tx * xr) + 1)
            r = g = b = a = n = 0
            for sy in range(y0, min(y1, sh)):
                base = sy * sw * 4
                for sx in range(x0, min(x1, sw)):
                    o = base + sx * 4
                    al = src[o + 3]
                    r += src[o] * al
                    g += src[o + 1] * al
                    b += src[o + 2] * al
                    a += al
                    n += 1
            o = (ty * tw + tx) * 4
            if a:
                out[o] = min(255, r // a)
                out[o + 1] = min(255, g // a)
                out[o + 2] = min(255, b // a)
                out[o + 3] = min(255, a // max(n, 1))
    return out


def sharpen(w, h, px, amount=0.6):
    """3x3 反锐化掩模。缩小后边缘会发糊，补一点点锐度才不肉。

    只处理完全实心、且四邻也不透明的像素，避免在透明边上拉出黑边。
    """
    src = bytes(px)
    out = bytearray(src)
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            o = (y * w + x) * 4
            if src[o + 3] < 250:
                continue
            ok = True
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if src[o + dy * w * 4 + dx * 4 + 3] < 250:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                continue
            for c in range(3):
                acc = 0
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        acc += src[o + dy * w * 4 + dx * 4 + c]
                blur = acc / 9.0
                v = src[o + c] + amount * (src[o + c] - blur)
                out[o + c] = 0 if v < 0 else (255 if v > 255 else int(v))
    return out


def key_white(w, h, px, tol=230, erode=2):
    """把「白底」抠成透明。

    补脚那张图的背景是不透明白色，直接缩放会把白底糊进头发缝隙里，
    看起来就是「人物身上掺着白边」。做法是从四周往内泛洪，
    只吃掉和白底连通的白，白裙子被描边圈住所以不会被误伤。
    最后再向外扩 1–2 圈，把交界处的半白白边一起削掉。
    """
    mask = bytearray(w * h)          # 1 = 判定为背景
    stack = []
    for x in range(w):
        stack.append((x, 0))
        stack.append((x, h - 1))
    for y in range(h):
        stack.append((0, y))
        stack.append((w - 1, y))

    def whiteish(i):
        o = i * 4
        return px[o + 3] and px[o] >= tol and px[o + 1] >= tol and px[o + 2] >= tol

    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h:
            continue
        i = y * w + x
        if mask[i] or not whiteish(i):
            continue
        mask[i] = 1
        stack.append((x + 1, y))
        stack.append((x - 1, y))
        stack.append((x, y + 1))
        stack.append((x, y - 1))

    # 干掉贴着背景的那几圈浅色像素（白边），但不动深色的线稿
    for _ in range(erode):
        grow = []
        for y in range(1, h - 1):
            base = y * w
            for x in range(1, w - 1):
                i = base + x
                if mask[i]:
                    continue
                o = i * 4
                if px[o] < 200 or px[o + 1] < 200 or px[o + 2] < 200:
                    continue
                if (mask[i - 1] or mask[i + 1] or mask[i - w] or mask[i + w]):
                    grow.append(i)
        if not grow:
            break
        for i in grow:
            mask[i] = 1

    for i in range(w * h):
        if mask[i]:
            px[i * 4 + 3] = 0


def erode_alpha(w, h, px, passes=1):
    """把轮廓整体内缩若干像素。

    白底图和背景交界处总有一圈被白「冲淡」的浅色边，靠颜色判断删不干净；
    直接缩一圈最省事，缩完那一圈白边就没有了。
    """
    for _ in range(passes):
        kill = []
        for y in range(1, h - 1):
            base = y * w
            for x in range(1, w - 1):
                i = base + x
                if not px[i * 4 + 3]:
                    continue
                if not (px[(i - 1) * 4 + 3] and px[(i + 1) * 4 + 3]
                        and px[(i - w) * 4 + 3] and px[(i + w) * 4 + 3]):
                    kill.append(i * 4 + 3)
        if not kill:
            break
        for o in kill:
            px[o] = 0


def harden(w, h, px, cut=110):
    """把半透明边缘直接切成实心/透明，并避开纯黑。

    抠色窗口里的半透明像素会和窗口底色混色，边缘会挂一圈灰黑描边；
    切成硬边之后完全没有混色。纯黑像素还要躲开，否则会被当成透明色挖掉。
    """
    for o in range(0, w * h * 4, 4):
        a = px[o + 3]
        if 0 < a < 255:
            px[o + 3] = 255 if a >= cut else 0
        # 透明色是 #010101，纯黑和 #010101 都要躲开，否则会被挖成洞
        if px[o + 3] and px[o] <= 1 and px[o + 1] <= 1 and px[o + 2] <= 1:
            px[o] = px[o + 1] = px[o + 2] = 3


def build_master(src, sw, sh, max_side=MASTER_SIDE):
    """先去透明边，再缩成一张主图；各档尺寸都从主图切，避免反复扫大图。"""
    x1, y1, x2, y2 = trim(sw, sh, src)
    cw, chh = x2 - x1, y2 - y1
    crop = bytearray(cw * chh * 4)
    for y in range(chh):
        s = ((y + y1) * sw + x1) * 4
        crop[y * cw * 4:(y + 1) * cw * 4] = src[s:s + cw * 4]
    # 源图本身已是透明底（四角 alpha=0）就不用抠白，也不该再内缩，
    # 否则会把干净的边缘又咬掉一圈。
    has_alpha = (not crop[3]) or (not crop[(cw - 1) * 4 + 3]) or \
                (not crop[((chh - 1) * cw) * 4 + 3])
    if has_alpha:
        erode_n = 0
    else:
        key_white(cw, chh, crop)   # 补脚的图是白底，先抠干净再缩放
        erode_n = 3
    nx1, ny1, nx2, ny2 = trim(cw, chh, crop)      # 抠完白底再裁一次，脚底才贴得住
    if (nx2 - nx1, ny2 - ny1) != (cw, chh):
        nc = bytearray((nx2 - nx1) * (ny2 - ny1) * 4)
        nw = nx2 - nx1
        for y in range(ny2 - ny1):
            s = ((y + ny1) * cw + nx1) * 4
            nc[y * nw * 4:(y + 1) * nw * 4] = crop[s:s + nw * 4]
        cw, chh, crop = nw, ny2 - ny1, nc
    if erode_n:
        erode_alpha(cw, chh, crop, erode_n)   # 削掉白底糊出来的浅色描边
    scale = min(1.0, max_side / max(cw, chh))
    mw, mh = max(1, int(round(cw * scale))), max(1, int(round(chh * scale)))
    if (mw, mh) == (cw, chh):
        return cw, chh, crop
    return mw, mh, resize(cw, chh, crop, mw, mh)


def flatten_key(w, h, px, key=(255, 0, 255)):
    """把透明像素直接涂成透明色，并让整张图变成不透明。

    桌宠窗口靠「颜色键」抠背景：窗口里凡是等于这个颜色的像素都会被系统抹掉。
    只要图里还留着半透明像素，Tk 就会把它和窗口底色混一遍，边缘挂一圈杂色；
    干脆自己先混好，让每个像素要么是人物颜色、要么精确等于透明色。
    """
    for o in range(0, w * h * 4, 4):
        if not px[o + 3]:
            px[o], px[o + 1], px[o + 2] = key
        px[o + 3] = 255


def make_frame(src, sw, sh, box_w, box_h, trimmed=False):
    """按比例放进 box_w x box_h，水平居中、贴底。"""
    if trimmed:
        cw, chh, crop = sw, sh, src
    else:
        x1, y1, x2, y2 = trim(sw, sh, src)
        cw, chh = x2 - x1, y2 - y1
        crop = bytearray(cw * chh * 4)
        for y in range(chh):
            s = ((y + y1) * sw + x1) * 4
            crop[y * cw * 4:(y + 1) * cw * 4] = src[s:s + cw * 4]

    scale = min(box_w / cw, box_h / chh)
    tw, th = max(1, int(round(cw * scale))), max(1, int(round(chh * scale)))
    small = resize(cw, chh, crop, tw, th)
    small = sharpen(tw, th, small)
    erode_alpha(tw, th, small, 1)   # 重采样又会糊出一圈软边，再缩一像素
    harden(tw, th, small)

    canvas = bytearray(box_w * box_h * 4)
    ox, oy = (box_w - tw) // 2, box_h - th
    for y in range(th):
        d = ((y + oy) * box_w + ox) * 4
        canvas[d:d + tw * 4] = small[y * tw * 4:(y + 1) * tw * 4]
    flatten_key(box_w, box_h, canvas)   # 压成不透明，透明处=透明色
    return canvas


def main():
    src_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ASSETS, "fish_full.png")
    sizes = ([int(sys.argv[2])] if len(sys.argv) > 2 else list(LADDER))
    if not os.path.exists(src_path):
        print("找不到源图：%s" % src_path)
        return 1

    print("读源图 %s" % src_path)
    w, h, px = read_png(src_path)
    print("尺寸 %dx%d" % (w, h))

    mw, mh, master = build_master(px, w, h)
    print("主图 %dx%d（后续各档都从它切）" % (mw, mh))

    for base in sizes:
        out_dir = os.path.join(ASSETS, "s%d" % base)
        os.makedirs(out_dir, exist_ok=True)
        print("-- %d 像素 --" % base)
        for name, kw, kh in FRAMES:
            bw, bh = int(round(base * kw)), int(round(base * kh))
            canvas = make_frame(master, mw, mh, bw, bh, trimmed=True)
            dst = os.path.join(out_dir, name)
            write_png(dst, bw, bh, canvas)
            print("   %-13s %dx%d  %.1f KB" % (name, bw, bh,
                                               os.path.getsize(dst) / 1024))
        # 镜像帧：朝左走的时候用，形象本身一个像素都不改
        sw2, sh2, spx = read_png(os.path.join(out_dir, "fish.png"))
        mir = bytearray(len(spx))
        for y in range(sh2):
            row = y * sw2 * 4
            for x in range(sw2):
                s = row + x * 4
                d = row + (sw2 - 1 - x) * 4
                mir[d:d + 4] = spx[s:s + 4]
        dst = os.path.join(out_dir, "fish_L.png")
        write_png(dst, sw2, sh2, mir)
        print("   %-13s %dx%d  %.1f KB" % ("fish_L", sw2, sh2,
                                           os.path.getsize(dst) / 1024))
    print("完成，共 %d 档尺寸：%s" % (len(sizes), sizes))
    return 0


if __name__ == "__main__":
    sys.exit(main())