import sys, os
sys.path.insert(0, r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish\tools")
import prepare_fish as pf
for s in ("s160","s240","s400","s720"):
    p = os.path.join(pf.ASSETS, s, "fish.png")
    w,h,px = pf.read_png(p)
    tw,th,_ = pf.trim(w,h,px)
    a,b,c,d = pf.trim(w,h,px)[0], None, None, None
    print(s, "canvas=%dx%d" % (w,h), "trim_box=%s" % (b if False else pf.trim(w,h,px)[1:],))
