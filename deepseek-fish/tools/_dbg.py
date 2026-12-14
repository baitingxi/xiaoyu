import sys
sys.path.insert(0, r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish\tools")
import prepare_fish as pf, prepare_nap as pn
w,h,px = pf.read_png(pn.SRC)
print("corners", [(x,y,[px[(y*w+x)*4+i] for i in range(4)]) for x,y in ((2,2),(w-3,2),(2,h-3),(w//2,3))])
for t in (60,90,110,130):
    cnt=0
    for i in range(0,w*h*4,4):
        if px[i+3]>8:
            m=min(px[i],px[i+2])-px[i+1]
            if m>=t: cnt+=1
    print("thr",t,"opaque magenta px",cnt)
