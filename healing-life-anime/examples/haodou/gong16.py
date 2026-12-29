# 第 16 镜：把夜里撑船的老人改成六一公公。褂子逐帧染砖红、袖口染米色；大白胡子从免费改造图里抠出来，跟着脸走。
# 用法：python -B 好豆/gong16.py → 好豆/video/16修.mp4
import os, glob, subprocess, cv2, numpy as np
H=os.path.dirname(os.path.abspath(__file__)); W,T=1280,720; SRC=f'{H}/video/16.mp4'
v=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',SRC,'-f','rawvideo','-pix_fmt','bgr24','-'],capture_output=True,check=True).stdout,np.uint8).reshape(-1,T,W,3)
g01=lambda f:cv2.cvtColor(f.astype(np.uint8),cv2.COLOR_BGR2GRAY).astype(np.float32)/255
lab=lambda f:cv2.cvtColor(f.astype(np.float32)/255,cv2.COLOR_BGR2LAB)
B=cv2.imread(f'{H}/补人/底_16.png'); G=cv2.resize(cv2.imread(glob.glob(f'{H}/补人/16/*_1.jpg')[0]),(W,T),interpolation=cv2.INTER_AREA)
out=np.full((T,W),255,np.uint8); out[195:600,600:900]=0
M=np.eye(2,3,dtype=np.float32); _,M=cv2.findTransformECC(g01(B),g01(G),M,cv2.MOTION_AFFINE,(3,80,1e-6),out,5)
G=cv2.warpAffine(G,M,(W,T),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
# 胡子：脸下半圈里又白又不带颜色的一大片，加外圈描边；嘴不抠，留原片会动的嘴
L=lab(G); z=np.zeros((T,W),np.uint8); cv2.fillPoly(z,[np.array([(697,312),(776,312),(778,335),(766,358),(742,378),(712,362),(698,340)])],1)
w=((L[...,0]>66)&(np.hypot(L[...,1],L[...,2])<13)).astype(np.uint8)*z; n,lb,st,_=cv2.connectedComponentsWithStats(w); w=(lb==1+st[1:,4].argmax()).astype(np.uint8)
w=cv2.morphologyEx(w,cv2.MORPH_CLOSE,np.ones((3,3))); al=cv2.GaussianBlur(cv2.dilate(w,np.ones((3,3))).astype(np.float32),(0,0),.7)
def face(i,j,m):                                                  # 只看眉眼鼻，嘴和胡子会变，不参加
    k=np.zeros((T,W),np.uint8); k[262:318,694:776]=255
    return cv2.findTransformECC(g01(v[i]),g01(v[j]),m,cv2.MOTION_EUCLIDEAN,(3,60,1e-5),k,3)[1]
k0=int(np.argmin([np.abs(x.astype(int)-B).mean() for x in v])); Ms={k0:np.eye(2,3,dtype=np.float32)}
for r in (range(k0+1,len(v)),range(k0-1,-1,-1)):
    m=Ms[k0].copy()
    for i in r: m=face(k0,i,m.copy()); Ms[i]=m.copy()
PL=lab(cv2.medianBlur(np.median(v[:8],0).astype(np.uint8),5)); HEM=lambda i:int(np.interp(i,[0,24,48,96],[467,473,473,472]))      # 开头几帧袖子还没落下来，正好当石岸的底
def coat(f,i):                                                    # 褂子蓝得明显、袖口偏灰；石头也是灰蓝，靠"和石岸底图一样不一样"分开
    q=lab(cv2.medianBlur(f,5)); l,a,b=q[...,0],q[...,1],q[...,2]; box=np.zeros((T,W),bool); box[318:HEM(i),640:828]=1
    yy,xx=np.mgrid[0:T,0:W]; same=(np.abs(q-PL).max(2)<7)&(xx>785)&(yy>412)&(i>12)
    m=((a>-6)&(a<8)&(b<-3)&(l>15)&(l<68)&~((l<34)&(b>-10)&(yy>444))&~((xx<662)&(yy>440))&~((i<30)&(xx>785)&(yy>416))&box&~same)
    m&=~((xx>806)&(a<-2.8)); m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3))); n,lb,st,_=cv2.connectedComponentsWithStats(m)
    m=np.isin(lb,[k for k in range(1,n) if st[k,4]>45]).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,5)))
    c=((cv2.GaussianBlur(b,(0,0),1.3)>-9.2)&(l>38)&(m>0)&~((xx>728)&(xx<772)&(yy<405))).astype(np.uint8); c=cv2.morphologyEx(cv2.morphologyEx(c,cv2.MORPH_OPEN,np.ones((5,5))),cv2.MORPH_CLOSE,np.ones((9,9)))
    return cv2.GaussianBlur(m.astype(np.float32),(0,0),.7), cv2.GaussianBlur(c.astype(np.float32),(0,0),1)
res=[]
for i,f in enumerate(v):
    m,c=coat(f,i); q=lab(f); l=q[...,0]
    red=np.dstack([l*1.02,np.interp(l,[8,28,42],[6,32,42]),np.interp(l,[8,28,42],[4,22,31])]); bei=np.dstack([l*1.15,np.full_like(l,3),np.full_like(l,17)])
    q2=red*(1-c[...,None])+bei*c[...,None]; r=cv2.cvtColor(q2.astype(np.float32),cv2.COLOR_LAB2BGR)*255
    f2=f*(1-m[...,None])+np.clip(r,0,255)*m[...,None]
    bg=cv2.warpAffine(G,Ms[i],(W,T),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE); ba=cv2.warpAffine(al,Ms[i],(W,T))[...,None]
    res.append(np.clip(f2*(1-ba)+bg*ba+.5,0,255).astype(np.uint8))
sh=np.array([Ms[i][:,2] for i in range(len(v))]); print('脸每帧最多挪',np.abs(np.diff(sh,axis=0)).max().round(2))
subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{T}','-r','24','-i','-','-i',SRC,'-map','0:v','-map','1:a','-c:v','libx264','-crf','14','-pix_fmt','yuv420p','-c:a','copy',f'{H}/video/16修.mp4'],input=np.array(res).tobytes(),check=True)
