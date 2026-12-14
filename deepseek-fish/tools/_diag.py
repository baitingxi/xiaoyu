import sys
sys.path.insert(0, "tools")
from prepare_fish import read_png
for p in ["assets/s320/fish.png", "assets/fish_full.png", "assets/fish_raw.png"]:
    w,h,px = read_png(p)
    i = 0
    print(p, w, "x", h, "取样(0,0)", tuple(px[0:4]), "中心", tuple(px[((h//2)*w + w//2)*4:((h//2)*w + w//2)*4+4]))
