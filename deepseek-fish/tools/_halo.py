import sys
sys.path.insert(0, "tools")
from prepare_fish import read_png, write_png

w, h, px = read_png("assets/s320/fish.png")
bg = (32, 36, 44)
out = bytearray(w*h*4)
light_ring = 0
for i in range(w*h):
    o = i*4
    a = px[o+3]
    r, g, b = px[o], px[o+1], px[o+2]
    out[o:o+4] = bytes((r, g, b, 255)) if a else bytes((bg[0], bg[1], bg[2], 255))
# 统计贴着透明的浅色像素
for y in range(1, h-1):
    for x in range(1, w-1):
        i = y*w + x; o = i*4
        if not px[o+3]:
            continue
        if px[o] > 200 and px[o+1] > 200 and px[o+2] > 200:
            if not (px[(i-1)*4+3] and px[(i+1)*4+3] and px[(i-w)*4+3] and px[(i+w)*4+3]):
                light_ring += 1
write_png("预览/检查-深底合成.png", w, h, out)
print("贴边浅色像素数：", light_ring)
