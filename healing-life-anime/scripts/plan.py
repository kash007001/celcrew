"""剧组工具：读 project.json，查错、拼提示词、报价、出制片本和动态分镜。不联网，不花钱。
用法: python3 plan.py check|set|tu|audit|video|quote|book|reel project.json [镜号 ...]
      python3 plan.py 经验 [字]             开工先看：以前吃过的亏、根因、连带要查哪几方面
      python3 plan.py 牵连 project.json 镜号或名字   改一处之前先跑：还有哪些地方要跟着查
      python3 plan.py blank project.json    出空白的 盲审卷.json，交给没画图的人填
      python3 plan.py take project.json 填好的.json   收卷，拿旧图旧题审的不收
      python3 plan.py flash 成片.mp4        查一秒闪几次
      python3 plan.py selftest              用自带范例自检
set 要剧本过了 check 才给词；tu 还要这一镜用到的设定图都画了、都审过才给词，没过的镜只说缺什么，退 1。
check、audit 退出码 0=过 1=不过；quote 有东西没画、没审过、或同一镜废了两条，也退 1。
audit 给每张图列出要答的问题，写进 审查.json；换了图，旧答案自动作废。每组还要写 谁画的、谁审的，同一个人不算过。规矩见 references/10～17。
"""
import base64
import collections
import contextlib
import copy
import hashlib
import datetime
import html
import io
import itertools
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import wave

FACE = ("Everyone is a simple, charming hand-drawn 2D cartoon character: big friendly rounded heads, large simple dark-brown "
       "eyes with one white dot, a tiny dot-like nose, a small simple curved mouth, two soft flat peach circles on the cheeks, "
       "almost no lines on the face. Hair is a few big flat locks and skin is one flat tone. ")
PAINT = ("Traditional cel animation: flat opaque paint, thin even dark-brown ink outline around every shape, exactly one hard-edged "
         "darker shadow shape per colour. ")
CEL = FACE + PAINT
STYLE = ("Draw a brand-new picture, one frame of a hand-drawn 2D animated film. The reference images show the drawing style "
         "and the exact design of the characters and objects; match those designs and make a new composition. " + CEL +
         "The background is equally clear and sharp from front to back, richly drawn with crisp shapes. ")
SHEET = ("The reference image shows the drawing style to match, and only the style: draw new subjects. " + CEL +
         "This is an original animation design sheet on a plain warm cream background, evenly lit, every figure or object complete "
         "and separate with space around it. There is no writing anywhere, no labels, no numbers. ")
LIGHT = {'白天': "The darkest tone is a deep green-black ink, the brightest is a warm cream, so nothing is pure black or pure white. ",
         '夜': "A luminous clear night: the sky is deep cobalt and ultramarine, the land deep blue-green, never plain black. Moonlight puts "
               "one hard-edged cool pale-blue shape on every figure; warm light stays small and falls on faces as flat paint. The main "
               "character is the lightest, cleanest shape in the picture. "}
END = ("Clean fresh hues with no brown or sepia cast, smooth clean paper. Every hand has five fingers. Every wall, sail, boat and sign "
       "is blank and plain. No text, no letters, no watermark, no border.")
SIZE = {'大全': 'Extreme wide view', '全': 'Wide view with full figures', '中': 'Medium view', '近': 'Medium close-up', '特': 'Close-up of a detail'}
FAR = {'特': '近', '近': '近', '中': '中', '全': '远', '大全': '远'}
KIND = {'主角': (.30, .40), '别人': (.20, .30), '手': (.15, .30), '空镜': (.15, .20)}
SECS = {'手': (1.5, 2.5), '空镜': (1.5, 5.25), '别人': (1.5, 8), '主角': (1.5, 10)}
RATE = {'易': ('Seedance 2.0 Mini 720p', 16), '中': ('Seedance 2.0 Mini 720p', 16), '难': ('Seedance 2.0 720p', 43)}
SHOT = '镜 段 秒 类 景别 机位 角度 场景 色 人 物 因 果 然 背景线 前景 起手 动作 收尾 动的人 底 点 台词 图词 难度'.split()
TOP = '片名 一句话 格式 来源 改编 四句话 导演 角色 道具 场景 色彩 分镜 配乐 花费'.split()

plain = lambda s: re.sub(r'[^\w]', '', s)
think = lambda ls: sum(len(plain(x['说'])) / 4 + (0 if x.get('画外') else .6) for x in ls)   # 每秒 4 个字 + 每句 0.6 秒反应；画外的句子不用等嘴
lead = lambda s: 0 if s['台词'] and s['台词'][0].get('画外') else .5            # 第一句从第几秒说起
room = lambda s: s['秒'] + (.5 if s['台词'] and s['台词'][-1].get('画外') else 0)  # 画外的最后一句可以搭进下一镜的开头
make = lambda s: max(4, math.ceil(s['秒']))                          # 视频模型最短 4 秒，整数
rng = lambda v, a, b: a <= v <= b
sort = lambda r: (('男孩', '女孩') if r['岁'] < 14 else ('男人', '女人') if r['岁'] < 60 else ('老爷爷', '老奶奶'))[r['性别'] == '女']
size_name = lambda s: s['景别'] + ('写' if s['景别'] == '特' else '景')


def lab(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
    f = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
    x, y, z = f((.4124 * r + .3576 * g + .1805 * b) / .9505), f(.2126 * r + .7152 * g + .0722 * b), f((.0193 * r + .1192 * g + .9505 * b) / 1.089)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def hand(s, k):
    """这一镜只看得见这个人的手。"""
    w = s['人'].get(k, '')
    return w.startswith('只见') and '手' in w


def fill(text, P, s, zh=False):
    """{id} 换成完整描述，保证每一镜一字不差。"""
    def one(m):
        k = m[1]
        if k in P['角色']:
            r = P['角色'][k]
            if zh:
                return r['称呼']
            if hand(s, k):   # 只见手还写整套长相和裤子鞋子，就会画出脸或者画成大人的手
                small = "; a child's hands, small and narrow with thin wrists" if r['岁'] <= 13 else ''
                return f"{r['长相词'].split(' with ')[0]} in {r['衣服词'].split(',')[0]} (only hands and sleeves are seen{small})"
            return f"{r['长相词']}, wearing {r['衣服词']}"
        if k in P['道具']:
            o = P['道具'][k]
            return o['名'] if zh else f"{o['样子词']} ({o['状态'][s['物'][k]]})"
        raise SystemExit(f"第 {s['镜']} 镜用了没登记的 {{{k}}}")
    return re.sub(r'\{(\w+)\}', one, text)


def refs(P, s):
    ks = [P['场景'][s['场景']]] + [P['角色'][k] for k in s['人']] + [P['道具'][k] for k in s['物']]
    return list(dict.fromkeys(x['设定图'] for x in ks if x.get('设定图')))


def image_prompt(P, s):
    c = P['色彩'][s['色']]
    # 没人的镜头不能提脸和人物，一提就会凭空画出一个人
    head = STYLE if s['人'] else STYLE.replace('and the exact design of the characters and objects; match those designs and make a new composition. ' + FACE,
                                              'only; make a new composition. This is a scenery shot: nobody and no animal in the foreground or on the banks. ')
    light, end = LIGHT[c['档']], END
    if all(w.startswith('只见') for w in s['人'].values()):   # 没人，或者只见手和背影
        light = re.sub(r'(?<=\. )(Moonlight puts|The main).*', '', light)
        head = head.replace(FACE, 'Skin is one flat tone. ')
    if not s['人']:
        end = END.replace('Every hand has five fingers. ', '')
    if P['场景'][s['场景']].get('设定图'):  # 第一张参考图就是这个地方，不说清楚它会另盖一座桥
        head += 'The first reference image is this same place: keep its buildings, trees and layout recognisable from the new camera, but use the light described below. '
    n = sum(P['角色'][k]['戏份'] != '动物' and not w.startswith('只见') for k, w in s['人'].items())
    only = f" Exactly {n} {'people are' if n > 1 else 'person is'} in the picture, drawn once each; anyone else is only a tiny plain shape far away." if n else ''
    return (head + f"{SIZE[s['景别']]}, {s['机位']}. {P['场景'][s['场景']]['词']} {c['词']} " + light +
            fill(s['图词'], P, s) + only + f" Large in the front corner: {s['前景']}. " + end)


def video_prompt(P, s, D=None):
    # 视频模型不认识名字，正文一律换成称呼；名字本来就在称呼里的（妈妈、外婆）不换
    names = {r['名']: r['称呼'] for r in P['角色'].values() if r['名'] not in r['称呼']}

    def f(t):
        t = fill(t, P, s, True).rstrip('。')
        for a in sorted(names, key=len, reverse=True):
            t = t.replace(a, names[a])
        return t
    # 有挑好的配音就当参考音频传上去，嘴型和嗓子都跟着它
    dub = lambda n, i: f"，音色、语气和快慢与@音频{n + 1}一致" if D and voice_of(D, s, i) else ''
    mouth = [(i, x) for i, x in enumerate(s['台词']) if not x.get('画外')]    # 画外的句子剪的时候再配，写进来模型会让画里的人张嘴
    say = ''.join(f"{P['角色'][x['谁']]['称呼']}用普通话说：{{{x['说']}}}，{sort(P['角色'][x['谁']])}的声音，{P['角色'][x['谁']]['声音']}，{x['情绪']}{dub(n, i)}。" for n, (i, x) in enumerate(mouth))
    say += '其他人不说话。' if say else '没有人说话。'
    twin = '没有长相和衣服完全一样的人。' if len(s['人']) > 2 else ''
    return (f"以@图片1为开场画面，构图、人物长相、衣服、颜色、线条和画风始终与@图片1一致。传统二维手绘赛璐璐动画，平涂上色，细墨线，不要三维感，不要写实。"
            f"{s.get('运镜', '镜头固定')}，一镜到底。先{f(s['起手'])}。接着{f(s['动作'])}。最后{f(s['收尾'])}。从头到尾{f(s['背景线'])}。"
            # 吃过亏：结尾写“停住”，试片后 4 秒整个画面都定住了
            f"动作做完画面也不定格，{'人还在轻轻呼吸、微微动着，' if any(not w.startswith('只见') for w in s['人'].values()) else ''}直到最后一刻。{twin}{say}"
            f"声音：<{s['底']}><{'><'.join(s['点'])}>。没有音乐，没有旁白，没有字幕和文字。")


def check(P, D='.'):
    bad, warn = [], []
    B, W = bad.append, warn.append
    for k in TOP:
        if not P.get(k):
            B(f'缺一整块: {k}')
    S = P.get('分镜') or []
    for i, s in enumerate(S):
        for k in SHOT:
            if k not in s or (s[k] in ('', None) or s[k] == [] and k == '点'):
                B(f"第 {s.get('镜', i + 1)} 镜没填: {k}")
    if bad:
        return bad, warn    # 格子没填齐，后面算了也不准

    # 版权和原文
    src, year = P['来源'], datetime.date.today().year
    for who, k in ((src['作者'], '去世年'), (src.get('译者'), '译者去世年')):
        if who and not (src.get(k) and src[k] + 51 <= year) and not src.get('授权'):
            B(f'版权没过: {who} 去世未满 50 年，或没写年份，也没有授权')
    A = P['改编']
    score = sum(A['适合度'].values())
    if len(A['适合度']) != 7 or score < 18:
        B(f"适合度要打满 7 项且不低于 18 分，现在 {len(A['适合度'])} 项 {score} 分")
    text = os.path.join(D, src['正文文件'])
    if os.path.exists(text):
        body = plain(open(text, encoding='utf8').read())
        for x in A['保留']:
            if plain(x['原文']) not in body:
                B(f"原文里找不到这句: {x['原文']}")
    else:
        W('正文文件不在，保留的句子没法核对')
    if len(A['保留']) < 5:
        B('保留的原文短句不到 5 条')
    if len(A['加']) > len(A['保留']):
        B('加的比保留的还多，不像原作了')
    ids = {s['镜'] for s in S}
    for x in A['保留']:
        if not set(x['镜']) <= ids:
            B(f"保留的句子指到不存在的镜头: {x['原文']}")

    # 时长和节奏
    n, total, lo, hi = len(S), sum(s['秒'] for s in S), *P['格式']['秒']
    if not rng(total, lo, hi):
        B(f'总长 {total:.1f} 秒，该在 {lo}～{hi}')
    if P['格式'].get('类型', '单片') == '单片' and not rng(n, 22, 28):
        B(f'{n} 镜，该在 22～28')
    if not rng(total / n, 3, 4):
        B(f'平均 {total / n:.1f} 秒一镜，该在 3～4')
    if sorted(s['镜'] for s in S) != list(range(1, n + 1)):    # 可以调换先后，不能缺号、重号
        B('镜号不连续')
    for k, (a, b) in KIND.items():
        r = sum(s['类'] == k for s in S) / n
        if not rng(round(r, 2), a, b):
            B(f'{k}镜头占 {r:.0%}，该在 {a:.0%}～{b:.0%}')
    for k, a, b in (('近', .35, .55), ('中', .25, .45), ('远', .12, .30)):
        r = sum(FAR[s['景别']] == k for s in S) / n
        if not rng(r, a, b):
            W(f'{k}景占 {r:.0%}，参考片是近四成半、中三成半、远两成')
    for s in S:
        if s['类'] not in SECS or not rng(s['秒'], *SECS[s['类']]):
            B(f"第 {s['镜']} 镜是{s['类']}，{s['秒']} 秒不合适")
    peak = [s for s in S if s['镜'] == P['导演']['最高点']]
    at = sum(s['秒'] for s in S[:S.index(peak[0])]) / total if peak else 0
    if not peak or peak[0]['秒'] < max(s['秒'] for s in S):
        B('最高点那一镜要最长')
    elif not rng(at, .55, .78):
        W(f'最高点在全片 {at:.0%} 处，一般放三分之二')
    mood = [x['强度'] for x in P['导演']['情绪']]
    if mood.count(max(mood)) != 1 or mood.index(max(mood)) == 0 or mood[mood.index(max(mood)) - 1] >= max(mood) - 1:
        B('情绪最高的只能有一段，它前面那段至少低 2 分')
    if len(P['导演']['留白']) < 2:
        B('留白的镜头不到 2 处')

    # 相邻两镜
    for a, b in zip(S, S[1:]):
        t = f"第 {a['镜']}→{b['镜']} 镜"
        if a['秒'] >= 5 and b['秒'] >= 5 and max(len(a['台词']), len(b['台词'])) < 2:   # 一问一答要等人说完，不算拖
            B(f'{t}: 连着两个 5 秒以上的长镜头')
        turn = abs(a['角度'] - b['角度']) % 360
        if a['场景'] == b['场景'] and a['景别'] == b['景别'] and min(turn, 360 - turn) < 30:
            B(f'{t}: 同场景同景别，机位只转了 {min(turn, 360 - turn)} 度，会卡一下')
        side = lambda s: s.get('动向', '')
        if a.get('行程') and a.get('行程') == b.get('行程') and side(a) and side(b) and side(a) != side(b) and not b.get('越轴理由'):
            B(f'{t}: 同一段路，方向反了')
    way = {}
    for s in S:
        if s.get('行程') and s.get('动向'):
            way.setdefault(s['行程'], set()).add(s['动向'])
    if '去' in way and '回' in way and way['去'] & way['回']:
        B('去和回的方向一样，观众分不清')

    # 男孩女孩的声音分得开吗
    for r in P['角色'].values():
        if r['戏份'] != '动物' and r.get('性别') not in ('男', '女'):
            B(f"{r['名']}没写性别（男/女），配音会男女不分")
        elif r.get('性别') == '男' and re.search('[尖甜娇奶女]', r['声音']):
            B(f"{r['名']}是{sort(r)}，声音里不能写尖、甜、娇、奶，会配成女孩")
    # 轮廓和长相每一镜都要对得上，只能写长在身上、穿在身上的
    for r in P['角色'].values():
        if w := re.search('[提拿举拎捧握]|[竿扇篮伞杖]', r['轮廓']) or re.search(r'\b(holding|carrying)\b', r['长相词']):
            B(f"{r['名']}的轮廓或长相写了手里拿的东西（{w[0]}），换一镜手空了就算画错；写进那一镜的图词")
    # 单子没写的，画图的每张都会自己编一个，审图的也没东西可对
    for r in P['角色'].values():
        if r['戏份'] != '动物' and not re.search(r'\b(shoes?|sneakers?|sandals?|boots?|slippers?|clogs?|barefoot|bare feet)\b', r['衣服词']):
            B(f"{r['名']}的衣服词没写脚上穿什么（光脚也要写），每一镜会各画各的")
        for part in re.split(r',| and (?=an? )', r['长相词'] + ', ' + r['衣服词']):
            if re.search(r'\bone\b[\w -]*\b(ear|eye|eyebrow|sleeve|sock|shoe|knee|cheek|braid)\b|\b(patch(?! pockets?)|scar|mole|flowers?|blossom|hairclip)\b', part) and not re.search(r'\b(left|right|both|middle|cent(er|re))\b', part):
                B(f"{r['名']}只长在一边的记号没写是他自己的左边还是右边：{part.strip()}")
    # 场景和色彩各写了一遍太阳月亮在哪边，两边要一样
    for g, c in dict.fromkeys((s['场景'], s['色']) for s in S if s['场景'] in P['场景'] and s['色'] in P['色彩']):
        for sky in ('太阳', '月'):
            a, b = side_of(P['场景'][g]['主光'], sky), side_of(P['色彩'][c]['主光'], sky)
            if a and b and not b <= a:
                B(f"场景 {g} 写{sky}在{'、'.join(sorted(a))}，色彩 {c} 写在{'、'.join(sorted(b))}，对不上")
    story(P, S, B)
    # 人、物、场景、颜色都登记了吗
    last = {}
    for s in S:
        t = f"第 {s['镜']} 镜"
        for k in s['人']:
            if k not in P['角色']:
                B(f'{t}: 人物 {k} 没有设定')
        for k, v in s['物'].items():
            if k not in P['道具']:
                B(f'{t}: 道具 {k} 没有设定')
            elif v not in P['道具'][k]['状态']:
                B(f"{t}: {P['道具'][k]['名']}没有“{v}”这个状态")
            else:
                if last.get(k, v) != v and P['道具'][k]['名'] not in s.get('变', ''):
                    B(f"{t}: {P['道具'][k]['名']}从“{last[k]}”变成“{v}”，没写怎么变的")
                last[k] = v
        for k, w in s['人'].items():
            if v := re.search('靠[前后](?!着)|附近|那边', w):
                B(f"{t}: {P['角色'].get(k, {}).get('名', k)}的位置“{v[0]}”太含糊，写挨着谁、在什么前面后面")
        if s['场景'] not in P['场景']:
            B(f"{t}: 场景 {s['场景']} 没有设定")
        if s['色'] not in P['色彩']:
            B(f"{t}: 色彩 {s['色']} 没有设定")
        named = set(re.findall(r'\{(\w+)\}', s['图词']))
        for k in (set(s['人']) | set(s['物'])) ^ named:
            B(f'{t}: {k} 在图词和人/物名单里对不上')
        for k in set(re.findall(r'\{(\w+)\}', s['起手'] + s['动作'] + s['收尾'] + s['背景线'])) - set(s['人']) - set(s['物']):
            B(f'{t}: 动作里的 {k} 不在这一镜里')
        if m := re.search('快要?(灭|熄|断|倒|掉|碎|散)', s['动作'] + s['收尾'] + s['背景线']):    # 吃过亏：写“快灭了”，模型真把灯吹灭
            B(f'{t}: 写了“{m[0]}”，视频模型会照字面演成真的，改写成“一直……”')
        if m := re.search('从[^，。]*?(里|中间|之间|当中|前面)[^，。]*?(挤|穿|钻|游|划|开|走|跑)过', s['动作'] + '。' + s['背景线']):    # 吃过亏：第 13 镜卖豆浆的船挤过去，把主角的船盖没了
            B(f'{t}: 写了“{m[0]}”，视频里会挡住、换掉主角，改写成“在旁边/后面……，主角一直在前面”')
        if len(s['动的人']) > 2:
            B(f'{t}: 动的人超过 2 个')
        for x in s['台词']:
            if len(plain(x['说'])) > 8:
                B(f"{t}: 台词超过 8 个字: {x['说']}")
            if re.match(r'[^嗯好哎啊哇喂咦唉][，。！？]', x['说']):
                B(f"{t}: “{x['说']}”第一个字单独站着，配出来听不清，补成两三个字")
            if x['谁'] not in P['角色']:
                B(f"{t}: 说话的 {x['谁']} 没有设定")
            how = x.get('语气', '') + x.get('节奏', '')
            if re.search('[含嚼叼]着', how):
                B(f"{t}: “{x['说']}”嘴里有东西说话，听不清；改成咽下去再说")
            if '叹' in how and not re.match('[唉哎]', x['说']):
                B(f"{t}: “{x['说']}”要叹气，声音不会自己叹，把“唉”写进台词开头")
            miss = [k for k in ('情绪', '语气', '节奏') if not x.get(k)]
            if miss:
                B(f"{t}: “{x['说']}”没写{'、'.join(miss)}，配音的人不知道怎么演")
            elif x['节奏'][0] not in '快中慢':
                B(f"{t}: 节奏要用 快、中、慢 开头，再写哪里停")
        if think(s['台词']) > room(s):
            B(f"{t}: 话说不完，要 {think(s['台词']):.1f} 秒，只有 {s['秒']} 秒")
        if heard(D, s) > room(s):    # 上面按字数估，这里按真录音量
            B(f"{t}: 录好的台词说到第 {heard(D, s):.1f} 秒，镜头只有 {s['秒']} 秒")
        if s['类'] == '手' and not all(w.startswith('只见') for w in s['人'].values()):
            B(f'{t}: 手的镜头，人的位置要写“只见…”，不然会画出脸')
        if s['难度'] not in RATE:
            B(f'{t}: 难度只能写 易、中、难')
    if bad:
        return bad, warn
    for s in S:
        v = len(video_prompt(P, s))
        if v > 500:
            B(f"第 {s['镜']} 镜: 视频词 {v} 字，超过 500")
    lines = [x for s in S for x in s['台词']]
    if (n := sum(not x.get('画外') for x in lines)) > 10 or len(lines) > 18:
        B(f'{n} 句露脸台词、{len(lines) - n} 句画外的；露脸最多 10 句，加起来最多 18 句')
    if lines and sum(P['角色'][x['谁']]['戏份'] == '主角' for x in lines) * 2 > len(lines):
        B('主角说了一半以上的话，让给别人')

    # 角色和道具
    R = P['角色']
    folk = {k: r for k, r in R.items() if r['戏份'] != '动物'}
    seen = {k for s in S for k in s['人']}
    for k in set(R) - seen:
        W(f"{R[k]['名']}一次也没出场")
    if sum(r['戏份'] in ('重要', '配角') for r in folk.values()) < 8:
        B('配角不到 8 个')
    if len(R) - len(folk) < 2:
        B('动物不到 2 种')
    ages = [r['岁'] for r in folk.values()]
    if not (min(ages) <= 14 and max(ages) >= 60 and any(rng(a, 18, 59) for a in ages)):
        B('要有孩子、大人、老人三辈')
    if sum(len([k for k in s['人'] if k in folk]) >= 3 for s in S) < 3:
        B('三个人以上的群像不到 3 镜')
    big = [k for k, r in R.items() if r['戏份'] in ('主角', '重要')]
    for i, a in enumerate(big):
        for b in big[i + 1:]:
            if R[a]['轮廓'] == R[b]['轮廓']:
                B(f"{R[a]['名']}和{R[b]['名']}轮廓一样")
            if any({a, b} <= set(s['人']) for s in S) and math.dist(lab(R[a]['主色']), lab(R[b]['主色'])) < 20:
                B(f"{R[a]['名']}和{R[b]['名']}同框，主色太像")
    for k, o in P['道具'].items():
        if o['大小'] not in ('手持', '桌面', '家具') or len(o['记号']) < 3:
            B(f"{o['名']}: 大小要写手持/桌面/家具，记号至少 3 个")
        marks(o['名'], o['记号'], o.get('记号词'), ' '.join([o['样子词'], *o['状态'].values()]), B)
    pas = P['四句话']['传递物']
    if sum(pas in s['物'] for s in S) < 4:
        B('传递物出现不到 4 次')
    for k, c in P['场景'].items():
        if len(c['记号物']) < 3:
            B(f'场景 {k} 的记号物不到 3 样')
        if re.search('屋|房|院|宅|白墙', c['平面图']) and not any(re.search('[一二两三四五六七八九十]+[间栋座幢].*[屋房院]', m) for m in c['记号物']):
            B(f'场景 {k} 有房子，记号物没写一共几间，画多画少没人数')
        for m in c['记号物']:
            if re.search('灯笼|旗', m) and not re.search(r'[\d一二两三四五六七八九十]+ ?[盏面]', m):
                B(f'场景 {k} 的“{m}”没写一共几个，每镜各数各的')
        marks(f'场景 {k} ', c['记号物'], c.get('记号词'), c['词'], B)
    if not P['配乐']['静默']:
        B('配乐没有留安静的地方')
    return bad, warn


PAST = '昨晚|昨天|上回|上次|刚才|刚刚|那天|那晚'


def story(P, S, B):
    """连贯。观众只看得见片子，看不见剧本：人去哪了、话里说的哪回事、为什么换地方，都要指到一个看得见、听得见的镜头。"""
    R, at, crew, now = P['角色'], {s['镜']: i for i, s in enumerate(S)}, {}, {}
    name = lambda k: R.get(k, {}).get('名', k)
    folk = lambda ks: [k for k in ks if R.get(k, {}).get('戏份') != '动物']
    for i, b in enumerate(S):
        a, t = S[i - 1] if i else None, f"第 {b['镜']} 镜"
        big, need = [k for k, w in b['人'].items() if not w.startswith('只见')], []
        for o, x in P['道具'].items():
            if x.get('大小') != '家具' or not (o in b['物'] or x['名'] in P['场景'].get(b['场景'], {}).get('地点', '')):
                continue
            now[o] = v = b['物'].get(o, now.get(o))
            if not big or v is None:
                continue
            on = crew.setdefault((o, v), list(big))
            on += [k for k in big if x['名'] in b['人'][k] and k not in on]
            here = [k for k in folk(on) if k in big]
            # 吃过亏：《好豆》五个人一条船，五镜只画一两个，单子写了“在画面外”就放行，观众以为船上没人了
            if b['景别'] != '特' and b['类'] != '空镜' and len(here) * 2 <= len(folk(on)):
                B(f"{t}: {x['名']}上有 {len(folk(on))} 个人，只画了 {len(here)} 个；写“在画面外”观众看不见，把人补进背景")
            need += on
        if a and len(big) > 1 and b['景别'] in '中全' and all(a[x] == b[x] for x in ('场景', '段', '色')):
            need += [k for k in a['人'] if not hand(a, k)]
        there = lambda k, s: k in s['人'] or any(x['谁'] == k for x in s['台词'])
        j = lambda k: at.get(b.get('不在', {}).get(k), -99)
        if gone := [k for k in dict.fromkeys(need) if not there(k, b) and not (0 < abs(i - j(k)) <= 4 and there(k, S[j(k)]))]:
            B(f"{t}: {'、'.join(map(name, gone))}该在这儿却没画，观众不知道去哪了；补进画面，或写 不在: {{{gone[0]}: 镜号}}，指到前后 4 镜里看得见、听得见他的那一镜")
        for k in b['人']:
            if hand(b, k) and name(k) not in b['因'] + b['果'] + b['然']:
                B(f"{t}: 只拍手，因果然里没写是{name(k)}的手，观众不知道轮到谁了")
        for x in b['台词']:
            if w := re.search(PAST, x['说']):    # 吃过亏：夜里撞见偷豆的是渔父，早上问“昨晚的豆”的是六一公公
                j = at.get(x.get('指'), 99)
                if j >= i or x['谁'] not in S[j]['人']:
                    B(f"{t}: {name(x['谁'])}说“{x['说']}”，可{w[0]}那一镜里没有{name(x['谁'])}，观众会以为换了个人；写 指: 镜号，那一镜要有这个人露面")
        if a and (a['段'] != b['段'] or a['色'] != b['色']):
            c = b.get('接') or []
            if len(c) != 3 or c[0] not in ('所以', '但是'):
                B(f"{t}: 换地方、换时间了，没写上一场怎么引出来的；写 接: [所以/但是, 镜号, 那一镜里的原话]，只说得出“然后”就是断了")
            elif (j := at.get(c[1], 99)) >= i or len(plain(c[2])) < 4 or c[2] not in '\n'.join(
                    [x['说'] for x in S[j]['台词']] + [S[j][x] for x in ('起手', '动作', '收尾', '背景线')]):
                B(f"{t}: 接戏的原因“{c[2]}”，第 {c[1]} 镜里看不见也听不见")
    n = collections.Counter(k for s in S for k in s['人'])
    side = [k for k in folk(R) if R[k]['戏份'] != '主角' and R[k].get('性别') and R[k]['岁'] >= 14 and not R[k].get('不能合并')]
    for a, b in itertools.combinations(side, 2):
        if sort(R[a]) == sort(R[b]) and abs(R[a]['岁'] - R[b]['岁']) <= 10 and min(n[a], n[b]) <= 2:
            B(f"{name(a)}和{name(b)}都是{sort(R[a])}，有一个只露面一两次，观众会当成同一个人；合并成一个，前面露面、后面再用，或写 不能合并: 理由")


def side_of(text, sky):
    """“傍晚太阳在右后方；半夜月亮在右上” → 太阳 {'右后'}"""
    return {m for part in re.split('[；，加]', text) if sky in part for m in re.findall('[左右][前后上]', part)}


def heard(D, s):
    """挑好的录音在这一镜里说到第几秒：开头空 0.5 秒（画外的不空），两句之间空 0.6 秒，和 reel 摆的一样。"""
    d = []
    for i in range(len(s['台词'])):
        if w := voice_of(D, s, i):
            with wave.open(w) as h:
                d.append(h.getnframes() / h.getframerate())
    return lead(s) + sum(d) + .6 * (len(d) - 1) if d else 0


def marks(name, zh, en, words, B):
    """中文设定写了、英文出图词没写的，模型不可能知道。一条对一条查。"""
    if len(en or []) != len(zh):
        return B(f'{name}: 记号词要和记号一样多，一条对一条（出图词里的英文原话）')
    for a, b in zip(zh, en):
        if b not in words:
            B(f'{name}: “{a}”没写进出图词（找不到 {b}）')


def undrawn(P, S, D):
    """这些镜头里，哪些人、物、场景没有设定图，哪些镜头没有关键帧。空着才许花钱。"""
    out = []
    for g, k in (('角色', '人'), ('道具', '物'), ('场景', None)):
        used = dict.fromkeys(x for s in S for x in (s[k] if k else [s['场景']]))
        miss = [P[g][x].get('名', x) for x in used if not (P[g][x].get('设定图') and os.path.exists(os.path.join(D, P[g][x]['设定图'])))]
        if miss:
            out.append(f"{g}没有设定图: {' '.join(miss)}")
    miss = [str(s['镜']) for s in S if not key_of(D, s)]
    mute = [f"{s['镜']:02d}_{i + 1}" for s in S for i in range(len(s['台词'])) if not voice_of(D, s, i)]
    return out + ([f"没有关键帧的镜头: {' '.join(miss)}"] if miss else []) + ([f"没有挑好的台词: {' '.join(mute)}（放 sound/选用/）"] if mute else [])


VAGUE = '没问题|应该|差不多|大概|可能|似乎|好像|看不清|不确定|拿不准'


def ask(P, s, D):
    """一张图要答的问题。每条只问一件事，答“过”就是画对了。"""
    R, c, q = P['角色'], P['场景'][s['场景']], []
    folk = [k for k in s['人'] if R[k]['戏份'] != '动物' and not s['人'][k].startswith('只见')]
    q.append(f"近处正好 {len(folk)} 个人" + (f"：{'、'.join(R[k]['名'] for k in folk)}，没有多的、没有画两遍的" if folk else '，没有露出脸，也没有多的手') + '；远处只许有小影子，看得清五官的就算近处的人')
    for k, w in s['人'].items():
        r = R[k]
        q.append(f"{r['名']}的位置：{w}")
        if hand(s, k):
            q.append(f"{r['名']}的手像 {r['岁']} 岁人的手，大小、粗细都像；袖子是 {r['衣服词'].split(',')[0]}")
        elif r['戏份'] == '动物':
            q.append(f"{r['名']}和设定图（{r.get('设定图')}）一样：{r['轮廓']}；{r['长相词']}")
        else:
            q += [f"{r['名']}一眼认得出：{r['轮廓']}", f"{r['名']}从头到脖子放大逐样数，头发从根到梢一个颜色：{r['长相词']}",
                  f"{r['名']}的衣服放大逐件数，颜色一件件对，小花纹数个数，多一个、少一个都算错（只算露出来的）：{r['衣服词']}",
                  f"{r['名']}和设定图（{r.get('设定图')}）并排比形状：补丁、口袋是方是圆，辫子朝上还是朝下，扣子、头绳在哪，都一个样，不是只有颜色对"]
            q += [f"{r['名']}身上的小记号（第 {x['镜']} 镜写过“{x['惊喜']}”），这一镜只要露出那个地方就得有，而且一样" for x in P['分镜']
                  if x['镜'] != s['镜'] and r['名'] in x.get('惊喜', '') and re.search('袖|扣|鞋|衣|裤|裙', x['惊喜']) and not re.search('脱下|放着|叠|搭着|并得', x['惊喜'])]    # 脱下来放着的不算穿在身上
            q += [] if 'painted' in r['长相词'] else [f"{r['名']}看着就是 {r['岁']} 岁"]    # 画了脸谱看不出岁数
    tall = sorted(folk, key=lambda k: -R[k]['身高'])
    if len({R[k]['身高'] for k in tall}) > 1:
        q.append('高矮对（算上蹲、坐、远近）：' + ' > '.join(R[k]['名'] for k in tall))
    if folk:
        q += ['每个人坐着、站着的地方说得通，脚下有东西，船没认错', '每张脸都是简单的卡通脸，不写实、不立体，几个人像一个人画的']
    if s['人']:
        q.append('每只手五根手指，胳膊和腿接对地方，左右没反（手指互相挡住不算错，写明挡住几根）')
    for k, v in s['物'].items():
        o = P['道具'][k]
        q += [f"{o['名']}现在是“{v}”"] + [f"{o['名']}：{m}（那一头在画外、被挡着，答“挡住”，写明在画外还是被什么挡）" for m in o['记号']]
        q.append(f"{o['名']}和设定图（{o.get('设定图')}）并排，顺着边从头看到尾：每种颜色只涂在该涂的那一段，没涂过界、没染到旁边")
        if re.search('把手|耳朵|提手|柄|盖', ''.join(o['记号'])):    # 吃过亏：第 24 镜灯笼在台阶上，竹把手拆下来平放在旁边
            q.append(f"{o['名']}是完整一件：把手、耳朵、绳子都还连在上面，没有拆散了搁在旁边的零件")
        q.append(f"{o['名']}头尾、正反没颠倒，每样记号都在该在的那一头" if o['大小'] == '家具' else f"{o['名']}看得见是谁拿着，或稳稳搁在什么上，不是凭空立着、吊着")
    q += [f"背景有：{m}，而且只有该有的个数（和设定图 {c.get('设定图')} 比；在画外的答“挡住”，写明在哪边画外）" for m in c['记号物']]
    q.append('东西大小说得通：拿它旁边的人、旁边的台阶（一级约 15 厘米）换算，不拿远处的门窗比；同一件东西和前后镜一样大（碗宽÷脸宽、炉口÷碗宽，写出比值，前后差三成以上算错；离镜头远近不同的先折算）')
    if re.search('热气|烟|火|冒气|蒸', s['起手'] + s['动作'] + s['背景线'] + s['果'] + ''.join(s['物'].values())):    # 吃过亏：第 27 镜的热气画成三根笔直的光柱
        q.append('热气和烟从热的东西上冒出来，弯弯地往上飘，越高越淡越散；不是笔直的光柱、硬边的管子')
    q += [f"东西的方位对得上（按这一镜的机位换算）：{c['平面图']}", f"光的来处对（先写画面里最亮的在哪边，再对）：{P['色彩'][s['色']]['主光']}；影子都在另一边"]
    if P['色彩'][s['色']]['档'] == '夜' and '月' in P['色彩'][s['色']]['主光'] + c['平面图'] + c['主光']:    # 吃过亏：22 镜转到船对面拍，月影跟着背景一起翻了过来，写“换算后还是那边”就放过了
        q.append('月影对得上：水里的月光正好在月亮底下；镜头转到对面、背对着月亮，天上和水面都不许再有月亮和月光')
    q += [f"这张图正是开头那一下，手真的到了该到的地方（说捂嘴就捂在嘴上）：{s['起手']}", f"从这张图接得下去，没被挡住、没提前做完：{s['动作']}"]
    q += [f"藏着的小东西在：{s['惊喜']}"] if s.get('惊喜') else []
    q += ['没有悬空、穿过去、重复或说不清是什么的东西（说“多了东西”之前，先查单子的惊喜和背景线）',
          '整张从左到右扫一遍：没有补过的糊痕、直直的接缝和方块边，没有像手机图标的小符号', '大块的墙、布、水面、木板、衣服放大看：砖缝、褶子、波纹、木纹一路连着，没有哪块突然变成光溜溜的一片平色，没有断在半路的黑线，也没有锯齿边；人的脖子、胳膊、衣服边上也没有乱糟糟的锯齿线',
          '门窗、船、衣服这些有颜色的东西，沿着边放大 4 倍走一圈：颜色正好停在墨线上，墙上水上没有溢出的碎点和彩边；被叶子、脚、篷柱挡着的那几截也是同一个颜色，没有露出一小段别的漆',
          '最小的几样（头上的花、扣子、发簪、远处的脸）放大 4 倍看：认得出是什么，颜色对，不是一团白点或糊点；远处的小人也不能少了辫子、缺牙这些记号，说拿着东西的手要真握在上面',
          '没有字、水印和边框，头发高光、布纹、木纹里也没有像字的碎笔画', '平涂、细墨线、硬边影子，没有立体感和照片感']
    return q + ask_link(P, s, D)


def ask_link(P, s, D):
    """接戏：和前面的镜头并排放着，一样一样比。笼统问一句“像不像同一个地方”，谁都会答像。"""
    R, q, past = P['角色'], [], [x for x in P['分镜'][:[x['镜'] for x in P['分镜']].index(s['镜'])] if key_of(D, x)]
    for k in s['人']:
        old = [x for x in past if k in x['人'] and x['人'][k].startswith('只见') == s['人'][k].startswith('只见')]
        if old:
            q.append(f"{R[k]['名']}和第 {old[-1]['镜']} 镜并排比：发型、哪边戴花哪边松了、衣服、鞋都一样；只长在一边的（一只耳朵、一块补丁）还在他自己的那一边；变了的，单子里写过为什么")
    old = [x for x in past if x['场景'] == s['场景']]
    if not old:
        return q
    a = old[-1]
    n = f"和第 {a['镜']} 镜并排比："
    q.append(f"{n}{'、'.join(P['场景'][s['场景']]['记号物'])}，还是原来那几样，样式、个数、在哪一边都对得上（机位变了先换算）")
    if a['段'] == s['段']:
        if a['色'] == s['色']:
            q.append(n + '月亮、太阳和最亮的灯在同一边，天色一样')
        q.append(n + '搁着的桶、衣服、碗、灯，停着的船，都在原处、一样大；挪了、没了的，单子里写过谁动的')
        gone = [R[k]['名'] for k in a['人'] if k not in s['人'] and not a['人'][k].startswith('只见')]
        q += [f"{n}{'、'.join(gone)}这一镜没画：只看前后几镜，观众也知道人在哪（剧本里写了去哪不算数）"] if gone else []
    return q + [n + '像同一支笔画的，线条粗细、脸、颜色都一样']


def ask_set(P, g, k):
    """设定图也要审：它错了，后面每一镜都跟着错。"""
    x = P[g][k]
    # 单子没写的，后面每一镜都没人问，丢了、多了、变色了也抓不到
    back = '反着对：盖住单子先看图，把显眼的、会反复出现的一样样念出来（扣子、口袋、系带、鞋袜、补丁、门边贴的、墙上挂的），房子几间、门几扇、窗几扇也数出来，单子里每样都有；没写的先补进单子，再回头查每一镜'
    if g == '角色':
        return [back, f"长相逐样对：{x['长相词']}", f"衣服逐件对：{x['衣服词']}", f"轮廓认得出：{x['轮廓']}", '卡通脸，平涂细线，不写实、不立体']
    return [back] + [f"看得见，照原话和图对，意思差一点也填错：{m}" for m in x['记号' if g == '道具' else '记号物']] + (
        ['大小对：' + x['尺寸']] if g == '道具' else ['东西的方位对：' + x['平面图'], '和道具设定图并排：同一样东西，颜色涂到哪儿为止、记号在哪，两张一样（没有同样的东西就写“没有”）'])


def ask_clip(P, s):
    R = P['角色']
    q = [f"起手演了：{s['起手']}", f"动作演完整了，幅度看得清：{s['动作']}", f"收尾演到了，但整个画面没有定格：{s['收尾']}", f"背景也在动：{s['背景线']}",
         '头、中、尾三格的人是同一个人，扣子、口袋、花纹、鞋没有多出来、少掉、变颜色（手挪开才露出来的，先对设定图再说）', '人和东西的个数从头到尾没变，主角和主角坐的船没有被别的东西盖住、穿过去、换掉', '手指、胳膊没有变形或多出来', '脚和坐的地方没有打滑',
         '没有超过 1 秒的死画面', *([f"最后 3 秒一个个点名看：{'、'.join(R[k]['名'] for k in s['人'])}都还在动（眨眼、嚼、呼吸、晃），热气和水面也没停；谁定住了写第几秒"] if s['人'] else []), '画风没漂：一直是平涂细线，没变立体或写实', '没有冒出字幕和字，头发高光、布纹里也没有像字的碎笔画']
    if any(w in s['动作'] + s['收尾'] for w in ('吸气', '吸一口', '闻')):
        q.append('吸气、闻味道时是闭着嘴用鼻子的，不像打哈欠')
    if re.search('灯|烛', s['动作'] + s['收尾'] + s['背景线'] + ''.join(P['道具'][k]['名'] for k in s['物'])):
        q.append('灯笼、蜡烛从第一格亮到最后一格（单子写了灭的除外）')
    for x in s['台词']:
        r = R[x['谁']]
        if x.get('画外'):
            q.append(f"“{x['说']}”是画面外传来的：听得清，画里没有人跟着张嘴")
            continue
        q += [f"{r['名']}说“{x['说']}”，字都对，嘴对得上，别人没张嘴", f"{r['名']}一听就是 {r['岁']} 岁的{sort(r)}，是动画角色声，不像真人聊天",
              f"“{x['说']}”的情绪、语气、快慢都对：{x['情绪']}；{x['语气']}；{x['节奏']}"]
    return q


def film_of(P, D):
    """整片：剪好了看成片，没剪好看预演。"""
    return next((p for p in (os.path.join(D, x) for x in (P.get('成片'), 'out/动态分镜.mp4') if x) if os.path.isfile(p)), None)


def ask_film(P):
    """整片连着看才抓得到的毛病。找没看过原著、没看过剧本的人看，逐镜审一百遍也看不出来。"""
    R, S = P['角色'], P['分镜']
    name = lambda k: R[k]['名']
    q = ['不看剧本，只看片子，说得出：谁想要什么、什么拦着、最后怎么成的', '每换一次地方或时间，都接得上“所以”或“但是”，没有哪一处只能说“然后”',
         '没有两个人会被当成一个人，也没有一个人被当成两个', '一句台词都没有的地方也看得懂；停下来的地方有人在动、有心事，不是干等']
    for s in S:
        t = f"第 {s['镜']} 镜"
        q += [f"{t}为什么到了这儿，看得见、听得见：“{s['接'][2]}”"] if s.get('接') else []
        q += [f"{t}数人头：{'、'.join(map(name, s['不在']))}没画，观众从前后镜头知道在哪"] if s.get('不在') else []
        q += [f"{t}的{name(x['谁'])}和第 {x['指']} 镜的{name(x['谁'])}截出脸来并排比，是同一个人" for x in s['台词'] if x.get('指')]
    return q


def ask_voice(P, s, i):
    """一句配音要答的问题。要用耳朵听，机器只能先筛掉明显错的。"""
    x = s['台词'][i]
    r = P['角色'][x['谁']]
    q = [f"字都对，没吞字没多字：{x['说']}", f"闭上眼听，就是 {r['岁']} 岁的{sort(r)}，不会听成{sort({**r, '性别': '女' if r['性别'] == '男' else '男'})}",
         f"情绪听得出来：{x['情绪']}", f"语气对：{x['语气']}", f"快慢和停顿对：{x['节奏']}",
         '响的程度配得上情绪：安慰人、自言自语、说悄悄话的，不能像在喊口号',
         '前半句和后半句一样稳：没有说到一半突然变高、变响',
         '是日漫中文配音那种动画角色声，不像真人聊天，也不像念稿子', '听着舒服：不尖、不傻、不油、不故意卖萌', '头尾没切掉字，没有杂音和怪气声']
    mine = sum(y['谁'] == x['谁'] for z in P['分镜'] for y in z['台词'])
    return q + ([f"和{r['名']}的另外 {mine - 1} 句连着听，是同一个人"] if mine > 1 else [])


def voice_of(D, s, i):
    p = os.path.join(D, 'sound', '选用', f"{s['镜']:02d}_{i + 1}.wav")
    return p if os.path.exists(p) else None


def clip_of(D, s):
    return next((p for p in (os.path.join(D, d, f"{s['镜']:02d}.mp4") for d in ('shots', 'video')) if os.path.exists(p)), None)


def same_hand(a, b):
    """画的和审的是不是同一个人。只看名字：空值直接不算过；大小写、空格、标点不同，或只多个后缀，都算同一个。"""
    a, b = (re.sub(r'[\W_]', '', x or '').casefold() for x in (a, b))
    if not a or not b:
        return True
    return a in b or b in a


def audit(P, S, D, only=''):
    """问题写进 审查.json（only='设·' 只管设定图），返回没过的：{'05': [...], '11声1': [...], '21片': [...], '设·小禾': [...]}。东西一换，旧答案全作废。"""
    path = os.path.join(D, '审查.json')
    old = json.load(open(path, encoding='utf8')) if os.path.exists(path) else {}
    out, jobs = {}, []
    for g, f in (('角色', '人'), ('道具', '物'), ('场景', None)):
        for k in dict.fromkeys(x for s in S for x in (s[f] if f else [s['场景']])):
            p = os.path.join(D, P[g][k].get('设定图') or '没有')
            jobs.append(('设·' + P[g][k].get('名', k), p if os.path.exists(p) else None, ask_set(P, g, k)))
    for s in S:
        no = f"{s['镜']:02d}"
        jobs += [(no, key_of(D, s), ask(P, s, D)), (no + '片', clip_of(D, s), ask_clip(P, s))] + [
            (f'{no}声{i + 1}', voice_of(D, s, i), ask_voice(P, s, i)) for i in range(len(s['台词']))]
    jobs.append(('全片', film_of(P, D), ask_film(P)))
    for k, p, q in jobs:
        if not p or not k.startswith(only):
            continue
        with open(p, 'rb') as f:
            md5 = hashlib.md5(f.read()).hexdigest()
        had = old[k] if old.get(k, {}).get('指纹') == md5 else {}
        now = {x: had.get('问', {}).get(x, {'答': '', '看到': ''}) for x in q}
        by, eye = had.get('谁画的', ''), had.get('谁审的', '')
        old[k], out[k] = {'指纹': md5, '谁画的': by, '谁审的': eye, '问': now}, []
        if not (by or '').strip() or not (eye or '').strip():
            out[k].append(('谁画的、谁审的', f'画：{by or "没写"}，审：{eye or "没写"}。两个都要写，不能为空'))
        elif same_hand(by, eye):
            out[k].append(('谁画的、谁审的', f'画：{by}，审：{eye}。两个不能是同一个人'))
        same = collections.Counter(a['看到'].strip() for a in now.values())
        for x, a in now.items():
            saw = a['看到'].strip()
            # 只写“过”，或写“应该没问题”这种没看清的话，或一句话抄三遍以上，不算审过
            if a['答'] not in ('过', '挡住', '小瑕疵') or len(saw) < 2 or a['答'] == '过' and (re.search(VAGUE, saw) or same[saw] > 2):
                out[k].append((x, saw if a['答'] == '错' else None))
        if k.isdigit():    # 吃过亏：尺子是单独的程序，忘了跑，第 12 镜偏暗偏艳一天没人发现
            import check_stills
            s = next(s for s in S if s['镜'] == int(k))
            out[k] += [('机器量的颜色', w) for w in check_stills.one(p, P['色彩'][s['色']]['档'] == '夜')]
        if re.search(r'声\d+$', k):   # 音高、男女、快慢机器先量，量出错的听着再好也不算过
            import ear
            s = next(s for s in S if k.startswith(f"{s['镜']:02d}"))
            x = s['台词'][int(k[3:]) - 1]
            out[k] += [('机器量的', w) for w in ear.wrong(P['角色'][x['谁']], ear.measure(ear.load(p), x['说']), x['节奏'][0])]
    # 同一道题，三张图以上答得一字不差：是抄的，不是一张张看的
    copied = collections.Counter((x, a['看到'].strip()) for b in old.values() for x, a in b['问'].items() if a['答'] == '过')
    for k in out:
        out[k] += [(x, '和别的图一字不差，重新看这一张再写：' + a['看到']) for x, a in old[k]['问'].items()
                   if a['答'] == '过' and copied[x, a['看到'].strip()] > 2 and x not in [q for q, _ in out[k]]]
    with open(path, 'w', encoding='utf8') as f:
        json.dump(dict(sorted(old.items())), f, ensure_ascii=False, indent=1)
    return out


def locked(P, s, D):
    """这一镜的上一关哪里没过。空着才给出图词。"""
    no = [f'{k[2:]} {len(x)} 条' for k, x in audit(P, [s], D, '设·').items() if x]
    return [x for x in undrawn(P, [s], D) if '没有设定图' in x] + ([f"设定图没审过: {'、'.join(no)}（先跑 audit，把答案写进 审查.json）"] if no else [])


def tiles(D, s):
    """切成四块放大，手指和缺口在整张图里看不清。"""
    from PIL import Image
    im, d = Image.open(key_of(D, s)).convert('RGB'), os.path.join(D, '审查图')
    os.makedirs(d, exist_ok=True)
    w, h = im.size
    for i, (x, y) in enumerate(((0, 0), (.45, 0), (0, .45), (.45, .45)), 1):
        im.crop((int(x * w), int(y * h), int((x + .55) * w), int((y + .55) * h))).resize((int(1.1 * w), int(1.1 * h))).save(os.path.join(d, f"{s['镜']:02d}_{i}.png"))


def waste(P, S):
    """止损：上一条没看完不买下一条；同一个动作废了两条，就得换动作。记录: 镜 动作 秒 积分 能用秒（没看写 null）"""
    out = []
    for s in S:
        had = [x for x in P['花费']['记录'] if x['镜'] == s['镜']]
        if any(x['能用秒'] is None for x in had):
            out.append(f"第 {s['镜']} 镜上一条还没审，先审再买")
        if sum(x['能用秒'] == 0 and x['动作'] == s['动作'] for x in had) >= 2:
            out.append(f"第 {s['镜']} 镜同一个动作已经废了两条，换个简单动作，或拆成两镜")
    return out


def blank(P, D):
    """给别人盲审用的空白卷：题是现在的，图是现在的，看不到我们自己写过什么。"""
    audit(P, P['分镜'], D)
    J = json.load(open(os.path.join(D, '审查.json'), encoding='utf8'))
    for b in J.values():
        b.update(谁审的='', 问={x: {'答': '', '看到': ''} for x in b['问']})
    with open(os.path.join(D, '盲审卷.json'), 'w', encoding='utf8') as f:
        json.dump(J, f, ensure_ascii=False, indent=1)
    return os.path.join(D, '盲审卷.json')


def take(P, D, path):
    """收卷。图或题对不上现在的，一律不收：吃过亏，别人拿旧图旧单子审，挑出来的一大半是已经改过的。"""
    audit(P, P['分镜'], D)
    J, G, no = json.load(open(os.path.join(D, '审查.json'), encoding='utf8')), json.load(open(path, encoding='utf8')), []
    # 吃过亏：一份 1263 题的卷子，1174 题是一组粘同一句话，全收了进来，把认真写的答案盖掉了
    pasted = lambda g: max(collections.Counter(a['看到'].strip() for a in g['问'].values() if a['答'] == '过').values(), default=0)
    for k, b in J.items():
        g = G.get(k) if isinstance(G, dict) else None
        if not isinstance(g, dict) or g.get('指纹') != b['指纹'] or set(g.get('问', {})) != set(b['问']):
            no.append(f'{k}: 没有这一组，或审的不是现在这张图、这份题')
        elif not g.get('谁审的') or same_hand(b['谁画的'], g['谁审的']):
            no.append(f'{k}: 没写谁审的，或审的就是画的人')
        elif (n := pasted(g)) > 2:
            wrong = [f"{x[:24]}：{a['看到']}" for x, a in g['问'].items() if a['答'] == '错']
            no.append(f'{k}: 一句话粘了 {n} 题，“过”不算数，整组重审' + (f"；它报的错还是要去核实：{'；'.join(wrong)}" if wrong else ''))
        else:
            b.update(谁审的=g['谁审的'], 问=g['问'])
    with open(os.path.join(D, '审查.json'), 'w', encoding='utf8') as f:
        json.dump(J, f, ensure_ascii=False, indent=1)
    return no


def stuck(P, S, D):
    """还拦着不让花钱的组。用户亲口说能出片了（花费.放行 写 谁、日期、原话），没答完、没换人审就不再拦；真看出来的错、机器量不过的照拦。"""
    ok = all((P['花费'].get('放行') or {}).get(k) for k in ('谁', '日期', '原话'))
    real = lambda x: not ok or x[1] is not None and x[0] != '谁画的、谁审的'
    return [k for k, x in audit(P, S, D).items() if not re.match(r'\d+片', k) and any(map(real, x))]


def quote(P, S):
    by = {}
    for s in S:
        m, r = RATE[s['难度']]
        a = by.setdefault(m, [0, 0, 0])
        a[0] += 1
        a[1] += make(s)
        a[2] += make(s) * r
    t = sum(a[2] for a in by.values())
    return by, t


def card(P, s, path):
    from PIL import Image, ImageDraw, ImageFont
    font = next((f for f in ('/System/Library/Fonts/STHeiti Medium.ttc', '/System/Library/Fonts/PingFang.ttc') if os.path.exists(f)), None)
    ft = (lambda z: ImageFont.truetype(font, z)) if font else ImageFont.load_default
    im = Image.new('RGB', (1280, 720), (70, 78, 104) if P['色彩'][s['色']]['档'] == '夜' else (206, 196, 172))
    d, ink = ImageDraw.Draw(im), (245, 240, 225) if P['色彩'][s['色']]['档'] == '夜' else (50, 45, 40)
    d.text((60, 50), f"{s['镜']:02d}  {s['段']}  {size_name(s)}  {s['秒']} 秒", ink, ft(40))
    says = ' '.join(f"{P['角色'][x['谁']]['名']}：{x['说']}" for x in s['台词'])
    arrow = {'左': '← ', '右': '→ '}.get(s.get('动向', '')[:1], '')
    for i, l in enumerate([arrow + '因为 ' + s['因'], '所以 ' + s['果'], '然后 ' + s['然'], says]):
        for j in range(0, len(l), 27):
            d.text((60, 190 + 110 * i + 46 * (j // 27)), l[j:j + 27], ink, ft(40))
    im.save(path)


def key_of(D, s):
    for e in ('png', 'jpg'):
        p = os.path.join(D, 'key', f"{s['镜']:02d}.{e}")
        if os.path.exists(p):
            return p


def reel(P, D):
    out = os.path.join(D, 'out', '动态分镜.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory() as T:
        cmd, tag = ['ffmpeg', '-v', 'error', '-y'], ''
        for i, s in enumerate(P['分镜']):
            p = key_of(D, s)
            if not p:
                p = os.path.join(T, f'{i}.png')
                card(P, s, p)
            cmd += ['-loop', '1', '-framerate', '24', '-t', str(s['秒']), '-i', p]
            tag += f'[{i}:v]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,setsar=1,format=yuv420p[v{i}];'
        n = len(P['分镜'])
        tag += ''.join(f'[v{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=0[v]'
        # 挑好的台词（sound/选用/镜号_第几句.wav）按镜头放进去：第一句晚 0.5 秒，后面的接着上一句隔 0.6 秒
        t0, k, snd = 0, n, []
        for s in P['分镜']:
            at = t0 + lead(s)
            for j in range(1, len(s['台词']) + 1):
                w = os.path.join(D, 'sound', '选用', f"{s['镜']:02d}_{j}.wav")
                if os.path.exists(w):
                    cmd += ['-i', w]
                    # 几个字的短句过了 loudnorm 会丢时间戳，延后之后要重新计时
                    snd.append(f'[{k}:a]loudnorm=I=-17:TP=-2,aresample=48000,adelay={int(at * 1000)}:all=1,asetpts=N/SR/TB[a{k}]')
                    with wave.open(w) as h:
                        at += h.getnframes() / h.getframerate() + .6
                    k += 1
            if heard(D, s) > room(s):
                print(f"提醒：第 {s['镜']} 镜的台词比镜头长，放不下")
            t0 += s['秒']
        if snd:
            tag += ';' + ';'.join(snd) + ';' + ''.join(f'[a{i}]' for i in range(n, k)) + f'amix=inputs={k - n}:normalize=0,apad=whole_dur={t0}[a]'
            cmd += ['-map', '[a]']
        subprocess.run(cmd + ['-filter_complex', tag, '-map', '[v]', '-r', '24', '-c:v', 'libx264', '-preset', 'veryfast', out], check=True)
    return out


def book(P, D):
    from io import BytesIO
    from PIL import Image
    e = lambda x: html.escape(str(x))

    def pic(p, alt):   # 图直接塞进网页，发给谁都打得开；点一下放大
        if not p or not os.path.exists(p):
            return '<div class="no">还没画</div>'
        im = Image.open(p).convert('RGB')
        im.thumbnail((1280, 1280))
        b = BytesIO()
        im.save(b, 'WEBP', quality=80)
        return f'<button class="z"><img alt="{e(alt)}" src="data:image/webp;base64,{base64.b64encode(b.getvalue()).decode()}"></button>'

    def play(p):   # 压成小音频塞进网页，点一下就能听
        if not p:
            return ''
        a = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-af', 'loudnorm=I=-17:TP=-2', '-ar', '44100', '-b:a', '96k', '-f', 'mp3', '-'], capture_output=True, check=True).stdout
        return f'<audio controls preload="none" src="data:audio/mpeg;base64,{base64.b64encode(a).decode()}"></audio>'
    S, bar = P['分镜'], ''
    for m in P['导演']['情绪']:
        sec = sum(s['秒'] for s in S if s['镜'] in m['镜'])
        use = {}
        for s in S:
            if s['镜'] in m['镜']:
                use[s['色']] = use.get(s['色'], 0) + s['秒']
        c = P['色彩'][max(use, key=use.get)]   # 这一段里占时间最长的那套颜色
        bar += (f'<div style="flex:{sec}"><i style="margin-top:{(10 - m["强度"]) * 9}px;height:{m["强度"] * 9}px;background:{c["块"][2]}"></i>'
                f'<u style="background:{c["块"][0]}"></u><u class="b" style="background:{c["块"][1]}"></u><b>{e(m["段"])}</b><small>{e(m["感觉"])}</small></div>')
    sheets = {}   # 几个角色共用一张设定图，图注把名字都写上
    for g in ('角色', '道具', '场景'):
        for k, x in P[g].items():
            if x.get('设定图'):
                sheets.setdefault(x['设定图'], []).append(x.get('名', k))
    sheet = ''.join(f'<figure>{pic(os.path.join(D, x), "、".join(n))}<figcaption>{e("、".join(n))}</figcaption></figure>' for x, n in sheets.items())
    who = ''.join(f'<li><span style="background:{r["主色"]}"></span><b>{e(r["名"])}</b> {r["岁"]} 岁。{e(r["轮廓"])}。{e(r["小毛病"])}</li>' for r in P['角色'].values())
    thing = ''.join(f'<li><b>{e(o["名"])}</b> {e(o["尺寸"])}。{e("、".join(o["记号"]))}。状态：{e(" → ".join(o["状态"]))}</li>' for o in P['道具'].values())
    rows, nav, t, seg = '', '', 0, None
    for s in S:
        if s['段'] != seg:
            seg = s['段']
            nav += f'<a href="#s{s["镜"]}">{e(seg)}</a>'
            rows += ('</div>' if rows else '') + f'<h3 class="g" id="s{s["镜"]}">{e(seg)}</h3><div class="sh">'
        says = ''.join(f'<p class="t">{e(P["角色"][x["谁"]]["名"])}：{e(x["说"])}</p><p class="s">{e(x["情绪"])}。{e(x["语气"])}。{e(x["节奏"])}。</p>{play(voice_of(D, s, i))}' for i, x in enumerate(s['台词']))
        cap = f"第 {s['镜']} 镜：{s['果']}"
        rows += (f'<article>{pic(key_of(D, s), cap)}<h4>{s["镜"]}<small>{t:.1f} 秒起，{s["秒"]} 秒 · {e(size_name(s))} · 难度{e(s["难度"])}</small></h4>'
                 f'<p>因为{e(s["因"])}，所以{e(s["果"])}，然后{e(s["然"])}。</p>'
                 f'<p class="s">听见：{e(s["底"])}；{e("、".join(s["点"]))}</p>' + says + '</article>')
        t += s['秒']
    rows += '</div>'
    film = os.path.join(D, 'out', '动态分镜.mp4')
    if os.path.exists(film):
        with open(film, 'rb') as f:
            film = f'<h2 id="film">先看预演</h2><video controls playsinline preload="metadata" src="data:video/mp4;base64,{base64.b64encode(f.read()).decode()}"></video><p><small>画面还不会动，只看顺序、长短和台词；还没有配乐和环境音。</small></p>'
        nav = '<a href="#film">预演</a>' + nav
    else:
        film = ''
    mu = P['配乐']
    quiet = '；'.join(e(x) if isinstance(x, str) else f'{x[0]:g}～{x[1]:g} 秒不放音乐' for x in mu['静默'])
    lst = lambda xs, f: ''.join(f'<li>{f(x)}</li>' for x in xs)
    q, pt = quote(P, S)
    A, four = P['改编'], P['四句话']
    page = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(P["片名"])} 制片本</title><style>
body{{margin:0;background:#f7f1e3;color:#2e2a26;font:16px/1.7 "PingFang SC",sans-serif}}main{{max-width:1080px;margin:auto;padding:48px 20px}}
h1{{font-size:44px;margin:0}}h2{{margin:56px 0 12px;font-size:24px}}ul{{padding-left:20px}}small{{color:#6d6459}}
.bar{{display:flex;gap:3px;align-items:flex-start}}.bar div{{min-width:0;display:flex;flex-direction:column}}.bar i{{display:block}}.bar u{{height:34px}}.bar u.b{{height:16px}}.bar small{{line-height:1.35;font-size:12px}}
.who{{list-style:none;padding:0;columns:2 320px}}.who li{{break-inside:avoid;margin-bottom:8px}}.who span{{display:inline-block;width:14px;height:14px;border-radius:50%;margin-right:8px;box-shadow:0 0 0 1px #0004}}
.set,.sh{{display:grid;gap:20px;grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}}img{{width:100%;display:block;border-radius:6px}}.no{{padding:24px;background:#e9dfc8}}
article{{background:#fffaf0;border-radius:8px;padding:14px}}h4{{margin:8px 0 4px;font-size:22px}}h4 small{{font-size:13px;font-weight:400;margin-left:10px}}.g{{margin:32px 0 12px;font-size:19px}}
nav{{position:sticky;top:0;z-index:1;display:flex;gap:6px 18px;flex-wrap:wrap;padding:10px 20px;background:#f7f1e3;border-bottom:1px solid #d9ccb0}}nav a{{color:#2e2a26}}[id]{{scroll-margin-top:84px}}audio{{width:100%;height:36px}}video{{width:100%;display:block;border-radius:6px;background:#000}}
.z{{all:unset;display:block;width:100%;cursor:zoom-in}}.z:focus-visible{{outline:3px solid #a2411f;outline-offset:2px}}figure{{margin:0}}figcaption{{font-size:14px;color:#6d6459;margin-top:4px}}
dialog{{border:0;padding:0;background:#1d1a17;color:#f7f1e3;max-width:96vw;border-radius:8px}}dialog::backdrop{{background:#000c}}dialog img{{width:auto;max-width:96vw;max-height:82vh;margin:auto}}dialog p{{margin:0;padding:10px 16px;display:flex;gap:10px;align-items:center}}dialog span{{flex:1}}dialog button{{font:inherit;padding:4px 14px}}article p{{margin:4px 0;font-size:15px}}.s{{color:#6d6459}}.t{{color:#a2411f}}
</style><nav>{nav}<a href="#set">设定图</a><a href="#cost">要花多少</a></nav><main><h1>{e(P["片名"])}</h1><p>{e(P["一句话"])}</p><p>改编自 {e(P["来源"]["作者"])}《{e(P["来源"]["书名"])}》。{len(S)} 镜，{t:.0f} 秒。</p>
{film}
<h2>这支片讲什么</h2><ul><li>主题：{e(P["导演"]["主题"])}</li><li>传来传去的东西：{e(P["道具"][four["传递物"]]["名"])}</li><li>天和光：{e(four["天气"])}</li><li>最后停在谁身上：{e(four["最后一个人"])}</li><li>看完想做：{e(P["导演"]["看完的感觉"])}</li></ul>
<h2>情绪和颜色</h2><div class="bar">{bar}</div><p><small>越高越满；下面两条是那一段的主要颜色；宽窄按时间。</small></p>
<h2>和原文比</h2><p><b>留下</b></p><ul>{lst(A["保留"], lambda x: f"“{e(x['原文'])}”，第 {e('、'.join(map(str, x['镜'])))} 镜")}</ul><p><b>删掉</b></p><ul>{lst(A["删"], lambda x: f"{e(x['什么'])}：{e(x['为什么'])}")}</ul><p><b>改了</b></p><ul>{lst(A["改"], lambda x: f"{e(x['什么'])}：{e(x['为什么'])}")}</ul><p><b>加的</b></p><ul>{lst(A["加"], lambda x: f"{e(x['什么'])}：{e(x['为什么'])}")}</ul>
<h2>人</h2><ul class="who">{who}</ul><h2>东西</h2><ul>{thing}</ul><h2 id="set">设定图</h2><div class="set">{sheet}</div>
<h2>配乐</h2><p>{e(mu["主题"])}。用{e("、".join(mu["乐器"]))}。{quiet}</p>
<h2>一镜一镜</h2><p><small>点图放大，左右方向键翻页。</small></p>{rows}
<h2 id="cost">要花多少</h2><p>一遍过约 {pt / 100:.1f} 元；按做两遍准备约 {pt / 50:.1f} 元。{e("；".join(f"{m} {a[0]} 镜 {a[1]} 秒" for m, a in q.items()))}</p>
<p><small>成片 {t:.0f} 秒，付钱按 {sum(a[1] for a in q.values())} 秒算：视频模型一次最短出 4 秒，而且只能按整秒出，多出来的剪掉。</small></p></main>
<dialog><img alt=""><p><span></span><button data-d="-1">上一张</button><button data-d="1">下一张</button><button data-d="0">关上</button></p></dialog>
<script>
const z=[...document.querySelectorAll('.z img')],D=document.querySelector('dialog'),I=D.querySelector('img');let n=0;
const go=i=>{{n=(i+z.length)%z.length;I.src=z[n].src;I.alt=z[n].alt;D.querySelector('span').textContent=z[n].alt;D.open||D.showModal()}};
z.forEach((x,i)=>x.parentNode.onclick=()=>go(i));
D.onclick=e=>{{if(e.target===D)return D.close();const d=e.target.dataset.d;if(d)+d?go(n+ +d):D.close()}};
D.onkeydown=e=>{{if(e.key==='ArrowLeft')go(n-1);if(e.key==='ArrowRight')go(n+1)}};
</script></html>'''
    out = os.path.join(D, 'out', '制片本.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf8').write(page)
    return out


def flash(path):
    """NHK/民放连的线：一秒内大面积明暗来回不超过 3 次。面积 >1/4、变化 >=10% 才算。"""
    w, h, fps = 96, 54, 24
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'fps={fps},scale={w}:{h},format=gray', '-f', 'rawvideo', '-'],
                         capture_output=True, check=True).stdout
    import numpy as np
    return flips(np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(float), fps)


def flips(f, fps):
    # shortcut: 只看相邻格的明暗，不查鲜红闪和分几格慢慢变的闪；要上电视再用专门的检测仪
    turn, way = [], 0
    for i in range(1, len(f)):
        d = f[i] - f[i - 1]
        up, down = (d >= 25.5).mean() > .25, (d <= -25.5).mean() > .25
        now = 1 if up and not down else -1 if down and not up else 0
        if now and now != way:
            turn.append(i / fps)
            way = now
    return max(((sum(t <= x < t + 1 for x in turn) // 2, t) for t in turn), default=(0, 0))


def _dump(Q, t):
    p = os.path.join(t, 'project.json')
    with open(p, 'w', encoding='utf8') as f:
        json.dump(Q, f, ensure_ascii=False)
    return p


def _said(a):
    with contextlib.redirect_stdout(io.StringIO()) as o:
        main(a)
    return o.getvalue()


def selftest():
    import numpy as np
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'examples', 'haodou')
    P = json.load(open(os.path.join(root, 'project.json'), encoding='utf8'))
    assert not check(P, root)[0], check(P, root)[0]

    caught = []

    def broken(word, f):
        Q = copy.deepcopy(P)
        f(Q)
        got = check(Q, root)[0]
        assert any(word in x for x in got), (word, got)
        caught.extend(x for x in got if word in x)
    broken('版权没过', lambda q: q['来源'].update(去世年=1990))
    assert all(any(w in image_prompt(P, s) for w in ('one white dot', 'main character', 'five fingers')) == bool(s['人']) for s in P['分镜'])
    broken('没填', lambda q: q['分镜'][3].pop('因'))
    broken('没有设定', lambda q: q['分镜'][3]['人'].update(路人='左'))
    broken('没写怎么变', lambda q: [s.pop('变', 0) for s in q['分镜']])
    broken('去和回', lambda q: [s.update(动向='左') for s in q['分镜'] if s.get('行程')])
    broken('超过 8 个字', lambda q: q['分镜'][2]['台词'][0].update(说='这一句话实在是太长太长了'))
    broken('原文里找不到', lambda q: q['改编']['保留'][0].update(原文='这句是编的'))
    broken('主角说了一半', lambda q: [x.update(谁=next(k for k, r in q['角色'].items() if r['戏份'] == '主角')) or '指' in x and x.update(指=21) for s in q['分镜'] for x in s['台词']])
    broken('听不清', lambda q: q['分镜'][2]['台词'][0].update(说='听，笛子！'))
    broken('没写情绪', lambda q: q['分镜'][2]['台词'][0].pop('情绪'))
    broken('快、中、慢', lambda q: q['分镜'][2]['台词'][0].update(节奏='停一下'))
    broken('没写性别', lambda q: q['角色']['guisheng'].pop('性别'))
    broken('会配成女孩', lambda q: q['角色']['guisheng'].update(声音='尖一点的声音'))
    broken('没写进出图词', lambda q: q['道具']['chuan'].update(样子词='a boat'))
    broken('没写进出图词', lambda q: q['场景']['桥头'].update(词='A bridge.'))
    broken('一条对一条', lambda q: q['道具']['wan'].pop('记号词'))
    broken('一共几间', lambda q: [q['场景']['桥头'][k].pop() for k in ('记号物', '记号词')])
    broken('会画出脸', lambda q: q['分镜'][5]['人'].update(shuangxi='中间'))
    w = image_prompt(P, next(s for s in P['分镜'] if s['镜'] == 18))
    assert "a child's hands" in w and FACE not in w and 'trousers' not in w and 'cheeks' not in w
    broken('会卡一下', lambda q: q['分镜'][1].update(场景=q['分镜'][0]['场景'], 景别=q['分镜'][0]['景别'], 角度=q['分镜'][0]['角度']))
    # 2026-12-28 复审漏掉的，一条一个自检（教训表在 17-review.md）
    broken('手里拿的东西', lambda q: q['角色']['mama'].update(轮廓='高，低发髻，提着灯笼'))
    broken('手里拿的东西', lambda q: q['角色']['waipo'].update(长相词='a grandmother holding a fan'))
    broken('对不上', lambda q: q['场景']['桥头'].update(主光='傍晚太阳在左后方'))
    broken('照字面演成真的', lambda q: q['分镜'][23].update(背景线='灯笼里的蜡烛晃着快灭了'))
    broken('换掉主角', lambda q: q['分镜'][12].update(背景线='卖豆浆的小船从人堆里挤过去'))
    broken('换掉主角', lambda q: q['分镜'][24].update(背景线='{yazi}从两个人中间游过去'))
    assert [s['镜'] for s in P['分镜'] if any('亮到最后' in x for x in ask_clip(P, s))] == [23, 24]
    broken('没写脚上', lambda q: q['角色']['liuyi'].update(衣服词='a straw rain cape over slate-blue clothes'))
    Q = copy.deepcopy(P)
    Q['角色']['liuyi'].update(衣服词='a straw rain cape and red sneakers')
    assert not any('没写脚上' in x for x in check(Q, root)[0])    # 球鞋也是鞋，别误拦
    broken('左边还是右边', lambda q: q['角色']['gou'].update(长相词='a small white puppy with a brown patch'))
    broken('左边还是右边', lambda q: q['角色']['gou'].update(长相词='a small white puppy with one brown ear'))
    # 2026-12-29 用户看成片挑出来的：老人换人、船上少人、换场没原因。旧工具一条没拦
    broken('去哪了', lambda q: q['分镜'][10].pop('不在'))
    broken('去哪了', lambda q: q['分镜'][4]['不在'].update(xiaohe=20))    # 指得太远，观众早忘了
    broken('补进背景', lambda q: [q['分镜'][8]['人'].pop(k) for k in ('guisheng', 'afa')])
    broken('会以为换了个人', lambda q: next(x for x in q['分镜'][24]['台词'] if x['谁'] == 'liuyi').update(指=21))
    broken('断了', lambda q: q['分镜'][7].update(接=['然后', 7, '船慢慢往左滑出去']))
    broken('看不见也听不见', lambda q: q['分镜'][7].update(接=['所以', 7, '大家都想去看戏']))
    old = lambda q: q['角色'].update(yufu={**q['角色']['liuyi'], '名': '老渔父', '岁': 68})
    broken('有一个只露面一两次', lambda q: [old(q), q['分镜'][12]['人'].update(yufu='左边')])
    broken('露脸最多 10 句', lambda q: [x.pop('画外', 0) for s in q['分镜'] if s['镜'] != 15 for x in s['台词']])
    v = next(s for s in P['分镜'] if s['镜'] == 1)
    assert '没有人说话' in video_prompt(P, v) and '没有人跟着张嘴' in ''.join(ask_clip(P, v))    # 画外的句子不能让画里的人张嘴
    assert any('第 25' not in x and '25' in x for x in touch(P, root, '16')) and any('13、16、25' in x for x in touch(P, root, '六一公公'))
    broken('不知道轮到谁', lambda q: q['分镜'][16].update(因='手一掰'))
    broken('各数各的', lambda q: [q['场景']['戏台'][k].__setitem__(1, v) for k, v in (('记号物', '一排素色红灯笼'), ('记号词', 'plain round red lanterns'))])
    assert '一个个点名看：小禾、双喜' in ''.join(ask_clip(P, P['分镜'][20]))
    broken('太含糊', lambda q: q['分镜'][4]['人'].update(waipo='右边靠后'))
    broken('听不清', lambda q: q['分镜'][23]['台词'][1].update(语气='嘴里含着豆子，说得很轻'))
    broken('不会自己叹', lambda q: q['分镜'][1]['台词'][0].update(说='我也想去看戏。', 节奏='慢，开口前轻轻叹一口气'))
    with tempfile.TemporaryDirectory() as t:    # 接戏的题：13、14、24 当初就漏在这几条上
        for d in ('key', 'sound/选用'):
            os.makedirs(os.path.join(t, d))
        for s in P['分镜']:
            open(os.path.join(t, 'key', f"{s['镜']:02d}.png"), 'w').close()
        for no, words in ((13, ('第 12 镜并排比：飞檐戏台', '四面', '一枝长橹', '头尾')), (14, ('这一镜没画：只看前后几镜', '捂在嘴上', '同一边')),
                          (24, ('是完整一件：把手', '第 4 镜写过', '小禾和第 22 镜', '搁着的桶', '谁拿着', '第 23 镜并排比：石拱桥'))):
            q = '\n'.join(ask(P, P['分镜'][no - 1], t)).replace('four small cream flags', '四面')
            assert all(w in q for w in words + ('没涂过界', '一团白点')), (no, [w for w in words if w not in q])
        assert all('前后镜一样大' in ''.join(ask(P, P['分镜'][n], t)) for n in (18, 25))    # 19 炉子比碗小、26 碗忽然缩水
        q = '\n'.join(ask(P, P['分镜'][4], t))
        assert '第 4 镜写过“妈妈袖口' in q and '没有哪块突然变成光溜溜' in q    # 袖口扣子 04 有 05 没有；抹过的地方留一块平色
        assert '照原话' in ''.join(ask_set(P, '道具', '炉子' if '炉子' in P['道具'] else next(iter(P['道具']))))    # 单子写缺一角、画的是一圈豁口，被圆过去了
        assert '和道具设定图并排' in ask_set(P, '场景', '桥头')[-1]    # 船沿绿漆：两张设定图自己就对不上
        assert '武生看着就是' not in '\n'.join(ask(P, P['分镜'][12], t))
        with wave.open(os.path.join(t, 'sound', '选用', '02_1.wav'), 'wb') as h:
            h.setparams((1, 2, 24000, 0, 'NONE', ''))
            h.writeframes(bytes(48000 * 4))
        assert any('录好的台词' in x for x in check(P, t)[0])
    with tempfile.TemporaryDirectory() as t:
        Q, one = copy.deepcopy(P), [next(s for s in P['分镜'] if not s['台词'])]
        assert len(undrawn(Q, one, t)) >= 2
        os.mkdir(os.path.join(t, 'key'))
        os.mkdir(os.path.join(t, 'out'))
        assert '没有预演' in _said(['quote', _dump(Q, t), str(one[0]['镜'])])
        open(os.path.join(t, 'out', '动态分镜.mp4'), 'w').close()
        for x in ('a.jpg', f"key/{one[0]['镜']:02d}.png"):
            open(os.path.join(t, x), 'w').close()
        for g in ('角色', '道具', '场景'):
            for x in Q[g].values():
                x['设定图'] = 'a.jpg'
        assert undrawn(Q, one, t) == []
        # 审查员：没答不过，只写“过”不过，写了看到什么才过，换图作废
        import check_stills
        from PIL import Image
        ruler, check_stills.one = check_stills.one, lambda p, night: []    # 下面用的是空图，先不量颜色
        js = os.path.join(t, '审查.json')
        no = f"{one[0]['镜']:02d}"
        assert audit(Q, one, t)[no] and main(['quote', _dump(Q, t), str(one[0]['镜'])])

        def answer(**kw):
            J = json.load(open(js, encoding='utf8'))
            for i, a in enumerate(a for k in J if k in (no, '全片') or k[0] == '设' for a in J[k]['问'].values()):
                a.update({k: v.format(i) for k, v in kw.items()})
            json.dump(J, open(js, 'w', encoding='utf8'), ensure_ascii=False)

        def names(a, b):
            J = json.load(open(js, encoding='utf8'))
            for x in J.values():
                x.update(谁画的=a, 谁审的=b)
            json.dump(J, open(js, 'w', encoding='utf8'), ensure_ascii=False)
        names('反重力 画图对话', 'Claude 审图对话')
        answer(答='过')
        assert audit(Q, one, t)[no]
        answer(答='过', 看到='应该没问题')
        assert audit(Q, one, t)[no]
        answer(答='过', 看到='确实是这样')
        assert audit(Q, one, t)[no]    # 一句话抄满整张单子，不算审过
        # 关卡：剧本没过、设定图没画、没审过，都不给出图词
        def words(cmd, q=Q):
            with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
                code = main([cmd, _dump(q, t), *([str(one[0]['镜'])] if cmd == 'tu' else [])])
            return bool(code), 'cel animation' in o.getvalue(), e.getvalue()
        got = words('tu')
        assert got[:2] == (True, False) and '没审过' in got[2], got
        answer(答='过', 看到='确实是这样{}')
        J = json.load(open(js, encoding='utf8'))    # 每张图里句句不同，可三张图之间是抄的
        json.dump({**J, '抄1': J[no], '抄2': J[no]}, open(js, 'w', encoding='utf8'), ensure_ascii=False)
        assert '一字不差' in audit(Q, one, t)[no][0][1]
        json.dump(J, open(js, 'w', encoding='utf8'), ensure_ascii=False)
        answer(答='过', 看到='确实是这样{}')
        assert words('tu')[:2] == (False, True) and words('set')[:2] == (False, True)
        bad = copy.deepcopy(Q)
        bad['场景'][one[0]['场景']]['设定图'] = '没画.jpg'
        got = words('tu', bad)
        assert got[:2] == (True, False) and '场景没有设定图' in got[2], got
        bad['分镜'][3].pop('因')
        assert words('tu', bad)[:2] == words('set', bad)[:2] == (True, False)
        # 换人审：没写名字、自己审自己、换个后缀还是自己，答得再全也不过
        for a, b in (('', ''), ('反重力', ''), ('', 'Claude'), ('反重力', '反重力'), ('Codex 甲', 'codex-甲'), ('反重力', '反重力审查员')):
            names(a, b)
            assert [x for x, _ in audit(Q, one, t)[no]] == ['谁画的、谁审的'] and words('tu')[:2] == (True, False), (a, b)
        names('反重力 画图对话', 'Claude 审图对话')
        assert not audit(Q, one, t)[no] and not main(['quote', _dump(Q, t), str(one[0]['镜'])])
        # 盲审：空白卷不许带着答案；填好了收得进来；图换过的、题是旧的、自己审自己的，不收
        paper = blank(Q, t)
        G = json.load(open(paper, encoding='utf8'))
        assert no in G and not any(a['答'] or a['看到'] for b in G.values() for a in b['问'].values()) and not any(b['谁审的'] for b in G.values())
        for b in G.values():
            b['谁审的'] = '用户'
            for i, a in enumerate(b['问'].values()):
                a.update(答='过', 看到=f'{b["指纹"]}看到{i}')

        def hand_in(f):
            H = copy.deepcopy(G)
            f(H)
            json.dump(H, open(paper, 'w', encoding='utf8'), ensure_ascii=False)
            keep = open(js, encoding='utf8').read()
            bad = [x for x in take({**Q, '分镜': one}, t, paper) if x.startswith(no)]
            if bad:
                open(js, 'w', encoding='utf8').write(keep)
            return bad
        assert hand_in(lambda h: h[no].update(指纹='旧图')) and hand_in(lambda h: h[no]['问'].popitem()) and hand_in(lambda h: h[no].update(谁审的='反重力'))
        assert hand_in(lambda h: h.update({no: '一段话'})) and not hand_in(lambda h: None)
        lazy = hand_in(lambda h: ([a.update(看到='人和景都对') for a in h[no]['问'].values()], next(iter(h[no]['问'].values())).update(答='错', 看到='补丁没画')))
        assert '一句话粘了' in lazy[0] and '补丁没画' in lazy[0], lazy    # 粘贴的不收，但它报的错要带出来
        assert json.load(open(js, encoding='utf8'))[no]['谁审的'] == '用户'
        # 放大才看得见的小瑕疵不拦；用户放行后，没人签名、没答完不拦，真错照拦
        keep = open(js, encoding='utf8').read()
        J = json.loads(keep)
        x = next(iter(J[no]['问'].values()))
        x.update(答='小瑕疵', 看到='远处小人少一根鞋带，放大四倍才看得见')
        json.dump(J, open(js, 'w', encoding='utf8'), ensure_ascii=False)
        assert no not in stuck(Q, one, t)
        J[no]['谁审的'] = ''
        json.dump(J, open(js, 'w', encoding='utf8'), ensure_ascii=False)
        go = {**Q, '花费': {**Q['花费'], '放行': {'谁': '用户', '日期': '2026-12-28', '原话': '出吧'}}}
        assert no in stuck(Q, one, t) and no not in stuck(go, one, t)
        x['答'] = '错'
        json.dump(J, open(js, 'w', encoding='utf8'), ensure_ascii=False)
        assert no in stuck(go, one, t)
        open(js, 'w', encoding='utf8').write(keep)
        for z in P['分镜']:
            v = video_prompt(P, z)
            body = re.sub(r'\{.*?\}', '', v)
            assert '，停住。' not in v and '不定格' in v and not any(n in body for n in ('小禾', '双喜', '阿发', '桂生', '阿圆')), v
        rec = {'镜': one[0]['镜'], '动作': one[0]['动作'], '秒': 4, '积分': 64, '能用秒': 0}
        Q['花费']['记录'] = [rec, rec]
        assert '废了两条' in waste(Q, one)[0]
        Q['花费']['记录'] = [{**rec, '能用秒': None}]
        assert '还没审' in waste(Q, one)[0]
        Q['花费']['记录'] = []
        with open(os.path.join(t, 'key', no + '.png'), 'w') as f:
            f.write('换了一张')
        assert audit(Q, one, t)[no] and not json.load(open(js, encoding='utf8'))[no]['谁审的']    # 换了图，名字也要重写
        # 台词：男孩的词配成又高又平的声，听的人都说过，机器也要拦
        say = next(s for s in P['分镜'] if s['镜'] == 11)
        assert any('没有挑好的台词: 11_1' in x for x in undrawn(Q, [say], t))
        os.makedirs(os.path.join(t, 'sound', '选用'))
        with wave.open(os.path.join(t, 'sound', '选用', '11_1.wav'), 'wb') as h:
            h.setparams((1, 2, 24000, 0, 'NONE', ''))
            h.writeframes((9000 * np.sin(2 * np.pi * 480 * np.arange(24000) / 24000)).astype('<i2').tobytes())
        assert len(audit(Q, [say], t)['11声1']) > 8
        no = '11声1'
        names('反重力 配音对话', '用户')
        answer(答='过', 看到='确实是这样{}')
        assert {x for x, _ in audit(Q, [say], t)[no]} == {'机器量的'}
        check_stills.one = ruler    # 换回真尺子：一张死黑的图，机器必须自己拦下
        for x in ('a.jpg', f"key/{one[0]['镜']:02d}.png"):
            Image.new('RGB', (16, 9)).save(os.path.join(t, x))
        assert '机器量的颜色' in [x for x, _ in audit(Q, one, t)[f"{one[0]['镜']:02d}"]]
        os.remove(os.path.join(t, 'out', '动态分镜.mp4'))
        page = open(book(Q, t), encoding='utf8').read()
        assert page.count('<article>') == len(Q['分镜']) and page.count('class="g"') == len({s['段'] for s in Q['分镜']})
        assert page.count('还没画') == len(Q['分镜']) - 1 and '特景' not in page and '<video' not in page
    # 经验不能只写不拦：每条的“抓”，都要在上面真报出来过
    loose = [x['毛病'] for x in lessons() if not any(x['抓'] in m for m in caught)]
    assert lessons() and not loose, loose
    f = np.zeros((48, 54, 96))
    f[::2] = 200
    assert flips(f, 24)[0] > 3 and flips(np.full((48, 54, 96), 90.), 24)[0] == 0
    print('自检通过')


def lessons():
    return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'references', '经验.json'), encoding='utf8'))


def tell(x):
    return f"【{x['毛病']}】{x['日期']} {x['谁说的']}\n  根因：{x['根因']}\n  规矩：{x['规矩']}\n  连带要查：{'；'.join(f'{k}：{v}' for k, v in x['连带'].items())}\n  谁来拦：{x['抓']}"


def touch(P, D, w):
    """改一处，还有哪些地方要跟着查。"""
    S, key = P['分镜'], w.lstrip('0')
    no = lambda ss: '、'.join(str(s['镜']) for s in ss) or '没有'
    points = lambda s: {*s.get('不在', {}).values(), *[x['指'] for x in s['台词'] if x.get('指')], *(s.get('接') or [0, 0])[1:2]}
    out, ids = [], [(g, k) for g in ('角色', '道具', '场景') for k, x in P[g].items() if w in (k, x.get('名'))]
    if hit := [s for s in S if str(s['镜']) == key]:
        s = hit[0]
        i = S.index(s)
        out.append(f"前后镜：{no(S[max(0, i - 1):i] + S[i + 1:i + 2])}")
        if x := [z for z in S if z is not s and (s['镜'] in points(z) or z['镜'] in points(s))]:
            out.append(f"剧情互相指着的：{no(x)}（不在、指、接）")
        ids = [('角色', k) for k in s['人']] + [('道具', k) for k in s['物']] + [('场景', s['场景'])]
        out.append(f"录音 {len(s['台词'])} 句、审查.json 的 {s['镜']:02d} 和 {s['镜']:02d}片 两组")
    elif not ids:
        raise SystemExit(f'没有这一镜，也没有这个名字: {w}')
    for g, k in ids:
        x, at = P[g][k], [s for s in S if k in (s['人'] if g == '角色' else s['物'] if g == '道具' else [s['场景']])]
        say = [s for s in S if any(y['谁'] == k for y in s['台词'])]
        out.append(f"{g} {x.get('名', k)}：第 {no(at)} 镜" + (f"；说话在第 {no(say)} 镜" if say else '') + f"；设定图 {x.get('设定图') or '还没有'}")
    return out + ['改完按顺序重跑：check → audit 这些镜 → reel → 审 全片 那一组']


def main(a):
    if a[:1] == ['selftest']:
        return selftest()
    if a[:1] == ['经验']:
        print('\n'.join(tell(x) for x in lessons() if not a[1:] or a[1] in tell(x)) or '没有相关的经验')
        return False
    if len(a) < 2 or a[0] not in ('check', 'set', 'tu', 'audit', 'video', 'quote', 'book', 'reel', 'flash', 'blank', 'take', '牵连'):
        raise SystemExit(__doc__)
    if a[0] == 'flash':
        n, t = flash(a[1])
        print(f'最多一秒闪 {n} 次' + (f'（{t:.1f} 秒起）' if n else '') + ('，过' if n <= 3 else '，不过：上限 3 次'))
        return n > 3
    P, D = json.load(open(a[1], encoding='utf8')), os.path.dirname(os.path.abspath(a[1]))
    if a[0] == 'blank':
        print('空白卷：' + blank(P, D))
        return False
    if a[0] == 'take':
        no = take(P, D, a[2])
        print('都收了，再跑 audit' if not no else f'{len(no)} 组不收：\n- ' + '\n- '.join(no))
        return bool(no)
    if a[0] == '牵连':
        print('\n'.join('- ' + x for w in a[2:] for x in touch(P, D, w)))
        return False
    want = {x.lstrip('0') for x in a[2:]}  # 写 2 或 02 都认
    if lost := want - {str(s['镜']) for s in P['分镜']}:
        raise SystemExit(f"没有这一镜: {' '.join(sorted(lost))}")
    pick = [s for s in P['分镜'] if not want or str(s['镜']) in want]
    if a[0] == 'check':
        bad, warn = check(P, D)
        for x in warn:
            print('提醒:', x)
        print('不过：\n- ' + '\n- '.join(bad) if bad else f"过：{len(P['分镜'])} 镜，{sum(s['秒'] for s in P['分镜']):.1f} 秒。机器只查得出漏和冲突，好不好看还要人看。")
        for x in lessons():    # 同一类毛病以前吃过亏：不只改这一处，连带的方面一起查
            if any(x['抓'] in b for b in bad):
                print(f"\n以前吃过这个亏：{tell(x)}")
        return bool(bad)
    if a[0] in ('set', 'tu') and (bad := check(P, D)[0]):
        print('剧本没过 check，不给出图词：\n- ' + '\n- '.join(bad), file=sys.stderr)
        return True
    if a[0] == 'set':
        for g, k in (('角色', '全身正面，每张图最多画 4 个人'), ('道具', '一张图放 4～6 件')):
            print(f'## {g}（{k}）\n{SHEET}')
            for r in P[g].values():
                print('-', f"{r['长相词']}, wearing {r['衣服词']}, about {r['身高']} cm tall" if g == '角色' else f"{r['样子词']} ({'; '.join(r['状态'].values())})")
        print('## 场景空景')
        for r in P['场景'].values():
            print('-', r['词'])
    elif a[0] == 'tu':
        stop = False
        for s in pick:
            if no := locked(P, s, D):
                stop = True
                print(f"第 {s['镜']} 镜不给词：{'；'.join(no)}", file=sys.stderr)
                continue
            print(f"## 第 {s['镜']} 镜  参考图: {' '.join(refs(P, s)) or '还没有'}\n{image_prompt(P, s)}\n")
        return stop
    elif a[0] == 'audit':
        got = audit(P, pick, D)
        for s in pick if a[2:] else ():
            if key_of(D, s):
                tiles(D, s)
        for k, xs in got.items():
            bad = [f'{q} → {w}' for q, w in xs if w is not None]
            print((k if k[0] == '设' else f'第 {k} 镜') + ': ' + ('过' if not xs else f'错 {len(bad)} 条，没答 {len(xs) - len(bad)} 条') + ''.join('\n  - ' + x for x in bad))
        print(f"{sum(not x for x in got.values())}/{len(got)} 过。答案写在 {os.path.join(D, '审查.json')}：答 过/小瑕疵/错/挡住（正常大小播放看不出来的毛病填小瑕疵，不拦），看到 写你真看见、真听见了什么，一句话抄三遍以上不算；每组写上 谁画的、谁审的，同一个人不算" + ('；放大图在 审查图/' if a[2:] else ''))
        return any(got.values())
    elif a[0] == 'video':
        for s in pick:
            v = video_prompt(P, s, D)
            print(f"## 第 {s['镜']} 镜  {RATE[s['难度']][0]}  {make(s)} 秒  {len(v)} 字\n{v}\n")
            if len(v) > 500:
                raise SystemExit('超过 500 字，先删图里已经有的静态描述')
    elif a[0] == 'quote':
        by, t = quote(P, pick)
        for m, x in by.items():
            print(f'{m}: {x[0]} 镜，生成 {x[1]} 秒，{x[2]} 积分')
        print(f'一遍约 {t / 100:.2f} 元；按做两遍准备约 {t / 50:.2f} 元（100 积分=1 元，价格 2026-12 查的，开工前再查）')
        log = P['花费']['记录']
        if log:
            print(f"已经花了 {sum(x['积分'] for x in log) / 100:.2f} 元，买了 {sum(x['秒'] for x in log)} 秒，能用 {sum(x['能用秒'] or 0 for x in log)} 秒")
        no = stuck(P, pick, D)
        miss = undrawn(P, pick, D) + ([] if film_of(P, D) else ['没有预演，先跑 reel，连着看一遍顺不顺再花钱']) + ([f"没过审的: {' '.join(no)}（先跑 audit）"] if no else []) + waste(P, pick)
        print('还不能花钱：\n- ' + '\n- '.join(miss) if miss else '图都齐了也审过了，等用户点头就能提交')
        return bool(miss)
    else:
        print({'book': book, 'reel': reel}[a[0]](P, D))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
