---
name: icml-poster-planner
description: 根据用户给的关键词（方向/主题），从 ICML 2026 全部 poster 中筛选相关论文，生成一份「按 poster session 时间排序、每个 session 内按展位号升序」的中文逛会规划，同时输出 Markdown 与 PDF 两份。每篇展示：展位号 · 标题(可点开) · 类型(⭐Spotlight/🎤Oral) · 首作…尾作 · 匹配关键词 · 一句话中文导读。当用户想按某方向生成 ICML poster 逛会计划、问"XX 方向有哪些 poster、什么时候在哪看"时使用。
---

# ICML 2026 Poster 逛会规划生成器

根据用户给的**关键词**生成一份可直接带去会场的 poster 规划：按 poster session 时间排序，每个 session 内按展位号（`HALL A #4304`）升序，方便顺着号码走位。**同时产出 Markdown 和 PDF 两份**。

每篇 poster 的展示信息（已排版好，卡片式）：
📍 展位号 · **标题**（点开为 ICML 页面）· 类型标记（⭐Spotlight / 🎤Oral）· 👤 首作…尾作 · 🔑 匹配到的关键词 · 📝 一句话中文导读。

## 数据依赖（`src/` 目录，已存在）

- `src/ICML2026_posters.json` — 5863 篇 poster，**自包含**：每条已带 `title` / `authors` / `type` / `session_time` / `location`(展位号) / `abstract`。
  无需再 join 日程或联网抓展位号——老版三脚本流程已废弃。

脚本用相对路径自动定位该文件，无需手动传 `--data`。

## 工作流

设 `S=.claude/skills/icml-poster-planner/scripts`，`W=<你的 scratchpad 目录>`。

### 1. 与用户确认关键词
把方向拆成一组关键词。数据里标题/摘要是**英文**，所以关键词以**英文为主**（中文词命不中英文摘要）；可给同义词覆盖更全。例如"投机解码"→ `speculative decoding,draft model,verify,speculative`。
方向宽泛（如"高效推理"）时，主动确认要不要 `--require` 收窄（如必含 `inference`），避免命中一堆无关。

### 2. 筛选 poster
```bash
python3 $S/filter_posters.py \
  --keywords "sparse attention,KV cache,long context,quantization" \
  --require "" \
  --min-score 2 \
  --out $W/filtered.json
```
- `--keywords`：逗号分隔，任一命中即计分（标题命中 3 分 / 摘要 1 分，多关键词命中有加成）。
- `--require`：逗号分隔的**必含**词（AND 过滤），可留空 `""`。
- `--min-score`：默认 2；命中太多调高，太少调低到 1。
看一眼 `filtered.json` 的 `n` 和前几条标题，数量/相关度合适再继续；不合适就调关键词重跑。

### 3.（关键）补写一句话中文导读
`filtered.json` 里每篇有 `summary_cn` 字段，**默认为空**（数据无中文，脚本不翻译）。
**由你（Claude）根据每篇的 `abstract` 逐条写一句≤40字的中文导读**，回填到 `summary_cn`。
- 命中很多（如 >60 篇）时，先和用户确认：是全部都写，还是只给 Top-N（按 score）写导读、其余留空。
- 导读只说这篇**干了什么/解决什么**，别复述标题。写完把整个 JSON 存回 `$W/filtered.json`。

### 4. 生成 Markdown + HTML，并渲染 PDF

设 `O=outputs/<时间戳>_<目录名>`（目录命名规则见项目 CLAUDE.md）。

```bash
mkdir -p "$O"
python3 $S/build_list.py \
  --posters $W/filtered.json \
  --out-md   "$O/<方向>-plan.md" \
  --out-html $W/<方向>-plan.html \
  --title    "ICML 2026 · <方向> · Poster 逛会规划"

# HTML -> PDF：用本机 headless Chrome（无需装任何依赖）
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$O/<方向>-plan.pdf" \
  "file://$W/<方向>-plan.html"
```
若本机没有 Chrome：改用 `Microsoft Edge` 同样的 `--headless --print-to-pdf`，或让用户在浏览器里打开 HTML 后「打印成 PDF」。

## 输出格式

- **顶部**：关键词、匹配总数、session 数、图例（⭐Spotlight 🎤Oral）。
- **速览**：每个 session 一行（日期 · 时间 · 篇数 · Spotlight/Oral 数）。
- **按 session 分节**（时间升序）→ 每篇一张卡片：📍展位号 · 标题(链接) · 类型徽章 · 👤作者 · 🔑关键词 · 📝中文导读。
- session 内按展位号数字升序，现场顺号走位。

## 要点

- **poster session 就 8 个**（Mon–Thu，每天 2–3 场），全部在 **Hall A**，session 内已按展位号升序。
- 标题/摘要是英文；中文导读靠 Claude 现写，别指望数据里有。
- 想在手机上现场用（勾选"已看"、按方向/Spotlight 筛选）：把 HTML 用 Artifact 渲染成网页即可。
- 两份产物：`.md` + `.pdf`，都放进 `outputs/<时间戳>_<目录名>/`（该目录已加入 `.gitignore`，不进版本控制）；HTML 是 PDF 的中间产物，放 scratchpad 即可。
