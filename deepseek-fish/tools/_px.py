import sys, os
sys.path.insert(0, r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish\tools")
from prepare_fish import read_png
p = r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish\assets\s240\fish.png"
w, h, px = read_png(p)
n = w * h
mag = 0
alpha = set()
for i in range(0, len(px), 4):
    r, g, b, a = px[i], px[i+1], px[i+2], px[i+3]
    alpha.add(a)
    if (r, g, b) == (255, 0, 255):
        mag += 1
print("size=%dx%d total=%d magenta=%d ratio=%.3f alphas=%s" % (w, h, n, mag, mag / n, sorted(alpha)[:6]))