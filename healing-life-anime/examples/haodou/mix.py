# 给出好的镜头换上我们的录音、垫环境声。用法: python 好豆/mix.py 01 05 … → 好豆/out/成声/NN.mp4（原片不动）
# 单子一镜一行：剪几秒、原声留多大(dB)、原声里要静掉的时段(模型自己说的话)、录音(文件,从几秒,到几秒,放在几秒,方位)、环境声{种类:dB}、点声(种类,几秒,dB)
import numpy as np, subprocess, sys, os
from scipy import signal as S
H=os.path.dirname(os.path.abspath(__file__)); SR=48000
SHOTS={
 '01':dict(d=4.0,orig=8,mute=[],voice=[],amb={'水':-37,'虫':-49,'风':-38},hit=[('锣鼓',.15,-36),('锣鼓',2.05,-37),('落水',2.05,-33)]),
 '09':dict(d=4.0,orig=12,mute=[],voice=[],amb={'水':-42,'蛙':-45,'虫':-52},hit=[('阵风',.3,-42)]),
 '05':dict(d=3.5,orig=0,mute=[(.55,2.62)],voice=[('05_1',0,1.0,.6,-.2),('05_1',1.55,2.82,1.5,-.2)],amb={'水':-38,'虫':-49},hit=[('拍胸',.68,-24)]),
 '24':dict(d=6.0,orig=0,mute=[(0,1.72),(3.72,3.98),(4.93,5.68)],voice=[('24_1',0,.6,.03,-.2),('24_1',1.28,2.32,.7,-.2),('24_2',0,.32,3.78,.2),('24_2',.78,1.44,5.0,.2)],amb={'水':-40,'虫':-49},hit=[('烛火',3.0,-38)]),
}
def rd(p,ch=2):
    o=subprocess.run(['ffmpeg','-v','error','-i',p,'-f','f32le','-ac',str(ch),'-ar',str(SR),'-'],capture_output=True,check=True).stdout
    return np.frombuffer(o,np.float32).reshape(-1,ch).astype(float)
db=lambda g:10**(g/20); rms=lambda x:np.sqrt((x**2).mean())+1e-9
bp=lambda x,a,b:S.sosfilt(S.butter(2,[a,b],'band',fs=SR,output='sos'),x,axis=0)
def put(b,x,at,p=0):
    i=int(at*SR); x=x[:max(0,len(b)-i)]; b[i:i+len(x)]+=x[:,None]*np.array([np.sqrt((1-p)/2),np.sqrt((1+p)/2)])
def amb(kind,N,rng):
    t=np.arange(N)/SR; D=N/SR; u=rng.uniform; b=np.zeros((N,2)); wn=lambda n=2:rng.normal(size=(N,n))
    if kind=='水':
        b=bp(wn(),200,1400)*(.4+.6*np.maximum(0,np.sin(2*np.pi*.4*t+u(0,6)))**3)[:,None]*.25
        for a in np.arange(.1,D-.2,.2):
            k=np.arange(int(.09*SR))/SR; put(b,np.sin(2*np.pi*u(350,900)*k*(1+4*k))*np.exp(-k/u(.012,.03))*np.minimum(k/.003,1)*u(.03,.2),a+u(0,.14),u(-.8,.8))
    if kind=='风': b=bp(wn(),250,2600)*(.25+np.exp(-((t-D*.35)/(D*.22))**2))[:,None]
    if kind=='虫':   # 三只虫，一短一长地叫，不是连成一片的电流声
        for f,per,p in ((4300,.62,-.6),(4750,.81,.5),(3900,1.13,.1)):
            for a in np.arange(u(0,per),D,per):
                k=np.arange(int(.26*SR))/SR; put(b,np.sin(2*np.pi*f*k)*np.maximum(0,np.sin(2*np.pi*24*k))**2*np.sin(np.pi*k/.26)*u(.5,1),a+u(-.05,.05),p)
    if kind=='蛙':
        for a in np.arange(u(.1,.5),D-.2,.95):
            f=u(190,260); p=u(-.8,.8)
            for j in range(2):
                k=np.arange(int(.17*SR))/SR; x=S.sawtooth(2*np.pi*f*k)*(.5+.5*np.sin(2*np.pi*38*k))*np.sin(np.pi*k/.17); put(b,bp(x,350,1800),a+j*.24,p)
    if kind=='鸟':   # 两三只小鸟，隔一会儿叫一小串，音往上挑
        for f,per,p in ((3100,2.3,-.7),(3900,3.1,.6),(2600,4.3,.2)):
            for a in np.arange(u(0,per),D-1,per):
                a=max(0,a+u(-.4,.4)); g=u(.4,1)
                for j in range(int(u(2,5))):
                    k=np.arange(int(.11*SR))/SR; put(b,np.sin(2*np.pi*(f*k+u(1500,4500)*k**2)+1.5*np.sin(2*np.pi*30*k))*np.sin(np.pi*k/.11)**2*g,a+j*u(.13,.18),p)
    return np.tanh(b/(4*rms(b)))
def hit(kind,rng):
    if kind=='落水': return rd(f'{H}/../art/sfx/splash.mp3',1)[:int(.8*SR),0]
    k=np.arange(int(1.8*SR))/SR
    if kind=='拍胸': k=k[:int(.25*SR)]; return np.sin(2*np.pi*(95*k-60*k**2))*np.exp(-k/.05)+.25*S.sosfilt(S.butter(2,900,fs=SR,output='sos'),rng.normal(size=len(k)))*np.exp(-k/.012)
    if kind=='烛火': k=k[:int(.5*SR)]; return bp(rng.normal(size=len(k)),150,1500)*np.sin(np.pi*k/.5)**2*(1+.6*np.sin(2*np.pi*17*k))
    if kind=='阵风': return bp(rng.normal(size=len(k)),250,2200)*np.sin(np.pi*k/1.8)**2
    if kind=='锣鼓': # 隔着河听的：只剩低频，带余音
        x=np.zeros(len(k))
        for a,g in ((0,1),(.3,.6),(.45,.6),(.6,1)):
            q=k[:len(k)-int(a*SR)]; x[int(a*SR):]+=g*(np.sin(2*np.pi*120*q)*np.exp(-q/.09)+.25*sum(np.sin(2*np.pi*f*q) for f in (410,547,683))*np.exp(-q/.35))
        return S.sosfilt(S.butter(2,700,fs=SR,output='sos'),x)
def mix(n):
    s=SHOTS[n]; N=int(s['d']*SR); t=np.arange(N)/SR; rng=np.random.default_rng(int(n)); src=next(p for p in (f'{H}/video/{n}修.mp4',f'{H}/video/{n}.mp4') if os.path.exists(p))
    o=rd(src); o=np.vstack([o,np.zeros((max(0,N-len(o)),2))])[:N]*db(s['orig'])
    for a,b in s['mute']: o*=np.interp(t,[a-.03,a,b,b+.03],[1,0,0,1])[:,None]
    v=np.zeros((N,2)); e=np.zeros((N,2))
    for f,a,b,at,p in s['voice']:
        x=rd(f'{H}/sound/选用/{f}.wav',1)[int(a*SR):int(b*SR),0]; q=int(.01*SR); x[:q]*=np.linspace(0,1,q); x[-q:]*=np.linspace(1,0,q); put(v,x,at,p)
    for k,g in s['amb'].items(): x=amb(k,N,rng); e+=x/rms(x)*db(g)
    for k,at,g in s['hit']: x=hit(k,rng); put(e,x/rms(x)*db(g),at)
    if s['voice']:
        m=abs(v).max(1)>.02; print(n,'人声比底声高',round(20*np.log10(rms(v[m])/rms(e[m])),1),'dB'); assert rms(v[m])>rms(e[m])*db(8),'底声盖住人声'
    x=(o+v+e)*np.interp(t,[0,.12,s['d']-.2,s['d']],[0,1,1,0])[:,None]; assert np.isfinite(x).all()
    os.makedirs(f'{H}/out/成声',exist_ok=True)
    raw=['-f','f32le','-ar',str(SR),'-ac','2','-i','-']; pcm=x.astype('<f4').tobytes()
    r=subprocess.run(['ffmpeg','-hide_banner',*raw,'-af','ebur128','-f','null','-'],input=pcm,capture_output=True).stderr.decode()
    g=(-16 if s['voice'] else -25)-float(r.split('I:')[-1].split()[0])   # 说话的镜头 -16，光有风水虫的轻一截
    subprocess.run(['ffmpeg','-v','error','-y','-i',src,*raw,'-map','0:v','-map','1:a','-t',str(s['d']),'-c:v','libx264','-crf','14','-pix_fmt','yuv420p','-af',f'volume={g}dB,alimiter=limit=0.63:level=0:attack=3:release=80','-c:a','aac','-b:a','192k',f'{H}/out/成声/{n}.mp4'],input=pcm,check=True)
if __name__=="__main__":
    for n in sys.argv[1:]: mix(n)
