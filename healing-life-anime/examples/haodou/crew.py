# 给少人的镜头补上伙伴：免费出一张"只多了人"的图，把人抠出来，跟着船晃贴回每一帧，前面在动的手、火苗照样挡在人前面。
# 用法：python -B 好豆/crew.py 22 [14 …]   → 好豆/video/NN修.mp4 ；第 20 镜先跑 fix20.py
import subprocess, os, sys, glob, cv2, numpy as np
H=os.path.dirname(os.path.abspath(__file__)); W,T=1280,720
# 图：选中的候选尾号；底：底图是第几帧；锚：量船晃的一块（左,上,右,下）；人：每人一圈(1280×720 坐标) + 晃法(左右,上下 像素, 几秒一轮, 错开)；眨：每只眼(中心x,y,半宽,半高,第几秒)；挡：手、火苗会从人前面经过的几块
CREW={}
exec(open(f'{H}/crew_set.py').read())
def read(p): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-f','rawvideo','-pix_fmt','bgr24','-'],capture_output=True,check=True).stdout,np.uint8).reshape(-1,T,W,3).copy()
gray=lambda f:cv2.cvtColor(f.astype(np.float32)/255,cv2.COLOR_BGR2GRAY)
def one(n):
    c=CREW[n]; src=f'{H}/video/{n}.mp4' if n!='20' else f'{H}/video/20柴.mp4'; v=read(src)
    B=cv2.imread(f'{H}/补人/底_{n}.png').astype(np.float32); G=cv2.imread(glob.glob(f'{H}/补人/{n}/*{c["图"]}.jpg')[0])
    G=cv2.resize(G,(W,T),interpolation=cv2.INTER_AREA)
    zone=np.zeros((T,W),np.uint8)
    for p,*_ in c['人']: cv2.fillPoly(zone,[np.array(p)],255)
    out=cv2.erode(255-zone,np.ones((25,25)))
    M=np.eye(2,3,dtype=np.float32); _,M=cv2.findTransformECC(gray(B),gray(G),M,cv2.MOTION_AFFINE,(3,80,1e-6),out,5)
    G=cv2.warpAffine(G,M,(W,T),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    ring=(cv2.dilate(zone,np.ones((61,61)))>0)&(out>0)
    G=np.clip(G*(B[ring].mean(0)/G[ring].mean(0)),0,255)          # 颜色对齐到原片
    d=np.abs(cv2.GaussianBlur(G,(0,0),1.2)-cv2.GaussianBlur(B,(0,0),1.2)).max(2)
    def shut(e):                                                 # 闭眼：把眼睛补成皮肤，再画一条弯弯的线
        x,y,rx,ry,_=e; k=np.zeros((T,W),np.uint8); cv2.ellipse(k,(x,y),(rx,ry),0,0,360,255,-1); g=cv2.inpaint(G.astype(np.uint8),k,4,cv2.INPAINT_TELEA)
        g=g.astype(np.float32); l=np.zeros((T,W),np.uint8); cv2.ellipse(l,(x*16,(y-1)*16),((rx-1)*16,3*16),0,10,170,255,1,cv2.LINE_AA,4)
        l=np.clip(cv2.GaussianBlur(l.astype(np.float32)/255,(0,0),.5)*1.5,0,1)[...,None]; g=g*(1-l)+np.float32([30,34,58])*l
        return g,cv2.GaussianBlur(k.astype(np.float32)/255,(0,0),1)[...,None]
    closed=[(e[4],*shut(e)) for e in c.get('眨',[])]
    def eyes(t):
        g=G
        for t0,q,k in closed:
            if abs(t-t0)<.1: g=g*(1-k)+q*k
        return g.astype(np.float32)
    layers=[]
    for p,dx,dy,per,ph in c['人']:
        z=np.zeros((T,W),np.uint8); cv2.fillPoly(z,[np.array(p)],255)
        a=((d>c.get('阈',16))&(z>0)).astype(np.uint8); a=cv2.morphologyEx(a,cv2.MORPH_CLOSE,np.ones((9,9)))
        cs,_=cv2.findContours(a,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); a[:]=0
        cv2.drawContours(a,[k for k in cs if cv2.contourArea(k)>250],-1,1,-1); a=cv2.dilate(a,np.ones((5,5)))
        ys=np.where(a.any(1))[0]; assert len(ys),(n,'没抠到人',p[0])
        layers.append((cv2.GaussianBlur(a.astype(np.float32),(0,0),1.5),ys[0],ys[-1],dx,dy,per,ph))
    fz=np.zeros((T,W),np.uint8)
    for p in c.get('挡',[]): cv2.fillPoly(fz,[np.array(p)],255)
    fz=cv2.GaussianBlur(fz.astype(np.float32)/255,(0,0),4)
    x0,y0,x1,y1=c['锚']; win=cv2.createHanningWindow((x1-x0,y1-y0),cv2.CV_32F); gb=gray(B); yy,xx=np.mgrid[0:T,0:W].astype(np.float32); s=[]
    for i in range(len(v)): s.append(cv2.phaseCorrelate(gb[y0:y1,x0:x1],gray(v[i])[y0:y1,x0:x1],win)[0])
    s=np.array(s); k=np.ones(5)/5; s=np.stack([np.convolve(np.pad(s[:,j],2,'edge'),k,'valid') for j in (0,1)],1)
    print(n,'船晃最多',np.abs(s).max(0).round(2),'像素'); assert np.abs(s).max()<25
    for i in range(len(v)):
        f=v[i].astype(np.float32); m=np.float32([[1,0,s[i,0]],[0,1,s[i,1]]]); b=cv2.warpAffine(B,m,(W,T),borderMode=cv2.BORDER_REPLICATE)
        diff=cv2.GaussianBlur(np.abs(f-b).max(2),(0,0),2); near=(cv2.warpAffine(zone,m,(W,T))>0)&(diff<30)
        light=np.clip(f[near].mean(0)/np.maximum(b[near].mean(0),1),.8,1.25)   # 火光一明一暗，人跟着变
        front=np.clip((diff-26)/20,0,1)*fz                                 # 只有这几块会有手、火苗、热气经过，露出原片
        if '发' in c:                                                        # 深色头发：要"比底图明显变黑"才算，只看黑不黑会把深木板也认成头发
            dk=f.max(2)<c['发']; h=(dk&(b.max(2)-f.max(2)>12)).astype(np.uint8); h=cv2.morphologyEx(h,cv2.MORPH_OPEN,np.ones((3,3)))
            h=cv2.morphologyEx(h,cv2.MORPH_CLOSE,np.ones((13,13)))&dk.astype(np.uint8); h=cv2.morphologyEx(h,cv2.MORPH_CLOSE,np.ones((3,3)))
            nb,lb,st,_=cv2.connectedComponentsWithStats(h); h=np.isin(lb,[k for k in range(1,nb) if st[k,4]>120]).astype(np.uint8)
            front=np.maximum(front,cv2.GaussianBlur(h.astype(np.float32),(0,0),.8)*fz)
        for a,top,bot,dx,dy,per,ph in layers:
            w=np.clip((bot-yy)/(bot-top),0,1)**1.5; q=np.sin(2*np.pi*(i/24/per+ph))
            mx=xx-s[i,0]-dx*q*w; my=yy-s[i,1]-dy*q*w; mx,my=mx.astype(np.float32),my.astype(np.float32)
            g=cv2.remap(eyes(i/24),mx,my,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE); al=(cv2.remap(a,mx,my,cv2.INTER_LINEAR)*(1-front))[...,None]
            f=f*(1-al)+np.clip(g*light,0,255)*al
        v[i]=np.clip(f+.5,0,255).astype(np.uint8)
    subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{T}','-r','24','-i','-','-i',src,'-map','0:v','-map','1:a','-c:v','libx264','-crf','14','-pix_fmt','yuv420p','-c:a','copy',f'{H}/video/{n}修.mp4'],input=v.tobytes(),check=True)
for n in sys.argv[1:]: one(n)
