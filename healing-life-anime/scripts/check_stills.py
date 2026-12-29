"""花钱出视频前的关卡：量关键帧，过了才准提交付费视频。
用法: python3 check_stills.py [--night] [--same] [--key 40-56] 图1 图2 ...
  --same  这几张是同一场景（同地点同天气同时间），要互相比天空、皮肤、主角衣服
  --night 夜戏，换一套明暗范围（来自自家《银河末班车》夜镜，每2秒一帧共10帧，用户认可的画面）
  --key   主角衣服的色相范围，默认黄色 40-56
  --box   框.json：{"图名":{"天空":[左,上,右,下],"主角衣服":[...]}}，数字是占画面的比例；远山、玉米会混进来时用
          再加 "主角":[左,上,右,下] 或几个框的列表，就会量主角跳不跳得出来
默认范围为治愈系 2D 赛璐璐日常短片常见明暗与饱和区间；同场景色差上限为经验值（同场景换机位天空差控制在 6 以内）。
退出码 0=过 1=不过。自检: python3 check_stills.py --selftest
"""
import json
import sys
import numpy as np
from PIL import Image

RANGE = {'最暗': (23, 60), '暗部': (37, 80), '中间亮度': (80, 157), '亮部': (130, 215), '最亮': (165, 230),
         '饱和': (.32, .60), '浓度': (18, 46)}
MAX = {'木头色%': 50, '近黑%': 8}
NIGHT = {'最暗': (10, 30), '暗部': (18, 50), '中间亮度': (43, 110), '亮部': (110, 200), '最亮': (165, 240),
         '饱和': (.42, .70), '浓度': (20, 46)}
NIGHT_MAX = {'木头色%': 50, '近黑%': 20}
SKY, SKIN, KEY, MID = 6, 6, 6, 25   # 自定上限
GAP, SHARE = 15, 1.5   # 自定下限：主角比周围亮多少（明度 0～100）；全图最亮的地方有几倍集中在主角身上


def lab(im):
    c = im / 255.
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    x = c @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / [.9505, 1, 1.089]
    f = np.where(x > .008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def measure(im, key=(40, 56), box=None):
    im = im.astype(float)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    M, m = im.max(2), im.min(2)
    d = np.maximum(M - m, 1e-6)
    s = (M - m) / np.maximum(M, 1)
    h = np.where(M == r, ((g - b) / d) % 6, np.where(M == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    L = im @ [.299, .587, .114]
    lb = lab(im)
    top = np.zeros(L.shape, bool)
    top[:L.shape[0] // 2] = True
    cloud = top & (((h >= 185) & (h <= 240) & (s < .6) & (M > 60)) | ((s < .08) & (M > 90)))
    sky = cloud.mean() > .02 and np.median(s[cloud]) < .46  # 整块更深蓝的是远山，不是云
    skin = (h >= 12) & (h <= 32) & (s >= .22) & (s <= .5) & (M > 215)
    dress = (h >= key[0]) & (h <= key[1]) & (s > .32) & (M > 185)  # 奶黄裙饱和约 .33～.55
    wood = (h >= 14) & (h <= 42) & (s > .3) & (M > 50) & (M < 190)
    def cut(k, name):  # 有框就只看框里
        if not box or name not in box:
            return k
        x0, y0, x1, y1 = box[name]
        o = np.zeros_like(k)
        yy, xx = slice(int(y0 * k.shape[0]), int(y1 * k.shape[0])), slice(int(x0 * k.shape[1]), int(x1 * k.shape[1]))
        o[yy, xx] = k[yy, xx]
        return o
    cloud, dress = cut(cloud, '天空'), cut(dress, '主角衣服')
    sky = sky or bool(box and '天空' in box)
    pick = lambda k: np.median(lb[k], 0) if k.mean() > .004 else None
    v = dict(zip(['最暗', '暗部', '中间亮度', '亮部', '最亮'], np.percentile(L, [2, 10, 50, 90, 98])))
    v['饱和'], v['浓度'] = s.mean(), np.hypot(lb[..., 1], lb[..., 2]).mean()
    v['木头色%'], v['近黑%'] = 100 * wood.mean(), 100 * (L < 25).mean()
    return v, {'天空': pick(cloud) if sky else None, '皮肤': pick(skin), '主角衣服': pick(dress)}


def focus(im, boxes):
    """主角框里最亮四分之一的明度，减去框外一圈的中间明度；再看全图最亮的 5% 有多少落在主角身上（不算天）。"""
    boxes = boxes if isinstance(boxes[0], list) else [boxes]
    lb = lab(im.astype(float))
    H, W = lb.shape[:2]
    y, x = np.mgrid[:H, :W] / np.array([H, W])[:, None, None]
    hit, near = np.zeros((H, W), bool), np.zeros((H, W), bool)
    for x0, y0, x1, y1 in boxes:
        w, h = (x1 - x0) * .35, (y1 - y0) * .2
        hit |= (x >= x0) & (x < x1) & (y >= y0) & (y < y1)
        near |= (x >= x0 - w) & (x < x1 + w) & (y >= y0 - h) & (y < y1 + h)
    L, bs = lb[..., 0], lb[..., 2]
    sky = (y < .5) & (bs < -3)
    pull = np.where(sky, 0, L)
    top = pull >= np.percentile(pull, 95)
    return np.percentile(L[hit], 75) - np.median(L[near & ~hit]), 100 * (top & hit).sum() / top.sum() / (hit.mean() * 100)


def judge(items, same, lims=RANGE, tops=MAX):
    bad = []
    for n, (v, _) in items:
        for k, (a, z) in lims.items():
            if not a <= v[k] <= z:
                bad.append(f'{n}: {k} {v[k]:.2f}，该在 {a}～{z}')
        for k, z in tops.items():
            if v[k] > z:
                bad.append(f'{n}: {k} {v[k]:.0f}，不能超过 {z}')
    if same:
        for k, lim in (('天空', SKY), ('皮肤', SKIN), ('主角衣服', KEY)):
            have = [(n, c[k]) for n, (_, c) in items if c[k] is not None]
            for i, (n, c) in enumerate(have):
                for n2, c2 in have[i + 1:]:
                    e = float(np.linalg.norm(c - c2))
                    print(f'  {k} {n} 对 {n2}: 差 {e:.1f}（上限 {lim}）')
                    if e > lim:
                        bad.append(f'{k}不一致: {n}（明{c[0]:.0f}）对 {n2}（明{c2[0]:.0f}），差 {e:.1f}')
        mids = [v['中间亮度'] for _, (v, _) in items]
        if max(mids) - min(mids) > MID:
            bad.append(f'同场景明暗差太多: 中间亮度 {min(mids):.0f}～{max(mids):.0f}')
    return bad


def one(p, night=False):
    """审核员 plan.py audit 逐张调用：单张图的明暗、颜色过不过线。"""
    v = [(p.split('/')[-1], measure(np.asarray(Image.open(p).convert('RGB').resize((480, 270), Image.BILINEAR))))]
    return judge(v, False, NIGHT, NIGHT_MAX) if night else judge(v, False)


def selftest():
    a = np.zeros((90, 160, 3), np.uint8)
    a[:45], a[45:] = (80, 100, 130), (90, 120, 60)
    b = a.copy()
    b[:45] = (160, 175, 200)
    assert any('天空不一致' in x for x in judge([('a', measure(a)), ('b', measure(b))], True))
    assert not any('不一致' in x for x in judge([('a', measure(a)), ('c', measure(a))], True))
    d = np.full((90, 160, 3), 60, np.uint8)
    d[30:60, 60:100] = 220
    assert focus(d, [.375, .33, .625, .67])[0] > 15 and focus(d, [0, .7, .2, 1])[0] < 15
    n = np.full((90, 160, 3), (38, 52, 105), np.uint8)
    n[:12], n[70:] = (12, 18, 38), (190, 180, 130)
    v = [('n', measure(n))]
    assert not any('最暗' in x for x in judge(v, False, NIGHT, NIGHT_MAX)) and any('最暗' in x for x in judge(v, False))
    print('自检通过')


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--selftest' in a:
        sys.exit(selftest())
    same = '--same' in a
    night = '--night' in a
    boxes = {}
    if '--box' in a:
        i = a.index('--box')
        boxes = json.load(open(a[i + 1]))
        del a[i:i + 2]
    key = (40, 56)
    if '--key' in a:
        i = a.index('--key')
        key = tuple(map(float, a[i + 1].split('-')))
        del a[i:i + 2]
    fs = [x for x in a if x not in ('--same', '--night')]
    if not fs:
        sys.exit(__doc__)
    items = [(p.split('/')[-1], measure(np.asarray(Image.open(p).convert('RGB').resize((480, 270), Image.BILINEAR)), key, boxes.get(p.split('/')[-1]))) for p in fs]
    for n, (v, _) in items:
        print(n, ' '.join(f'{k}{x:.2f}' if k == '饱和' else f'{k}{x:.0f}' for k, x in v.items()))
    bad = judge(items, same, NIGHT, NIGHT_MAX) if night else judge(items, same)
    for p in fs:
        n = p.split('/')[-1]
        if '主角' in boxes.get(n, {}):
            gap, share = focus(np.asarray(Image.open(p).convert('RGB').resize((480, 270), Image.BILINEAR)), boxes[n]['主角'])
            print(f'  主角 {n}: 比周围亮 {gap:.0f}（至少 {GAP}），亮块集中度 {share:.1f} 倍（至少 {SHARE}）')
            if gap < GAP or share < SHARE:
                bad.append(f'{n}: 主角不够跳，把背景压暗压冷，或拿掉旁边的白块')
    print('\n不过，先别花钱：\n- ' + '\n- '.join(bad) if bad else '\n过：颜色可以。还要人眼看手、脸、造型。')
    sys.exit(bool(bad))
