# 节奏、动作、图生视频

## 一、剪辑节奏 [量]
| | 时长 | 镜数 | 平均 | 中位数 | 最长 |
|---|---|---|---|---|---|
| 样本 1 | 79.5 | 24 | 3.3 | 2.5 | 7.75（奶奶和孩子） |
| 样本 2 | 85.4 | 28 | 3.05 | 2.5 | 7.75（坐下吃） |
| 样本 3 | 77.5 | 约 28 | 约 2.8 | — | 8.75（坐下吃） |
| 样本 4 | 91.9 | 23 | 4.0 | 2.25 | 10（窗边吃便当） |

**给每类镜头的时间**
| 镜头 | 秒 |
|---|---|
| 开场天气 | 3～5.25 |
| 手、食物特写 | 1.5～2.5 |
| 空镜、动物 | 1.5～3 |
| 两个人交流 | 5～6 |
| 三人以上群像 | 5～8 |
| 坐下吃、发呆、睡着 | 7～10 |
| 收尾空镜 | 2～2.5 |

**规律**
- 长短像呼吸：一个长的（人），后面跟两三个短的（手、食物）。不要连着两个长镜头（一问一答的对话除外）。
- 全部直接切。我们没看到叠化、甩镜这类花转场。
- 机位基本不动。画面里的东西动，镜头不动。
- 相邻两镜换景别：全景 → 手 → 食物 → 人 → 远景。
- **用东西接**：这一镜孩子走进小店，下一镜就是手伸向货架；这一镜货车拉着菜，下一镜菜在厨房桌上。
- 声音可以早半秒进来，或晚半秒走，把硬切盖住。

## 二、因果链：一个镜头里要"发生"点什么
先写成一句"因为 A，所以 B，然后 C"。写不出来就别做这个镜头。

看到的好例子 [看]：
- 水龙头滴一滴 → 水圈 → 风吹叶落 → 雨来（样本 4 开场）
- 孩子来 → 爷爷起身 → 椅子空了 → 猫被摸
- 尝一口花蜜 → 眼睛亮 → 笑
- 盖上蛋 → 摆青菜 → 淋酱（一镜三步，手没离开过画面）
- 吃一口 → 睁眼 → 说话 → 闭眼笑 → 喝 → 满足

**每个镜头分四段**：准备（一点点反方向）→ 发生 → 结果 → 余韵（停 0.3～0.8 秒再切）。

## 三、动作怎么才不像机器
这部分有一半是我们自己踩坑换来的。

1. **先后，不要同时。** 风来：细草先动，2～4 帧后发梢动，再后来是裙摆，厚袖子动得最少最晚。
2. **同一阵风。** 头发、裙子、窗帘、热气往同一边。
3. **真接触。** 手指真的捏住，茄子被捏的地方有影子；脚落地就不许滑。
4. **重的慢，轻的快。** 一篮菜提起来，肩膀先沉一下。
5. **眼先到。** 先看，再转头，再转身，最后伸手。
6. **说话时手别停。** 奶奶切着菜应孩子，比站着说话活十倍。
7. **呼吸和眨眼。** 坐着不动的人，2～4 秒眨一次，肩膀极轻地起伏。
8. **不该动的一定不动。** 墙、桌、柜子一动不动。样本 2 开场量过：动都在左边的植物和水面，墙几乎是零。
9. **一拍二。** 人和叶子每秒画 12 张，每张停两帧；雨可以每秒 24 张。样本 2 开场的帧差一大一小交替，接近这种走法 [量]，全片是不是都这样没量。
10. 水圈是细白线、断断续续的两三圈，不是一整圈光环。

**代码和视频模型怎么分工**（我们实测的教训）
| 适合用代码或手工层 | 适合用图生视频 |
|---|---|
| 水滴、雨、水圈、热气、叶子、窗帘、灯亮起来、云的影子 | 走路、转身、弯腰、吃东西、摸猫、两个人交流 |

我们用代码做过走路和跑步，用户的评价是"像机器""瘸""狗跑起来更奇怪"。**人的大动作不要再用代码硬做。**

## 四、图生视频

### 先花钱后后悔的规矩
- **静帧没过关，不许进视频。** 脸、手、画风坏在静帧里，动起来只会更坏。
- **先报积分，用户点头再出。** `gflow credits list` 看余额。命令加 `--max-credits N`，超过就不提交。
- 一次一条，先出最难的那一镜。
- 遇到 403、WafRejection、UNUSUAL_ACTIVITY 或人机验证：立刻停，告诉用户。不换号、不换入口。

```bash
gflow video i2v 静帧.png "<动作提示词>" --aspect 16:9 --duration 6 --model veo-lite --max-credits <用户同意的数>
```
默认比例是竖屏 9:16，**一定要写 `--aspect 16:9`**。Veo 只能选 4、6、8 秒；要 3～15 秒任意长度用 `--model omni-1.2-flash`。哪个更适合这种画风，没比过。

出 6 秒，用中间最好的 2～5 秒。不要把整段加速来凑时长。

### 动作提示词模板
```text
Traditional 2D cel animation, animated on twos, flat paint and thin ink outlines stay exactly as in the first frame. Locked camera, no zoom, no pan.
Only this happens: <主动作：谁，先看哪里，再动什么，最后停成什么样>.
Meanwhile, only small movements: <一条背景线>, <风的方向和被吹的东西>.
Everything else stays perfectly still: walls, furniture, <其他>.
The faces, clothes, line art, lighting and colours do not change. No new people or objects appear. No text.
```

**例：奶奶应孩子**
```text
... Only this happens: the grandmother keeps slicing the green pepper; the little girl lifts her head and speaks; the grandmother turns her head over her shoulder, smiles and answers without putting down the knife, then turns back to the board. Meanwhile, only small movements: thin steam from the pan drifts to the left, the hanging flowers sway very slightly...
```

**例：接饭盒**
```text
... Only this happens: the small child holds the lunch box up with both hands; the young woman lets go of the laundry, bends down from the waist and takes the box with both hands; both hold it together for a moment before the child lets go. Meanwhile, only small movements: the yellow dress on the line sways to the right, the cat's tail curls once...
```

### 哪些镜头容易坏，怎么躲
| 难点 | 躲法 |
|---|---|
| 递东西，手会融在一起 | 拆两镜：举起来；已经接在手里。中间用一个反应镜头盖 |
| 吃东西 | 从"已经夹到嘴边"开始，或从侧后面拍 |
| 三个以上的人都在动 | 只动两个，别人只动衣角 |
| 走路 | 用中远景，前景花丛挡住脚；或者只拍伞从篱笆后面移过 |
| 切菜 | 刀已经切到一半，只切两三下 |
| 说话的嘴 | 背面、侧后面、或声音在画外 |
| 开头结尾变脸 | 首尾都给图：`--initial-frame` 加 `--end-frame` |

**停损**：同一类失败两次，就不再重抽。改静帧、拆镜头，或换拍法。

### 打分，每条 100 分
静帧 40：脸和衣服够平 12、色块分明一眼看见 12、表情 8、背景分组 8。
动态 35：因果 12、手的接触 10、人不变形 8、背景不漂 5。
声音 25：台词有角色感 10、对得上和空间对 10、音乐会留白 5。
80 分以下不进成片（这条线是我们自己定的）。**脸变了、手指错了、东西多出来或消失了，直接退回，不用分数抵。**
每条都记一行：用的模型、日期、积分、能用几秒、失败原因、文件名。
