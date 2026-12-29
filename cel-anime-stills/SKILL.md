---
name: cel-anime-stills
description: 默认画风。生成"日式治愈赛璐璐"风格的 2D 动画静帧（《银河末班车》那种：柔和透亮、细黑描线、一层硬边阴影、海报色背景），并保持同一个角色跨镜头一致。当用户要《银河末班车》的画面、柔和治愈的赛璐璐或复古手绘动画风格的图，或要给动画、短剧出分镜原画时使用。只有用户点名《雨落四合院》或旧版浓烈颜色时，才改用 cel-anime-vivid。
---

# 赛璐璐治愈动画静帧

这是用户选定的画风：《银河末班车》，柔和的黄昏金紫和夜空蓝紫。目标是照样复现，不要改风格。全程用中文和用户说话。

## 和旧版分清楚
| | 本技能（默认） | cel-anime-vivid（旧版） |
|---|---|---|
| 片子 | 《银河末班车》和以后的新故事 | 只有《雨落四合院》 |
| 颜色 | 柔和透亮，过渡自然 | 大红大绿，很浓，用户嫌太浓 |
| 画面 | 黄昏花田、银河、火车 | 雨天四合院、红门、红伞 |

两套的画风段、参考图、人物**绝不混用**。出图后直接交原图，不要再加饱和度或对比度。

## 工具
- 模型：**Nano Banana 3**，在 Google Flow 里，走用户的谷歌会员。
- 命令行：`gflow image i2i`（本机已装）。必须写 `--model nano3`，默认的 nano2 不是这套画风用的模型。
- 尺寸：`--aspect 16:9`，出来是 1344x756。

```bash
gflow image i2i "<画风段><这一镜的描述>" \
  --ref <本技能目录>/refs/ref_girl.jpg \
  --model nano3 --aspect 16:9 -n 2 --out ./out/镜号
```

## 提示词 = 画风段（一字不改）+ 这一镜的描述

### 画风段
```text
Draw a brand-new picture. The reference pictures give the painting technique, the glowing saturated colour and, where the same girl is described, her exact face, hair and clothes; ignore any other people, places and objects in them. Technique: pure 2D anime cel painting: thin crisp dark self-coloured outlines, clean perfectly flat saturated paint, exactly one hard-edged shadow tone, small clean white highlights, over a richly detailed poster-colour background where every leaf, petal and cloud edge is lovingly drawn. Colour: luminous, rich, transparent and clear like stained glass, deep cobalt, ultramarine, turquoise and violet against vermilion, rose, amber and pure white; true darks and bright lights, clean fresh hues with no brown or sepia cast and smooth clean paper. Lively natural poses caught mid-movement, expressive beautiful faces, correct hands with five fingers. Filled edge to edge, flowers or leaves large in one front corner, clear depth behind. Any night sky, star or Milky Way is hand-painted in the same poster colour: broad clean brush shapes of turquoise, violet, rose and pearl white with crisp edges and a few large deliberate stars, like a glowing river of paint. No text, no letters, no watermark, no border. Scene:
```

### 这一镜的描述，按这个顺序写成一整句英文
1. **景别和机位**：`extreme wide view` / `medium close-up` / `very low ground-level close-up` / `top-down view`
2. **时间和光**：`at dusk, golden-violet sky` / `at night, soft blue starlight`
3. **谁**：每次都把角色的完整描述原样贴进去，不能只写名字
4. **正在做什么**：写动作的一瞬间，并写清**身体朝哪、脸朝哪、每只手在干什么**
5. **小动静**：风吹裙子、花瓣飞、露水溅起
6. **前景一角**：`huge pink cosmos in the left front corner`，画面的纵深全靠它

写画面里有什么，不写"电影感、杰作、4k"这类空词。

### 角色和道具（原样复制）
- 女孩千夏：`the girl Chinatsu (about 14, strikingly pretty and full of life: big sparkling amber-brown eyes with clean highlights and long lashes, rosy cheeks, soft wispy bangs, glossy blue-black hair gathered into exactly one single loose braid over one shoulder, tied with one vermilion ribbon, cream blouse with short puffed sleeves and tiny embroidered blue flowers on the collar, vermilion skirt, vermilion canvas shoes)`
- 小狗扫帚：`small fluffy white dog with two floppy tan ears and a huge tail like a broom`
- 奶罐：`a small round white enamel milk can with a cobalt-blue rim and wire handle`
- 火车：`a small elegant old steam-age passenger train, deep midnight-green and brass, with one row of warm glowing amber-red windows`

用过的 8 镜完整描述见 [references/shots.md](references/shots.md)，写新镜头前先看两条。

## 参考图怎么用（人物一致的关键）
| 图 | 什么时候带 |
|---|---|
| `refs/ref_girl.jpg` | 有女孩、小狗、奶罐的镜头，或黄昏戏。定脸、衣服、颜色 |
| `refs/ref_train.jpg` | 夜戏、银河、火车。有女孩的夜戏两张一起带 |

开新故事、换新角色：带 `ref_girl.jpg`（白天、黄昏）或 `ref_train.jpg`（夜晚），只借画法；描述里写清新人物的长相，并说明是另一个人。先出 2～3 张让用户挑，以后每一镜都带挑中的那张。这个做法还没实际试过，先出 1 张确认。

## 只改一处（闭眼、张嘴、换表情）
把要改的原图当唯一的 `--ref`，不加画风段：
```text
Redraw exactly this anime frame, same framing, same person, same position, same line art, same colours, same background. Change ONLY the eyes: both eyes gently closed, long black lashes. The mouth stays the same. Everything else stays pixel-identical.
```

## 踩过的坑
- 银河容易画成照片：画风段里 `Any night sky...` 那句就是治这个的，别删。
- 辫子会变两根：写 `exactly one single loose braid`。
- 小狗耳朵颜色每张不一样：写死 `two floppy tan ears`。
- 颜色发黄发旧：靠 `no brown or sepia cast` 压住。
- **奔跑镜头不要写"回头看我们"**。第 3 镜这么写过，身子朝前、脸朝后，做成动画很别扭。写 `running to the right, face looking ahead in the running direction, one arm swinging forward and the other back, elbows bent`（这句是事后总结，还没实际出图试过）。

## 出图规矩
1. 开工前先跑 `gflow credits list` 看余额，把张数告诉用户。
2. 一张一张出，两张之间隔 45～105 秒，不要几个账号同时出。
3. 出现 `WafRejection`、`UNUSUAL_ACTIVITY` 或 HTTP 403：**立刻停，告诉用户**。不重试、不换账号、不换入口绕过。2026-12-26 发生过两次；工具说明是被当成异常操作，跟提示词无关，要等 30～60 分钟。
4. 登录失效或要人机验证：停下，让用户自己处理。
5. 不拿别人的作品当参考图上传；人物、场景、构图都要原创。

## 每张都检查，不过就不交
放大看：是不是同一张脸；手指是不是五根；辫子是不是一根；衣领小蓝花在不在；脸和身体朝向合不合动作；有没有乱码字；颜色是否干净透亮、和 `refs/ref_girl.jpg` 并排看一样柔和；比它明显更红更绿就是太浓，重出。先给用户看 1～2 张，点头了再批量出。
