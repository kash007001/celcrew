# 第20镜：吹火以后炉口外凭空多出两根柴。镜头不动，用第 0.5 秒干净的炉口和船板盖回去，火苗不碰。→ 好豆/video/20柴.mp4
import subprocess, os, numpy as np
from PIL import Image, ImageDraw, ImageFilter
H=os.path.dirname(os.path.abspath(__file__)); W,T=1280,720; src=f'{H}/video/20.mp4'
v=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',src,'-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True).stdout,np.uint8).reshape(-1,T,W,3).copy()
im=Image.new('L',(W,T)); ImageDraw.Draw(im).polygon([(400+x/1.5,540+y/1.5) for x,y in ((163,113),(176,97),(236,97),(262,112),(312,142),(312,172),(256,214),(200,214),(163,150))],fill=255)
box=np.asarray(im)>0; m=np.asarray(im.filter(ImageFilter.GaussianBlur(3)),float)[...,None]/255
big=np.asarray(im.filter(ImageFilter.MaxFilter(25)))>0; ring=big&~box; ring[:612]=False   # 只看船板那一圈，按它的明暗调补丁
clean=v[12].astype(float)
for i in range(13,len(v)):
    g=v[i][ring].mean(0)/clean[ring].mean(0); assert (abs(g-1)<.35).all(),(i,g)
    v[i]=(v[i]*(1-m)+np.clip(clean*g,0,255)*m+.5).astype(np.uint8)
subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{T}','-r','24','-i','-','-i',src,'-map','0:v','-map','1:a','-c:v','libx264','-crf','14','-pix_fmt','yuv420p','-c:a','copy',f'{H}/video/20柴.mp4'],input=v.tobytes(),check=True)
