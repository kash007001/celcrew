#!/usr/bin/env python3
"""隐藏水印：肉眼看不见，机器能读出是谁的片。要有 numpy、cv2、ffmpeg。
  shuiyin.py 加 进.mp4 出.mp4 --字 mystudio [--高 1080]   放大、加水印、写进文件信息，声音原样
  shuiyin.py 查 片.mp4 --字 mystudio                    读出藏的字，并报把握有多大；没有就退 1
  shuiyin.py 自检                                           假片走一遍：加了能读，没加不误报
原理：每一位铺成满屏的随机小格，亮度只动 1 级左右，只加在花的地方，每帧同一份；查的时候把很多帧叠起来，画面互相抵消，花纹留下。
shortcut: 旋转、翻拍屏幕、左右翻转、大裁剪认不出；真要防这些再上 VideoSeal（要显卡）。"""
import cv2, numpy as np, subprocess, sys, json, zlib, os, tempfile, itertools
W, H, G = 640, 360, 4                 # 统一缩到这个尺寸再查；一格 4 像素，压缩不容易抹掉
N = (W//G)*(H//G)
FF = ['ffmpeg', '-v', 'error', '-y']

def bits(s): b = s.encode(); return np.unpackbits(np.frombuffer(b+zlib.crc32(b).to_bytes(4, 'big'), np.uint8))*2.-1
def chips(n):                         # 每格归哪一位、正还是负。只跟字数有关，所以不知道内容也能读
    r = np.random.default_rng(20261229); return r.permutation(N) % n, r.choice([-1., 1.], N)
def sheet(s): o, c = chips(len(bits(s))); return np.kron((bits(s)[o]*c).reshape(H//G, W//G), np.ones((G, G))).astype(np.float32)
def probe(f):
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration', '-of', 'json', f], capture_output=True, check=True).stdout)
    s = j['streams'][0]; return s['width'], s['height'], s['r_frame_rate'], float(j['format']['duration'])

def add(src, dst, word, high=1080):
    assert os.path.abspath(src) != os.path.abspath(dst), '不能盖掉原片'
    w0, h0, fps, _ = probe(src); h = high; w = round(w0*h/h0/2)*2
    pat = cv2.GaussianBlur(cv2.resize(sheet(word), (w, h), interpolation=cv2.INTER_LINEAR), (0, 0), h/H*1.3); size = w*h*3//2; done = 0   # 格子边磨软，不然放大看像马赛克
    a = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-vf', f'scale={w}:{h}:flags=lanczos,setsar=1', '-pix_fmt', 'yuv420p', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    b = subprocess.Popen(FF+['-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{w}x{h}', '-r', fps, '-i', '-', '-i', src, '-map', '0:v', '-map', '1:a?', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p',
         '-c:a', 'copy', '-metadata', f'copyright={word}', '-metadata', f'comment={word}', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
    while len(buf := a.stdout.read(size)) == size:
        f = np.frombuffer(buf, np.uint8).copy(); y = f[:w*h].reshape(h, w); g = cv2.resize(y, (w//4, h//4), interpolation=cv2.INTER_AREA).astype(np.float32)
        busy = cv2.resize(cv2.blur(abs(g-cv2.blur(g, (9, 9))), (9, 9)), (w, h))   # 只加在草、瓦、石头这种花的地方；天空、白墙一点不加，加了就看得见
        y[:] = np.clip(np.rint(y+pat*np.clip(busy*.3-.4, 0, 1.6)), 0, 255); b.stdin.write(f.tobytes()); done += 1
    b.stdin.close(); assert a.wait() == 0 and b.wait() == 0 and done, 'ffmpeg 出错'
    print(f'加好 {done} 帧 {w}×{h} → {dst}')

def inner(f):                         # 别人搬去竖屏会加黑边，先找出中间真正有画面的那块
    v = cv2.VideoCapture(f); n = int(v.get(7)); m = 0
    for i in np.linspace(0, max(n-2, 0), 20): v.set(1, int(i)); ok, g = v.read(); m = np.maximum(m, g.max(2)) if ok else m
    y, x = np.where((m > 40).mean(1) > .2)[0], np.where((m > 40).mean(0) > .2)[0]
    return f'crop={x[-1]-x[0]+1}:{y[-1]-y[0]+1}:{x[0]}:{y[0]}:exact=1,' if len(y) and len(x) else ''
def stack(f, most=900):               # 全片匀着抽最多 900 帧，减掉模糊底，叠成一张
    *_, fps, d = probe(f); r = eval_fps(fps); step = max(1, int(d*r/most)); acc = np.zeros((H, W), np.float32); n = 0
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', f, '-vf', f"select='not(mod(n,{step}))',{inner(f)}scale={W}:{H}:flags=area,format=gray", '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    while len(buf := p.stdout.read(W*H)) == W*H:
        g = np.frombuffer(buf, np.uint8).reshape(H, W).astype(np.float32); acc += np.clip(g-cv2.blur(g, (13, 13)), -4, 4); n += 1
    assert p.wait() == 0 and n, '读不了这条片'; return acc/n
def eval_fps(s): a, b = s.split('/'); return int(a)/int(b)

def read(R, k):                       # k 个字母。校验码对上才算读出来；水印很轻会读错几位，就把最没把握的 32 位里翻 1～4 位再对校验码（碰巧对上约十万分之一）
    n = k*8+32; o, c = chips(n)
    for r in (R/(cv2.blur(abs(R), (25, 25))+.05), R):
        s = np.bincount(o, r.reshape(H//G, G, W//G, G).mean((1, 3)).ravel()*c, n); base = int(''.join('01'[int(x > 0)] for x in s), 2); weak = [1 << (n-1-int(i)) for i in np.argsort(abs(s))[:32]]
        for m in range(5):
            for f in itertools.combinations(weak, m):
                b = (base ^ sum(f)).to_bytes(n//8, 'big')
                if zlib.crc32(b[:k]).to_bytes(4, 'big') == b[k:] and b[:k].isascii(): return b[:k].decode()
def peak(R, word):                    # 被裁过、缩放过也找：试一串大小，每个大小一次把所有位置都比完
    p = sheet(word); p -= cv2.blur(p, (13, 13)); best = (0, 1, 0, 0)
    for s in np.arange(.7, 1.0301, .0025):
        w, h = round(W*s), round(H*s); q = cv2.resize(R, (w, h)); q = q/(cv2.blur(abs(q), (25, 25))+.05); z = np.zeros((512, 1024), np.float32); z[:h, :w] = q; t = np.zeros_like(z); t[:H, :W] = p
        c = np.fft.irfft2(np.fft.rfft2(z)*np.conj(np.fft.rfft2(t))); m = c.max()/c.std()
        if m > best[0]: i = np.unravel_index(c.argmax(), c.shape); best = (m, s, *(int(a) for a in i))
    return best
def check(f, word, show=True):
    R = stack(f); got = read(R, len(word.encode())); m, s, *_ = peak(R, word); yes = got == word or m > 12   # 实测 12 条没水印的片最高 7.3；有水印的整片 34～44，竖屏 15 秒 16.7，只剪 5 秒 13
    if show: print(f"{'有水印' if yes else '没查到水印'}：{'直接读出 '+got if got else '没直接读出字'}；花纹对得上的程度 {m:.1f}（12 以上算有）" + (f'，片子被缩放或裁过（{s:.2f}）' if yes and not got else ''))
    return got, m, yes

def selftest():
    d = tempfile.mkdtemp(); a, b, c = (f'{d}/{x}.mp4' for x in 'abc'); word = 'mystudio123'
    subprocess.run(FF+['-f', 'lavfi', '-i', 'mandelbrot=s=1280x720:r=24', '-f', 'lavfi', '-i', 'sine', '-t', '15', '-vf', 'noise=alls=60:allf=t,gblur=2', '-pix_fmt', 'yuv420p', '-c:a', 'aac', a], check=True)
    add(a, b, word, 720); subprocess.run(FF+['-i', b, '-vf', 'scale=960:540', '-crf', '28', '-an', c], check=True)
    assert not check(a, word)[2], '没加水印的片误报了'; assert check(c, word)[0] == word, '压过一遍就读不出来了'; print('自检通过')

if __name__ == '__main__':
    A = sys.argv[1:]; o = {k: A[A.index(k)+1] for k in ('--字', '--高') if k in A}; w = o.get('--字')
    if A[:1] in (['加'], ['查']) and not (w and w.isascii()): sys.exit('要写 --字 你自己的英文名或数字，例如 --字 mystudio')
    if A[:1] == ['加']: add(A[1], A[2], w, int(o.get('--高', 1080)))
    elif A[:1] == ['查']: sys.exit(0 if check(A[1], w)[2] else 1)
    elif A[:1] == ['自检']: selftest()
    else: sys.exit(__doc__)
