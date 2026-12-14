import sys
sys.path.insert(0, "tools")
from prepare_fish import read_png

w, h, px = read_png("assets/s320/fish.png")
white = bytearray(w*h)
for i in range(w*h):
    o = i*4
    if px[o+3] and px[o] >= 246 and px[o+1] >= 246 and px[o+2] >= 246:
        white[i] = 1

seen = bytearray(w*h)
comps = []
for i in range(w*h):
    if not white[i] or seen[i]:
        continue
    stack = [i]; seen[i] = 1; n = 0; xs = ys = 0
    while stack:
        j = stack.pop(); n += 1
        x, y = j % w, j // w
        xs += x; ys += y
        for k in (j-1, j+1, j-w, j+w):
            if 0 <= k < w*h and white[k] and not seen[k]:
                seen[k] = 1; stack.append(k)
    comps.append((n, xs//n, ys//n))
comps.sort(reverse=True)
print("纯白连通块数量", len(comps))
for n, x, y in comps[:8]:
    print("  %6d 像素  中心(%d,%d)" % (n, x, y))
small = [c for c in comps if c[0] < 1500]
print("小于 1500 像素的小白块：%d 个" % len(small))
