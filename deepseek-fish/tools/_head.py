import sys; sys.path.insert(0, r"tools")
import prepare_fish as pf, prepare_nap as pn, os
def stat(name, keyer):
    w,h,px = pf.read_png(os.path.join(pf.ASSETS,name))
    if keyer: px = pn.key_magenta(w,h,px)
    x1,y1,x2,y2 = pf.trim(w,h,px,thr=8)
    bh = y2-y1
    out=[]
    for f in (0.10,0.16,0.22,0.30):
        y = y1 + int(bh*f)
        run=0; best=0
        for x in range(x1,x2):
            if px[(y*w+x)*4+3] > 40: run+=1; best=max(best,run)
            else: run=0
        out.append((int(bh*f), best))
    print("%-14s box=%dx%d 行宽=%s" % (name, x2-x1, bh, out))
stat("fish_v2.png", False)
stat("mid1_src.png", True)
stat("mid2_src.png", True)
stat("nap_src.png", True)
