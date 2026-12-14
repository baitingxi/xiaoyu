import sys
sys.path.insert(0, "tools")
from prepare_fish import read_png
w,h,px = read_png("assets/s200/fish.png")
semi = sum(1 for o in range(3, w*h*4, 4) if 0 < px[o] < 255)
print("半透明像素", semi, "/", w*h)
