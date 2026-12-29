"""听写配音："该说的"和"听到的"并排列，再量男女、年纪、快慢。同音字不算错，字数不对或换了音才算错。
用法: <装了 whisper 的 python> listen.py project.json [角色id 或 镜号_第几句 ...]
"""
import glob
import json
import os
import sys

import numpy as np
import whisper

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ear import SR, load, measure, wrong  # noqa: E402

P = json.load(open(sys.argv[1], encoding='utf8'))
D = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'sound', '台词')
m = whisper.load_model('medium')
for s in P['分镜']:
    for i, x in enumerate(s['台词'], 1):
        no = f"{s['镜']:02d}_{i}"
        if sys.argv[2:] and x['谁'] not in sys.argv[2:] and no not in sys.argv[2:]:
            continue
        for f in sorted(glob.glob(f'{D}/{no}_*.wav')):
            a = load(f)
            on = np.flatnonzero(np.abs(a) > .02)
            v = measure(a, x['说'])
            got = m.transcribe(f, language='zh', fp16=False, condition_on_previous_text=False)['text'].strip()
            print(os.path.basename(f), f"该说「{x['说']}」听到「{got}」", f'{len(a) / SR:.1f}秒', v,
                  f'前空{on[0] / SR:.2f} 后空{(len(a) - on[-1]) / SR:.2f}' if len(on) else '没有声音', '；'.join(wrong(P['角色'][x['谁']], v, x['节奏'][0])) or '过', flush=True)
