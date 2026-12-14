import sys
sys.path.insert(0, "tools")
from prepare_fish import read_png
w,h,px = read_png("预览/检查-深底合成.png")
print(w,h,"角", tuple(px[0:4]), "中心", tuple(px[((h//2)*w+w//2)*4:((h//2)*w+w//2)*4+4]))
