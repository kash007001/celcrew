# celcrew · 治愈动画剧组

**把一篇小说，带成一支完整的 2D 赛璐璐治愈动画短片。**

> Novel in, 2D cel-anime short film out — a structured Claude Code / Agent Skill crew with adaptation, storyboarding, art specs, **pre-spend audit gates**, automated QA, and a compounding mistake log.

很多 AI 动画工具主打“一句话出一集”，结果往往是：角色换镜头就崩、剧情前后接不上、还没看清节奏就把钱烧在视频抽卡上。

**`celcrew` 走的是相反的路——像真动画剧组一样干活：**

1. **小说改编驱动**：先查版权、打适合度分、出 3 个方向，再做“留 / 删 / 改 / 加”、因果链、名单和“埋—遇—收”闭环。
2. **花钱前先审查**：剧本过不了 `check` 不给出图词；设定图没过 `audit` 不给镜头词；静态关键帧没过 `check_stills.py` + 审查员，**`quote` 直接拦住，不让你浪费视频预算**。
3. **毛病越攒越少**：每一次返工都会沉淀到 `经验.json` 和审查题库里，下一部片子不会再犯同一个错。
4. **真范例随库附带**：内置《好豆》（改编自公有领域作品鲁迅《社戏》）的完整 `project.json` 制片本与脚本参考。

---

## 包含的三个技能

| 目录 | 角色 | 干什么 |
|---|---|---|
| [`healing-life-anime/`](./healing-life-anime) | **主技能（整支剧组）** | 9 步流水线：改编 → 导演分镜 → 动态分镜 → 人设/美术 → 色彩/关键帧 → 审查员 → 报价与图生视频词 → 配音/拟音/配乐 → 质检/发布 |
| [`cel-anime-stills/`](./cel-anime-stills) | **美术/出图技能** | 柔和透亮的纯 2D 赛璐璐静帧画风规范、跨镜头角色一致性参考图与提示词模板 |
| [`film-qa/`](./film-qa) | **成片质检技能** | 自动检测音画响度、节奏与基础技术指标（改自开源项目 `video-director`，MIT 许可，保留原 `LICENSE`） |

---

## 剧组 9 步工作流

```text
1. 选材与方向（停，等你选）
2. 改编：留/删/改/加、因果链、传递物
3. 导演：主题、情绪曲线、最高点、留白、分镜  ──▶  plan.py check
4. 动态分镜（免费看节奏）                     ──▶  plan.py reel
5. 人设 / 服装 / 道具 / 场景设定图
6. 关键帧与色彩检查                           ──▶  check_stills.py / night.py / day.py
6½. 审查员逐题过审（画的人不审自己的图）        ──▶  plan.py audit
7. 报价与图生视频提示词（停，你点头才花钱）     ──▶  plan.py quote
8. 配音 / 拟音 / 配乐 / 场记接戏
9. 质检、隐藏水印、AI 声明开关提醒、发布        ──▶  qa_video.py / shuiyin.py
```

### 核心脚本（`healing-life-anime/scripts/`）

- `plan.py`：核心制片管家，负责 `check`、`reel`、`tu`、`audit`、`blank` / `take`（盲审发卷/收卷）、`quote`、`牵连`（根因连锁排查）、`经验`、`selftest`
- `check_stills.py`：花钱出视频前的画面体检（明暗、饱和、浓度、近黑占比、同场景色差）
- `night.py` / `day.py`：夜景与白天戏色彩统一辅助
- `shuiyin.py`：不可见数字水印工具（需自行传入 `--字 <你的英文名>`，无默认署名）
- `voice.py` / `ear.py` / `listen.py`：本地配音与听感辅助（Apple Silicon 可选）

---

## 快速安装

适用于支持 Skills 目录的 Agent 工具（以 Claude Code 为例）：

```bash
git clone https://github.com/kash007001/celcrew.git
cp -r celcrew/healing-life-anime celcrew/cel-anime-stills celcrew/film-qa ~/.claude/skills/
```

重启或新开对话后直接说：

> 用 `healing-life-anime`，把这篇小说做成 2D 治愈动画短片：（贴入正文）

### 验证环境

```bash
python3 ~/.claude/skills/healing-life-anime/scripts/plan.py selftest
python3 ~/.claude/skills/healing-life-anime/scripts/shuiyin.py 自检
```

---

## 环境依赖与风险说明

1. **基础依赖（免费、本地）**：`python3`（`numpy`、`pillow`、`opencv-python`）和 `ffmpeg`。
2. **生图工具（可选，请自担风险）**：技能文档里默认示例使用第三方开源 CLI [`gflow-cli`](https://github.com/ffroliva/gflow-cli)。**`gflow-cli` 不是 Google 官方工具**，需要登录你自己的 Google 账号，存在账号风控/限流等风险，使用前请自行评估。你也可以把 `plan.py` 生成的出图词复制到任意你信任的生图平台使用。
3. **图生视频（需自费）**：本仓库不包含任何 API Key 或免费算力。视频提示词由工具生成，需你在自己选择的视频平台手动或通过自有账号生成（范例《好豆》使用过支持图生视频的国产模型）。
4. **本地配音（可选）**：推荐 Apple M 系列芯片 Mac，安装 `mlx-audio`、`soundfile`、`openai-whisper`。
5. **合规与 AI 声明**：`shuiyin.py` 的不可见水印**不等于版权登记，也不能替代 AI 生成标识**。发布时请务必打开各平台自带的 **AI 生成内容声明开关**。

---

## 目录中的范例：《好豆》

[`healing-life-anime/examples/haodou/`](./healing-life-anime/examples/haodou) 收录了改编自鲁迅《社戏》（公有领域）的完整制片本 `project.json` 与参考脚本。出于体积和版权习惯考虑，仓库**不含成片、图片与音频素材**；其中的 `.py` 脚本为《好豆》专用剪辑脚本，仅供流程参考，不能直接运行。

---

## 致谢与许可

- 本仓库整体采用 **MIT License**（见 [LICENSE](./LICENSE)）。
- `film-qa/` 改编自开源项目 `video-director`（MIT License），原许可文件保留在 [`film-qa/LICENSE`](./film-qa/LICENSE)。
- 所有文档与脚本已移除第三方作品逐镜拆解及个人环境信息，仅保留通用动画制片方法论。

如果这套**“先审查、再花钱、毛病越攒越少”**的动画剧组思路帮到了你，欢迎点个 **Star**。
