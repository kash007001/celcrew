"""量声音：男女、年纪、起伏、快慢对不对。只用 numpy 和 ffmpeg，不联网。
用法: python3 ear.py project.json          量 sound/选用/ 里挑好的每一句
只筛得掉明显错的（男孩像女孩、太平、太赶）；情绪真不真、像不像日漫，要人用耳朵听。
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

SR = 24000


def load(path):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def pitch(a):
    """每 10 毫秒一个音高，没声的格子跳过。取第一个够高的峰，不会掉到低八度。"""
    out, n, lo, hi = [], int(.04 * SR), SR // 600, SR // 75
    for i in range(0, len(a) - n, SR // 100):
        w = a[i:i + n] - a[i:i + n].mean()
        if np.sqrt((w ** 2).mean()) < .02:
            continue
        c = np.correlate(w, w, 'full')[n - 1:]
        p = [k for k in range(lo, hi) if c[k] > c[k - 1] and c[k] >= c[k + 1] and c[k] > .5 * c[0]]
        if p:
            m = max(c[k] for k in p)
            out.append(SR / next(k for k in p if c[k] > .88 * m))
    return np.array(out)


def size(a, sr=13000):
    """嗓音共鸣：前四个共振峰的平均间隔。同岁数里，越大越像小女孩，越小越像男孩。"""
    n = int(len(a) * sr / SR)
    x = np.fft.irfft(np.fft.rfft(a)[:n // 2 + 1], n) * n / len(a)
    x, w, out = np.append(x[0], x[1:] - .97 * x[:-1]), int(.03 * sr), []
    for i in range(0, n - w, w // 2):
        f = x[i:i + w]
        if np.sqrt((f ** 2).mean()) < .01:
            continue
        r = np.correlate(f * np.hamming(w), f * np.hamming(w), 'full')[w - 1:w + 10]
        T = np.array([[r[abs(p - q)] for q in range(10)] for p in range(10)]) + np.eye(10) * r[0] * 1e-6
        z = np.roots(np.r_[1, -np.linalg.solve(T, r[1:])])
        z = z[z.imag > 0]
        hz = np.sort((np.angle(z) * sr / 2 / np.pi)[(np.angle(z) * sr / 2 / np.pi > 250) & (-np.log(abs(z)) * sr / np.pi < 600)])
        if len(hz) > 3:
            out.append(np.mean(hz[:4] / (np.arange(4) + .5)))
    return int(np.median(out)) if out else 0


def measure(a, say):
    p, n = pitch(a), SR // 50
    on = (np.abs(a[:len(a) // n * n]).reshape(-1, n).max(1) > .02).sum() / 50   # 真正出声的秒数，停顿不算
    if not len(p) or not on:
        return {'音高': 0, '共鸣': 0, '起伏': 0, '每秒字': 0}
    st = 12 * np.log2(p / np.median(p))
    return {'音高': int(np.median(p)), '共鸣': size(a), '起伏': round(float(np.percentile(st, 90) - np.percentile(st, 10)), 1),
            '每秒字': round(float(len(re.sub(r'[^\w]', '', say)) / on), 1)}


def band(role):
    """(音高下限, 上限, 共鸣下限, 上限)。孩子的数来自 2026-12 本机对照：女孩 444～558/约 1670，男孩 282～358/约 1290。"""
    boy, y = role['性别'] == '男', role['岁']
    if y < 14:
        return (230, 390, 0, 1520) if boy else (330, 480, 1500, 9999)
    if y < 60:
        return (85, 200, 0, 9999) if boy else (180, 340, 0, 9999)
    return (75, 200, 0, 9999) if boy else (140, 290, 0, 9999)


def wrong(role, m, pace='中'):
    lo, hi, a, b = band(role)
    who = f"{role['岁']} 岁{role['性别']}{'孩' if role['岁'] < 14 else '声'}"
    out = [] if lo <= m['音高'] <= hi else [f"音高 {m['音高']}，{who}该在 {lo}～{hi}"]
    if not a <= m['共鸣'] <= b:
        out.append(f"共鸣 {m['共鸣']}，听着像{'女' if role['性别'] == '男' else '男'}孩")
    if m['起伏'] < 3:
        out.append(f"起伏只有 {m['起伏']}，像念稿子")
    if m['起伏'] > 18:    # 吃过亏：第 5 镜后半句突然冲高变响，起伏 21.6；其余八句都在 12 以内
        out.append(f"起伏 {m['起伏']}，忽高忽低，像突然喊起来")
    lo, hi = {'快': (3.8, 8), '中': (2.8, 5.8), '慢': (1, 4.6)}[pace]
    return out if lo <= m['每秒字'] <= hi else out + [f"每秒 {m['每秒字']} 个字，单子写的是“{pace}”（{lo}～{hi}）"]


if __name__ == '__main__':
    t = np.arange(SR) / SR
    assert abs(np.median(pitch((.3 * np.sin(2 * np.pi * 300 * t)).astype(np.float32))) - 300) < 6
    boy, girl = {'性别': '男', '岁': 10}, {'性别': '女', '岁': 10}
    old = {'音高': 470, '共鸣': 1725, '起伏': 6, '每秒字': 4}
    assert len(wrong(boy, old)) == 2 and not wrong(girl, old) and not wrong(boy, {**old, '音高': 330, '共鸣': 1290})
    assert '突然喊' in wrong(girl, {**old, '起伏': 21.6})[0]
    P, D = json.load(open(sys.argv[1], encoding='utf8')), os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'sound', '选用')
    for s in P['分镜']:
        for i, x in enumerate(s['台词'], 1):
            f = f"{D}/{s['镜']:02d}_{i}.wav"
            if os.path.exists(f):
                m = measure(load(f), x['说'])
                print(f"{s['镜']:02d}_{i}", P['角色'][x['谁']]['名'], x['说'], m, '；'.join(wrong(P['角色'][x['谁']], m, x['节奏'][0])) or '过')
