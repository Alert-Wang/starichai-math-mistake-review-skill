# sg-math-mistake-review — 新加坡数学错题复习单

把新加坡孩子的数学错题照片，变成一页手机上能直接看、也能打印的英文复习单（HTML）：

1. 原题还原（含图）
2. 对应 MOE 课纲知识点
3. **错在哪**：看孩子的草稿，指出具体哪一步、背后的误区
4. 解题关键（1–2 句）
5. 新加坡考试规范的完整解答：小学用线段图（model）加 units 解法，中学写全步骤，几何要写理由
6. 2 道同技能变式题，解答折叠隐藏
7. 可选的中文**家长笔记**：家长用中文提问时自动加上

页面采用孟菲斯（Memphis）风格，题目、考点、错因、关键、解答、练习等板块是可点击的浏览器式 tab；
还能把复习单记进本机 SQLite 错题本，之后在本地看板里按考点汇总、导出给大模型做离线分析，
以及一键让模型根据薄弱考点生成针对性考卷。

覆盖 Primary 1–6（PSLE）、Secondary 1–4 G1/G2/G3 数学和 Additional Mathematics。
与中考版（仓库根目录的 `SKILL.md`）是两个独立 skill，改动和理由见 `../docs/sg-localization.md`。

## 截图

以下来自 [examples/sg-demo](../examples/sg-demo/README.md) 的合成数据；考卷由演示用的 `demo-mock-model` 生成。

| 互动复习单 | 本地错题本看板 |
| --- | --- |
| ![互动复习单](assets/readme/sg-review-sheet.png) | ![本地错题本看板](assets/readme/sg-dashboard.png) |

| 仿纸质 Question Paper | 蓝墨水手写 Answer Key |
| --- | --- |
| ![仿纸质试卷](assets/readme/sg-exam-paper.jpg) | ![手写答案页](assets/readme/sg-answer-key.jpg) |

## 谁来用

**操作者是成年人**（家长、补习老师、学校老师），读者是孩子。
Claude 个人版（claude.ai 和手机 app）只对 18 岁以上开放，孩子不能自己登录使用。
家长把生成的 HTML 文件发给孩子（WhatsApp、打印都行），孩子打开就能看，不需要账号。

## 四种用法

### A. Claude app（网页 / 手机）——最快上手

1. 打包：`sh tools/package-sg-skill.sh`，生成 `dist/sg-math-mistake-review.zip`
2. claude.ai 上传 zip：Customize → Skills → Upload（新版界面是侧边栏 Plugins → Add → Upload plugin）。需要先在 Settings → Capabilities 打开 code execution
3. 新对话里发错题照片，说"帮我整理成复习单"
4. 下载生成的 `.html`，发给孩子

### B. Claude Code / DeepSeek Harness

```bash
cp -R sg-math-mistake-review ~/.claude/skills/
cp -R sg-math-mistake-review ~/.dsh/skills/     # DeepSeek Harness
```
新会话里给图片路径，说"整理这道错题"即可。

### C. 自家 app 的后端（Claude API）

同一个 zip 用 Skills API 上传（`POST /v1/skills`），在 Messages 请求里通过 `container.skills` 引用，并启用 code execution 工具；生成的 HTML 通过 Files API 取回。
这条路面向未成年人上线，必须满足 Anthropic 对未成年人产品的要求（年龄验证、内容过滤、告知用户在和 AI 交互）以及新加坡 PDPA 儿童数据指南（13 岁以下要家长同意）。

### D. 本地互动版 + SQLite 错题本（DeepSeek Harness / Claude Code / 本机 Python）

在能调用本机 Python 的环境里（在本 skill 目录下），用 `--record-student` 生成复习单，同时把它存进 SQLite：

```bash
python3 scripts/build_worksheet.py --title "Fraction of a remainder" --body body.html \
  --out-dir out --record-student "Child A"
```

默认数据库在 `~/.sg-math-mistake-review/mistakes.db`（用 `--db PATH` 或环境变量 `SG_MISTAKE_DB` 改）。
`Child A` 只是本地档案别名，不会印在复习单上。

打开本地学习看板：

```bash
python3 scripts/study_app.py --open
```

浏览器会打开 `http://127.0.0.1:8765/`。看板有「错题 / 考点 / 给大模型 / 考卷」四个 tab：

- **错题**：搜索、按复习状态筛选；打开单题复习单后可按 **Got it** 或 **Needs practice**，结果写回 SQLite。
- **考点**：按技能和主题统计已掌握 / 待加强 / 未复习，优先显示待加强最多的项目。
- **给大模型**：把全部错题的 Markdown 摘要复制给大模型，或下载 JSON / Markdown 做离线分析。
- **考卷**：选中学生后点「一键生成考卷」，模型会根据薄弱考点生成 5 题左右的针对性练习卷；生成结果自动存入 SQLite，并打开独立的仿纸质考卷页。

命令行也可以直接取摘要：

```bash
python3 scripts/mistake_store.py brief --student "Child A" --out brief.md
python3 scripts/mistake_store.py export --student "Child A" --out mistakes.json
```

看板只监听 `127.0.0.1`。只有你主动复制/下载，或点击「一键生成考卷」时，内容才会发往你配置的模型接口。

### 一键出卷的模型设置

默认目标模型是 DeepSeek（`https://api.deepseek.com`，`deepseek-chat`）。在「考卷」tab 的「模型设置」里填 Base URL、模型名和 API key，保存后即可一键生成。也可以使用任意 OpenAI-compatible 接口（例如本机 `http://127.0.0.1:11434/v1`）；localhost 接口可以不需要 key。

也可以用环境变量（优先于页面里保存的设置）：

```bash
export SG_MISTAKE_LLM_BASE_URL="https://api.deepseek.com"
export SG_MISTAKE_LLM_MODEL="deepseek-chat"
export SG_MISTAKE_LLM_API_KEY="your-api-key"   # 或 DEEPSEEK_API_KEY
```

页面保存的 API key 存在本机 `~/.sg-math-mistake-review/llm.json`（权限 600），不会显示在网页源代码里。点击「一键生成考卷」时，所选学生的错题摘要会发送给你配置的模型接口；摘要会去掉学生别名和本地数据库路径。考卷里的题目和答案解析由模型生成，仍应由家长/老师抽查。

生成的考卷 `/paper/<id>` 是独立网页，不沿用孟菲斯风格：

- **Question Paper**：放在深色桌面上的纸质印刷试卷，含 Name / Class / Date、时间、总分、答题横线；名字留空，适合打印后手写。
- **Answer Key**：蓝墨水手写体答案页，带横线纸背景和红色 ANSWER KEY 印章；数学公式也尽量保持手写视觉。
- 顶部「Print Question Paper」和「Print Answer Key」分别打印当前这一份；打印时自动隐藏网页工具栏和桌面背景。

### 本地演示数据

仓库根目录提供了一份可重建的模拟数据（4 个学生、8 道错题、1 份 mock 考卷）：

```bash
python3 examples/sg-demo/seed.py --db examples/sg-demo/demo.db
python3 sg-math-mistake-review/scripts/study_app.py \
  --db examples/sg-demo/demo.db --open
```

详见 [examples/sg-demo](../examples/sg-demo/README.md)。

## 使用提示

- **拍照前遮住或裁掉姓名、班级、学校**。skill 会把这些从复习单里去掉，但照片本身仍会上传给模型。
- 照片里有答案页最好，没有也行：skill 会自己解题，并用代码复核。
- 复习单顶部出现 ⚠ 框，说明有地方需要大人确认（看不清的数字、答案页和验算结果不一致、年级是推断的）。**不要跳过它。**
- 数学公式靠 KaTeX 渲染，打开时需要联网；断网时会显示原始公式文本，并有提示。页面没有公式时（例如纯几何题）就不加载 KaTeX，离线也能完整显示。
- 单独的 `.html` 文件仍然可以发给孩子/打印；SQLite 错题本和看板需要本机 Python 运行，不是静态文件的一部分。
- 本地看板里的学生档案使用本地别名即可；不要把真实全名、学校等写进别名。单题复习单本身仍然不含这些个人信息。
- 一键出卷需要先在「考卷」tab 配置模型 API key 或本地 OpenAI-compatible 接口；没有配置时按钮会禁用。模型生成的考卷需要人工检查，不能当作官方评分材料。

## 文件

```
sg-math-mistake-review/
├── SKILL.md                     # 主指令（英文，模型读）
├── references/
│   ├── primary-psle.md          # 小学 P1–P6 各年级范围、PSLE 题型、model 方法和解题策略
│   ├── secondary-math.md        # 中学 G1/G2/G3 数学、A-Math 范围、SEC 考试、评分规范
│   ├── presentation.md          # 新加坡书写、记号、精度、几何理由写法、语气
│   ├── terminology.md           # 中文 → 新加坡英文数学术语
│   ├── diagrams.md              # SVG 规范：线段图、几何图、函数图
│   └── output-template.md       # 复习单结构 + 完整示例
├── scripts/build_worksheet.py   # 检查 + 生成互动 HTML（不合格直接拒绝并列出问题）
│                                #   检查项：章节齐全且顺序正确、2 道练习各带答案、SVG 合法/字号/不出界、
│                                #   公式分隔符、LaTeX 里的 %、孩子部分不能有中文和贬义词、无脚本/外链
├── scripts/mistake_store.py     # SQLite 错题库：记录、复习结果、考点汇总、brief / JSON 导出
├── scripts/study_app.py         # 本地看板服务（tab、搜索、复习按钮、下载）
├── scripts/paper_generator.py   # 模型配置 + 一键出卷（OpenAI-compatible / DeepSeek API）
└── assets/
    ├── template.html            # 复习单页面外壳 + tab/交互脚本
    ├── memphis.css              # 孟菲斯主题
    ├── dashboard.html           # 本地错题本看板
    ├── app.css                  # 看板的版式
    ├── paper.html               # 纸质仿真考卷 + 蓝笔手写答案页
    ├── paper.css                # 桌面、纸张纹理、手写体与 A4 打印样式
    └── readme/                  # README 中使用的截图
```

## 已知限制

- 模型的解题和识图仍可能出错。skill 用代码验算加构建检查兜底，但**不能替代老师**。
- 只做数学。题目如果是中文的（比如国内教辅），仍按新加坡课纲讲解，输出英文。
- 课纲依据是调研时（2026 年 12 月）能找到的 MOE/SEAB 文件；标了 [unverified] 的条目尚未核到官方原文。

## 开发

```bash
python3 -m unittest discover -s tests -v   # 构建、SQLite、本地看板和模型出卷测试（仓库根目录）
sh tools/package-sg-skill.sh               # 先跑测试，再打包到 dist/
```
