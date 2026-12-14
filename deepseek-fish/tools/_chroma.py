# -*- coding: utf-8 -*-
"""把品红背景抠成透明，供合成预览用。"""
import sys
sys.path.insert(0, r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish\tools")
from prepare_fish import read_png, write_png

src, dst = sys.argv[1], sys.argv[2]
w, h, px = read_png(src)
out = bytearray(px)
for i in range(0, len(out), 4):
    if (out[i], out[i+1], out[i+2]) == (255, 0, 255):
        out[i+3] = 0
    else:
        out[i+3] = 255
write_png(dst, w, h, out)
print("%dx%d" % (w, h))