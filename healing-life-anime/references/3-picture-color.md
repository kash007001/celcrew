# 画面和颜色

## 一、颜色的硬指标 [量]
四支片逐帧抽样算出来的，几乎一模一样，说明是固定的调法。

| 指标 | 样本 1 | 样本 2 | 样本 3 | 样本 4（前 75 秒） | **我们的目标** |
|---|---|---|---|---|---|
| 最暗 2% 的亮度（0～255） | 38 | 38 | 42 | 40 | **36～44** |
| 较暗 10% | 57 | 57 | 62 | 58 | 55～64 |
| 中间亮度 | 119 | 118 | 113 | 114 | **110～122** |
| 较亮 90% | 187 | 186 | 173 | 183 | 172～188 |
| 最亮 2% | 213 | 213 | 198 | 213 | **198～215** |
| 平均饱和（0～1） | .46 | .43 | .45 | .49 | **.42～.50** |
| 近黑（亮度低于 40）占画面 | 3.9% | 3.7% | 2.75% | 2.6% | **不超过 4%** |
| 很亮（高于 200）占画面 | 8% | 7.6% | 4.3% | 5.9% | 4～9% |

颜色占多少（占整个画面的比例，其余是没什么颜色的灰白）：
| | 橙、木头色 | 绿 | 青 | 蓝 | 红 | 黄 | 紫、玫红 |
|---|---|---|---|---|---|---|---|
| 样本 1 | 34% | 24% | 9% | 5% | 5% | 4% | 2% |
| 样本 2 | 31% | 29% | 4% | 5% | 5% | 3% | 2% |
| 样本 4 | 30% | 32% | 8% | 4% | 2.5% | 4% | 3% |

样本 3 换了一种算法（只算有颜色的像素）：橙 40%、绿 35%、红 7%、青 6%、蓝 4%、玫 4%。不能直接和上表比。

### 翻成人话
- **没有纯黑，也没有纯白。** 最暗是带绿的墨色，约 RGB(50,51,40)；最亮是暖米色，约 RGB(201,188,155)。这就是"浓郁又透亮、不刺眼"的秘密。
- **木头色三成，绿色三成。** 红色只有 2～7%，小小一点，所以特别亮眼。
- 我们早期那版"太冲"：近黑占 10%，红占 19.5%，饱和 .54，最亮冲到 234。照着反过来就对了。

### 样本 1 收尾那一镜的取色，参考比例关系，别整套照搬
云 #657C88，海 #4C81A0，田 #68B54E，玫红花 #DB4D8B，白猫 #F5E7DA，唱片机 #2A2A34。

### 自己的图怎么量
```bash
python3 - 图片.png <<'EOF'
import sys
from PIL import Image
import numpy as np
im=np.asarray(Image.open(sys.argv[1]).convert('RGB').resize((640,360))).astype(float)
L=im@[.299,.587,.114]; mx=im.max(2); S=(mx-im.min(2))/np.maximum(mx,1)
print('亮度 2/10/50/90/98:',np.percentile(L,[2,10,50,90,98]).round())
print('饱和 %.2f  近黑 %.1f%%  很亮 %.1f%%'%(S.mean(),(L<40).mean()*100,(L>200).mean()*100))
EOF
```
需要装好 Pillow 和 numpy。单张图可以偏出一点，**整支片的平均**要落在目标里。夜戏另说：可以更暗，但近黑仍要压住，用深蓝代替黑。

## 二、天气变脸，最值得抄的一招 [量]
样本 1 开头同一个构图从晴到雨，约 1.5～2 秒完成：
| 时间 | 中间亮度 | 最亮 2% | 饱和 |
|---|---|---|---|
| 0～1.5 秒 | 121 | 217 | .62 |
| 2.5 秒 | 115 | 203 | .55 |
| 3 秒 | 94 | 167 | .49 |
| 3.5 秒 | 82 | 146 | .45 |
| 4～5 秒 | 81 | 142 | .40 |

顺序：云从一侧压过来 → 整个画面暗三分之一、颜色变淡 → 衣服被风掀起 → 雨落下。
**先暗、再风、后雨**，三步错开，观众身体会跟着"凉一下"。

## 三、一张画的配方
**构图**
- 近：一角或两角的花叶，占画面 10～25%，画得最大最清楚。
- 中：主体。人或食物占画面高度三分之一到一半。
- 远：一层田、一层山、一层云。每层一块平颜色，越远越淡越蓝。
- **前后都清楚，不要背景虚化。** 虚化一上来就变成照片味、3D 味。
- 机位：桌面和市集用 30～45 度俯视，东西铺得开；吃饭用平视；小生物用贴地视角。

**光**
- 雨天是一整片柔和的光，没有明显的太阳方向。
- 屋里有一点暖，窗外偏灰蓝。暖的在人身边，冷的在远处。
- 阴影只有一层，边缘是硬的。

**植物**：叶子大、边缘有细的深色描线、浅色叶脉、平滑渐变加一块硬阴影、几颗小白水珠。叶子之间的缝是深蓝绿，不是黑。

**云**：炭灰带一点靛蓝的雨云，边上留一道亮缝。白云像喷笔画的，边缘柔。

**木头**：蜂蜜色，有两三条木纹，桌沿磨得圆。

**食物**（和人物的画法不同，允许更精细）：
- 油亮，但高光是小而硬的白块，不是玻璃一样的反光。
- 要能看见断面：蛋黄、蛋卷的层、番茄籽。
- 热气是半透明的白带子，往一个方向弯。
- 食物旁边放一样生的原料，看得出"从哪来"。

**人物**
- 平涂加一块硬阴影，线很细，背景比人物稍暗。
- 脸：底色只有一片。刘海下、耳朵下、脖子下用同一个影色。眼睛只有一个白点。鼻子是一小笔。
- 头发：5～8 束，一条断断续续的亮带。
- 衣服：只在领子下、腋下、手肘弯有影子。
- 老人要画出老：法令纹、手背的筋、白发里有灰。不要画成"白头发的年轻人"。
- 1080p 下，外轮廓线 2～3 像素，里面的线 1～1.8 像素。
- 杯子、脚、篮子接触桌面和地面的地方，都要有一小条暗影，不然像飘着。

## 四、治"3D 味"
| 看着像 3D，是因为 | 怎么改 |
|---|---|
| 皮肤有好几层渐变、有亮油光 | `one flat skin tone with exactly one hard-edged shadow shape` |
| 头发一根根的 | `hair painted as 6 large flat locks` |
| 背景虚化 | `everything in sharp focus from front to back` |
| 光柱、体积光、金色夕阳光晕 | `soft even overcast daylight` |
| 线条消失 | `thin crisp dark self-coloured outlines around every shape` |

**这些词不要写**：ultra detailed、8K、masterpiece、cinematic lighting、volumetric、photorealistic、glossy、golden hour glow、depth of field、bokeh、3D render。

**两个快测**：① 缩成 320×180 的灰度小图，还能看懂谁在干什么；② 只看 0.3 秒，说得出主体是什么。

## 五、出图提示词

### 画风段：先用 cel-anime-stills，只换颜色那一句
画法、模型、参考图、命令、停手规则都用 `cel-anime-stills` 技能的，**先读它**。它的画风段是给银河夜景调的，颜色句偏深蓝和紫。做白天的生活片，把里面 `Colour: ... smooth clean paper.` 整句换成：
```text
Colour: deep, rich and clear, dense and opaque like painted animation backgrounds on smooth glossy film: about one third honey-coloured wood and one third layered fresh greens, slate-blue rain clouds with one bright gap, small precise accents of vermilion, rose and yellow; the darkest tone is a deep green-black ink, the brightest is a warm cream, so nothing is pure black or pure white; clean fresh hues with no brown or sepia cast and smooth clean paper.
```
并删掉 `Any night sky...` 那一句，夜戏再加回来。
注意：`refs/ref_girl.jpg` 本身是黄昏，比目标亮（中间亮度 149，最亮 233，饱和 .38）。带着它出图，画面会偏亮偏紫。出来不对，就先用它出一张满意的白天图，之后改带那张白天图。
**试过的教训**：画风段里写 gouache、poster colour、painted，出来就发灰、像水彩。删掉这些词，换成 `animation cel`、`glossy film image`、`smooth and solid like enamel`，马上变浓变干净。先出 1 张，量过再批量。撞色和绿色往哪偏，看第 8 份。

### 群像镜头模板
```text
<画风段> High three-quarter view looking down at <地点> just after rain, soft even overcast daylight, wet ground with calm reflections.
In the centre, <人A：年龄、长相、衣服> is <动作>, looking at <人B>; <人B：年龄、长相、衣服> has just <反应的动作>.
On the left, <人C> is absorbed in <另一件活>, seen from behind. In the background, <路过的人> passes by, partly cut off by the edge of the frame. <动物> sleeps at <位置>.
Everyone is busy with their own task and nobody looks at the viewer; heights, ages and postures are clearly different.
Signs of daily life: <旧东西>, <干到一半的事>, <掉在地上的小东西>. All labels and signs are blank.
Huge <花或叶> in the <左/右> front corner. Everything in sharp focus from front to back.
```

### 手的特写模板
```text
<画风段> Close-up, slightly from above: <谁的手：老人的皱纹手 / 孩子的小手> <正要做的动作，停在接触的前一刻>, correct hand with five fingers, simple flat fingernails.
<食材和器物，写清颜色和数量>. <正在发生的小变化：水珠、油滴、热气往左弯>.
On the table: <一样旧器物>, <一样生的原料>. Large <叶或花> in the front corner. A window behind shows <外面的天气>.
```

### 吃饭镜头模板
```text
<画风段> Medium view at table height: <人物完整描述> sits at <桌>, holding <餐具> halfway to the mouth, eyes on the food, cheeks slightly full, a tiny dab of sauce at the corner of the mouth.
On the table, clearly separated: <主菜>, <一杯饮料>, <一碟小东西>. Behind: shelves with <杯碗，按排放好>, an open window with <外面的天气> and a curtain blowing <方向>.
```

### 空镜模板
```text
<画风段> <一个小生物或一件旧东西> large in one third of the frame, <前景叶>, a wide view of <田、海、街> behind under <天气>. One small sign that people live nearby: <亮灯的窗、晾着的衣服、一把靠着的伞>.
```

同一支片里，**人物描述一字不改地复制**，也要给每个常出现的配角写一段固定描述，并出一张定妆图。

## 六、一集的颜色要不要一样

**同一场景必须对得上；换了场景、天气、心情就该变。人物的标准色和整片的明暗框架一直不变。**

行业做法：先给每个角色定"标准色"，再为白天、傍晚、夜里、室内各做一张"换色表"，每个镜头指定用哪张。

他自己也不是一个颜色到底（每 2 秒量一次）[量]：

| | 中间亮度 | 最亮 | 饱和 |
|---|---|---|---|
| 样本 1 | 93～157 | 167～233 | .36～.62 |
| 样本 2 | 99～157 | 181～228 | .30～.55 |
| 样本 3 | 80～151 | 163～223 | .32～.59 |

但样本 2 同一片菜地换机位（67～71 秒），天空只差 5.5，中间亮度只差 11，饱和不变。

**我们的上限 [定，没查到官方数字]**：同场景里，天空、皮肤、主角衣服的色差各不超过 6，中间亮度差不超过 25。

做法：每个场景先定一张基准图，后面每张都跟它比。量法：
```bash
python3 scripts/check_stills.py --same 图1 图2 图3
```
`--key 40-56` 是主角衣服的色相范围，换主角颜色时要改。不同场景的图分开跑，不加 `--same`。
