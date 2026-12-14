import sys
sys.path.insert(0, "tools")
from prepare_fish import write_png
w = h = 120
px = bytearray()
for y in range(h):
    for x in range(w):
        inside = 30 <= x < 90 and 30 <= y < 90
        px += bytes((220, 60, 60, 255)) if inside else bytes((32, 36, 44, 255))
write_png("预览/_sanity.png", w, h, px)
print("ok")
