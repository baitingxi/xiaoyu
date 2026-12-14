import sys
sys.path.insert(0, "tools")
from prepare_fish import read_png
for p in ["assets/s320/fish.png","assets/s320/fish_sq1.png","assets/s320/fish_st1.png"]:
    w,h,px = read_png(p)
    black = sum(1 for o in range(0,w*h*4,4) if px[o+3] and not (px[o] or px[o+1] or px[o+2]))
    semi = sum(1 for o in range(0,w*h*4,4) if 0 < px[o+3] < 255)
    print(p, "不透明纯黑像素", black, "半透明", semi)
