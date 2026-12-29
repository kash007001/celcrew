# 整片合成。用法: python 好豆/film.py 输出名 [镜号 …]   不写镜号=剪辑表里全部。片源优先用 NN修.mp4，原片不动
# 剪辑表里的时间都是原片时间。a/b 剪哪一段；裁(宽,高,左,上)；orig 原声 dB；压[(从,到[,dB])] 不写 dB=静掉；voice(录音,从,到,放在几秒,方位)；hit(点声,几秒,dB)
import numpy as np, subprocess, sys, os
from mix import rd, db, rms, amb, hit, put, SR, H
傍晚={'水':-41,'风':-46,'虫':-54}; 夜={'水':-41,'蛙':-50,'虫':-53}; 戏={'水':-44,'虫':-56}; 吃豆={'水':-50,'虫':-56}; 清早={'水':-43,'鸟':-44}
CUT={
 '01':dict(a=0,b=4,orig=4,压=[(1.1,3.6,-12)],voice=[('01_1',0,2.35,1.2,-.2)],amb=傍晚),
 '02':dict(a=.5,b=4,orig=0,压=[(1.05,1.75),(2.25,3.95)],voice=[('02_1',0,.7,.75,0),('02_1',.78,2.33,2.15,0)],amb=傍晚),
 '03':dict(a=0,b=5,orig=-8,压=[(.1,.72),(.92,1.75)],voice=[('03_1',0,.4,.18,.1),('03_1',.65,1.45,1.05,.1)],amb=傍晚),
 '04':dict(a=1.2,b=3.8,orig=2,压=[(1.25,3.8,-10)],voice=[('04_1',0,2.36,1.32,-.3)],amb=傍晚),
 '05':dict(a=0,b=3.5,orig=0,压=[(.55,2.62)],voice=[('05_1',0,1.0,.6,-.2),('05_1',1.55,2.82,1.5,-.2)],hit=[('拍胸',.68,-26)],amb=傍晚),
 '06':dict(a=1.0,b=2.5,裁=(1204,677,76,22),orig=-12,amb=傍晚),
 '07':dict(a=0,b=5,orig=-4,amb=傍晚),
 '08':dict(a=0,b=3.5,orig=4,amb=夜),
 '09':dict(a=0,b=4,orig=3,hit=[('阵风',.3,-42)],amb=夜),
 '10':dict(a=.3,b=3,orig=5,amb=夜),
 '11':dict(a=0,b=3.3,orig=-6,压=[(.92,3.35)],voice=[('11_1',0,.65,.93,.1),('11_1',.98,1.85,1.85,.1)],amb=夜),
 '12':dict(a=0,b=3.5,orig=4,hit=[('锣鼓',.4,-40),('锣鼓',2.2,-36)],amb=夜),
 '13':dict(a=0,b=3.3,orig=-8,amb=戏),
 '14':dict(a=0,b=3.8,orig=2,压=[(0,.75,-18)],hit=[('锣鼓',.8,-42),('锣鼓',2.4,-42)],amb=戏),
 '15':dict(a=0,b=3.5,orig=4,压=[(.2,3.4,-10)],voice=[('15_1',0,1.6,.3,.3),('15_2',0,.95,2.3,.3)],amb=夜),
 '17':dict(a=0,b=5,orig=0,压=[(1.88,3.42),(3.5,4.75)],voice=[('17_1',0,1.72,1.85,0),('17_1',1.78,3.1,3.6,0)],amb=夜),
 '18':dict(a=.2,b=2.1,orig=2,amb=夜),
 '16':dict(a=.4,b=3.6,orig=-8,压=[(.6,3.4,-14)],voice=[('16_1',0,2.6,.7,.1)],amb=夜),
 '19':dict(a=.6,b=3.0,orig=-4,amb=吃豆),
 '20':dict(a=0,b=3.75,orig=3,amb=吃豆),
 '21':dict(a=0,b=6.79,orig=-10,压=[(5.3,6.6,-4)],amb=吃豆),
 '22':dict(a=0,b=3.5,orig=2,压=[(.7,3.1,-10)],voice=[('22_1',0,2.15,.8,0)],amb=吃豆),
 '23':dict(a=0,b=4,orig=2,amb=夜),
 '24':dict(a=0,b=6,orig=0,压=[(0,1.72),(3.72,3.98),(4.93,5.68)],voice=[('24_1',0,.6,.03,-.2),('24_1',1.28,2.32,.7,-.2),('24_2',0,.32,3.78,.2),('24_2',.78,1.44,5.0,.2)],hit=[('烛火',3.0,-38)],amb=夜),
 '25':dict(a=0,b=6,orig=0,压=[(.34,1.62),(1.68,2.9),(3.05,3.98),(4.05,5.05)],voice=[('25_1',0,1.45,.38,.2),('25_1',1.5,2.78,1.85,.2),('25_2',0,.65,3.2,-.2),('25_2',.78,1.84,4.15,-.2)],amb=清早),
 '26':dict(a=.3,b=3.8,orig=2,压=[(.85,3.6,-10)],voice=[('26_1',0,2.5,.95,0)],amb=清早),
 '27':dict(a=0,b=4,orig=0,压=[(2.5,4.1)],amb=清早),
}
def env(t,seg,ramp):   # seg=[(从,到,dB)]，段和段之间用 ramp 秒滑过去
    xp,fp=[],[]
    for a,b,g in seg: xp+=[a+ramp/2,b-ramp/2]; fp+=[g,g]
    return db(np.interp(t,xp,fp))
def film(name,ns):
    src=lambda n: next(p for p in (f'{H}/video/{n}修.mp4',f'{H}/video/{n}.mp4') if os.path.exists(p))
    T0,at={},0
    for n in ns: T0[n]=at; at+=round((CUT[n]['b']-CUT[n]['a'])*24)/24
    D=at; N=int(D*SR); t=np.arange(N)/SR; o=np.zeros((N,2)); v=np.zeros((N,2)); e=np.zeros((N,2)); rng=np.random.default_rng(7)
    for n in ns:
        s=CUT[n]; d=round((s['b']-s['a'])*24)/24; x=rd(src(n)); i=int(s['a']*SR); k=int(d*SR); x=np.vstack([x,np.zeros((i+k,2))])[i:i+k]*db(s['orig']); u=np.arange(k)/SR+s['a']
        for m in s.get('压',[]): x*=np.interp(u,[m[0]-.03,m[0],m[1],m[1]+.03],[1]+[db(m[2]) if len(m)>2 else 0]*2+[1])[:,None]
        x*=np.interp(u-s['a'],[0,.06,d-.06,d],[0,1,1,0])[:,None]; j=int(T0[n]*SR); x=x[:N-j]; o[j:j+len(x)]+=x
        for f,a,b,p,pan in s.get('voice',[]):
            y=rd(f'{H}/sound/选用/{f}.wav',1)[int(a*SR):int(b*SR),0]; q=int(.01*SR); y=y*db(-19)/rms(y[abs(y)>.02]); y[:q]*=np.linspace(0,1,q); y[-q:]*=np.linspace(1,0,q)
            assert s['a']<=p and p+b-a<=s['b']+.05,(n,f,'录音超出这一镜'); put(v,y,T0[n]+p-s['a'],pan)
        for kind,p,g in s.get('hit',[]): y=hit(kind,rng); put(e,y/rms(y)*db(g),T0[n]+p-s['a'])
    for kind in {k for n in ns for k in CUT[n]['amb']}:   # 环境声整片一条，切镜处不断
        y=amb(kind,N,rng); e+=y/rms(y)*env(t,[(T0[n],T0[n]+CUT[n]['b']-CUT[n]['a'],CUT[n]['amb'].get(kind,-90)) for n in ns],.4)[:,None]
    say=np.convolve(abs(v).max(1)[::480]>.01,np.ones(35),'same')>0; duck=np.convolve(np.pad(say.astype(float),12,'edge'),np.ones(25)/25,'valid')[:len(say)]
    duck=np.interp(t,np.arange(len(duck))*480/SR,duck)
    m=rd(f'{H}/music/paper-boat-sketch_dc8f32da.wav')
    if '21' in T0 and N>len(m):   # 曲子比片子短：在吃豆那段没音乐的地方倒回去一点再接，让结尾正好落在片尾，中间不留空
        c=int((T0['21']+3.5)*SR); m=np.vstack([m[:c],m[c-(N-len(m)):]]); assert len(m)==N
    m=m[:N]; m=np.vstack([m,np.zeros((N-len(m),2))])*db(-9)*(db(-11*duck))[:,None]
    if '21' in T0: a=T0['21']; m*=np.interp(t,[a-1,a+.5,a+6.5,a+8],[1,0,0,1])[:,None]   # 吃豆那段不要音乐
    盖住=[]
    for n in ns:
        w=[(T0[n]+p-CUT[n]['a'],T0[n]+p-CUT[n]['a']+b-a) for _,a,b,p,_ in CUT[n].get('voice',[])]
        if w:
            z=np.zeros(N,bool)
            for a,b in w: z[int(a*SR):int(b*SR)]=1
            r=20*np.log10(rms(v[z])/rms((o+e+m)[z])); print(n,'人声比底声高',round(r,1),'dB'); 盖住=盖住+[n] if r<=8 else 盖住
    assert not 盖住,('底声盖住人声',盖住)
    x=(o+v+e+m)*np.interp(t,[0,.3,D-1.2,D],[0,1,1,0])[:,None]; assert np.isfinite(x).all()
    raw=['-f','f32le','-ar',str(SR),'-ac','2','-i','-']; pcm=x.astype('<f4').tobytes()
    r=subprocess.run(['ffmpeg','-hide_banner',*raw,'-af','ebur128','-f','null','-'],input=pcm,capture_output=True).stderr.decode(); g=-14-float(r.split('I:')[-1].split()[0])
    fc=''.join(f"[{i+1}:v]trim={CUT[n]['a']}:{CUT[n]['b']+.1},setpts=PTS-STARTPTS,fps=24,trim=end_frame={round((CUT[n]['b']-CUT[n]['a'])*24)},{'crop=%d:%d:%d:%d,'%CUT[n]['裁'] if '裁' in CUT[n] else ''}scale=1280:720:flags=lanczos,setsar=1[v{i}];" for i,n in enumerate(ns))
    fc+=''.join(f'[v{i}]' for i in range(len(ns)))+f"concat=n={len(ns)}:v=1,fade=t=out:st={D-.8}:d=0.8[v]"
    subprocess.run(['ffmpeg','-v','error','-y',*raw,*sum((['-i',src(n)] for n in ns),[]),'-filter_complex',fc,'-map','[v]','-map','0:a','-c:v','libx264','-crf','16','-preset','medium','-pix_fmt','yuv420p','-movflags','+faststart','-af',f'volume={g}dB,alimiter=limit=0.7:level=0:attack=3:release=80','-c:a','aac','-b:a','256k','-t',str(D),f'{H}/out/{name}.mp4'],input=pcm,check=True)
    print(name,round(D,2),'秒',{n:round(T0[n],2) for n in ns})
if __name__=='__main__': film(sys.argv[1],sys.argv[2:] or list(CUT))
