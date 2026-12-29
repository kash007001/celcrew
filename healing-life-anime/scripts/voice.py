"""按 project.json 配音。本机跑，不联网不花钱。先给每个角色造样音，再让他带着这一句的情绪、语气、节奏去演。
用法: HF_HUB_OFFLINE=1 <装了 mlx-audio 的 python> voice.py project.json [角色id ...]
出: sound/样音/角色_0..2.wav（挑一条，改名成 角色.wav 就用它；不挑就用 0 号），sound/台词/镜号_第几句_0..2.wav
每样多做几条，先筛掉男女、年纪、快慢不对的，再按"像不像样音那个人"排，0 号最像。
已有的文件跳过；想重录就先把旧的挪走。
"""
import json
import os
import sys

import mlx.core as mx
import numpy as np
import soundfile as sf
from mlx_audio.tts.utils import load_model

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ear import load, measure, wrong  # noqa: E402

STYLE = "日漫中文配音的动画角色声，专业配音演员在录音棚里演，标准普通话，咬字清楚，表情全在声音里，有角色感，不是真人聊天。"
KID = "哎，你们快来看呀，水上那座戏台，好亮啊。"   # 台词太短，样音要加一句才稳
ADULT = "慢些吃，锅里还有呢。夜里水边凉，回来记得披件衣裳。"   # 大人念喊的句子会尖成小孩声

P = json.load(open(sys.argv[1], encoding='utf8'))
D = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'sound')
L = [(s, i, t) for s in P['分镜'] for i, t in enumerate(s['台词'], 1) if not sys.argv[2:] or t['谁'] in sys.argv[2:]]
os.makedirs(D + '/样音', exist_ok=True)
os.makedirs(D + '/台词', exist_ok=True)
V = load_model("mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit")
B = load_model("mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit")   # 只借它认人


def who(a):
    e = np.array(B.extract_speaker_embedding(mx.array(a)[None])).ravel()
    return e / np.linalg.norm(e)


def act(r, text, mood, n):
    mx.random.seed(900 + n)
    ins = f"性别：{r['性别']}。年龄：{r['岁']}岁。音色：{r['声音']}。{mood}{STYLE}"
    return np.concatenate([np.array(x.audio, np.float32) for x in V.generate_voice_design(
        text=text, instruct=ins, language="Chinese", temperature=.9, top_p=.95, max_tokens=220)])


def best(base, r, text, mood, pace, ref=None):
    if os.path.exists(base + '_0.wav'):
        return
    got = []
    for n in range(8):
        a = act(r, text, mood, n)
        m = measure(a, text)
        got.append((len(wrong(r, m, pace)), -float(who(a) @ ref) if ref is not None else n, n, a, m))
    got.sort(key=lambda x: x[:3])
    for j, (_, like, _, a, m) in enumerate(got[:3]):
        sf.write(f'{base}_{j}.wav', a, 24000)
        print(os.path.relpath(f'{base}_{j}.wav', D), m, f'像样音 {-like:.2f}' if ref is not None else '', '；'.join(wrong(r, m, pace)) or '过', flush=True)


for k in dict.fromkeys(t['谁'] for _, _, t in L):
    r = P['角色'][k]
    best(f'{D}/样音/{k}', r, KID if r['岁'] < 18 else ADULT, '', '中')
for s, i, t in L:
    k = t['谁']
    ref = next(p for p in (f'{D}/样音/{k}.wav', f'{D}/样音/{k}_0.wav') if os.path.exists(p))
    best(f"{D}/台词/{s['镜']:02d}_{i}", P['角色'][k], t['说'], f"情绪：{t['情绪']}。语气：{t['语气']}。节奏：{t['节奏']}。", t['节奏'][0], who(load(ref)))
