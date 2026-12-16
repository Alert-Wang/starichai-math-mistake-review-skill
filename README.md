# math-mistake-review-skill

把数学错题照片变成可复习、可练习、可追踪的学习素材。

这个仓库里有两个互相独立的 skill：

| Skill | 适用对象 | 主要产物 |
|---|---|---|
| **新加坡版** `sg-math-mistake-review/` | Primary 1–6（PSLE）、Secondary 1–4 G1/G2/G3 数学和 A-Math | 互动式 HTML 复习单、SQLite 错题本、本地学习看板、手机拍照上传、模型生成的针对性考卷 |
| **中考版** 仓库根目录 `SKILL.md` | 中国初中数学 / 中考 | Markdown 复习资料，含 SVG 图、错因、解析和 2 道变式题 |

---

## 新加坡版：sg-math-mistake-review

`sg-math-mistake-review/` 按 MOE / SEAB 小学和中学课纲重做，不是中考版的翻译版。
课纲调研和本地化理由见 [docs/sg-localization.md](docs/sg-localization.md)，完整使用说明见 [sg-math-mistake-review/README.md](sg-math-mistake-review/README.md)。

### 功能

- **新加坡课纲对齐**：按 P1–P6、Sec 1–4 G1/G2/G3、A-Math 分档；英文复习单，按新加坡考试风格写解答。
- **指出真正的错因**：根据孩子写的步骤找出具体哪一步错、背后的误区，并给出关键洞察。
- **2 道同技能练习题**：答案折叠隐藏；每题都有 Singapore 风格的 model / working。
- **互动复习单**：孟菲斯（Memphis）风格，题目、考点、错因、关键、解答、练习、家长笔记都是可点击 tab；支持键盘切换和打印。
- **本地 SQLite 错题本**：保存题目、年级、主题、考点、错因、解答、练习和复习结果；默认在 `~/.sg-math-mistake-review/mistakes.db`。
- **本地学习看板**：有「错题 / 考点 / 手机上传 / 考卷」四个 tab；错题用紧凑的三列网格，顶部有最近 14 天的错题时间分布柱状图；可搜索、按状态筛选、查看考点统计。
- **手机拍照上传**：独立的 capture 服务只提供拍照和上传页面；手机浏览器输入配对码后用系统相机拍照，照片存进本机 SQLite 队列。
- **视觉模型草稿**：配置支持图片输入的 OpenAI-compatible 模型后，手机上传会自动生成复习单草稿；未配置时留在待处理队列里，可在电脑上手动生成或重试。
- **一键模型出卷**：从薄弱考点出发，调用 DeepSeek 或任意 OpenAI-compatible 接口生成针对性练习卷；结果存入 SQLite 并可单独打印。
- **仿纸质考卷页**：Question Paper 是桌面上的印刷试卷；Answer Key 是蓝墨水手写体答案页，带横线纸和红色 ANSWER KEY 印章。

### 截图

以下截图来自 [examples/sg-demo](examples/sg-demo/README.md) 的合成数据；考卷由演示用的 `demo-mock-model` 生成，不是真实学生的数据。

| 互动复习单 | 本地错题本看板 |
| --- | --- |
| ![互动复习单](sg-math-mistake-review/assets/readme/sg-review-sheet.png) | ![本地错题本看板](sg-math-mistake-review/assets/readme/sg-dashboard.png) |

| 仿纸质 Question Paper | 蓝墨水手写 Answer Key |
| --- | --- |
| ![仿纸质试卷](sg-math-mistake-review/assets/readme/sg-exam-paper.jpg) | ![手写答案页](sg-math-mistake-review/assets/readme/sg-answer-key.jpg) |

| 看板「手机上传」（演示配对码） | 手机拍照上传页 |
| --- | --- |
| ![看板手机上传](sg-math-mistake-review/assets/readme/sg-upload-tab.png) | ![手机拍照上传页](sg-math-mistake-review/assets/readme/sg-capture-page.png) |

### 快速开始

#### 安装

```bash
# DeepSeek Harness 用户技能目录
cp -R sg-math-mistake-review ~/.dsh/skills/

# Claude Code
cp -R sg-math-mistake-review ~/.claude/skills/
```

Claude app / Claude API、Cursor、Copilot、Gemini CLI 等安装方式见 [新加坡版 README](sg-math-mistake-review/README.md)。
本地互动版只需要 Python 3.8+ 和标准库。

#### 生成复习单

在对话里上传错题照片，让 skill 整理成复习单；如果 skill 在可访问本机文件的 agent 中运行，它会带上 `--record-student` 把同一份复习单记入 SQLite：

```bash
python3 sg-math-mistake-review/scripts/build_worksheet.py \
  --title "Fraction of a remainder" \
  --body body.html --out-dir out --record-student "Child A"
```

学生别名只存在本地，不会印在复习单上。

#### 启动本地看板

```bash
python3 sg-math-mistake-review/scripts/study_app.py --open
```

浏览器打开 `http://127.0.0.1:8765/`。看板默认只监听本机：

- **错题**：搜索、状态筛选；在单题复习单里点 `Got it` / `Needs practice` 会写回 SQLite。
- **考点**：按技能和主题汇总已掌握 / 待加强 / 未复习。
- **手机上传**：配对码、手机拍照页入口、待处理照片队列和视觉模型设置。
- **考卷**：为选中的学生一键生成考卷，查看历史考卷，以及配置模型。

看板顶部还可以下载 JSON / Markdown 摘要，用于离线分析或继续生成针对性练习。

#### 手机拍照上传（可选）

这条链路让手机浏览器用系统相机拍照，把照片上传回本机，再交给视觉模型生成复习单草稿。

```bash
# 终端 1：本地看板
python3 sg-math-mistake-review/scripts/study_app.py --open

# 终端 2：只给手机用的 capture 服务（同一 Wi-Fi 访问时用 --host 0.0.0.0）
python3 sg-math-mistake-review/scripts/capture_server.py --host 0.0.0.0 --port 8766
```

1. 打开看板的「手机上传」tab。页面会显示手机访问地址和一个配对码。
2. 手机连接同一个 Wi-Fi，打开 `http://<这台电脑的局域网 IP>:8766/`，输入配对码。
3. 选择或新建学生代号，点「拍照」，上传照片。配对码在该手机浏览器上长期有效。
4. 在「手机上传」tab 的「视觉模型设置」里填一个支持图片输入的 OpenAI-compatible 接口。配置后，新上传会自动生成复习单草稿；也可以在队列里手动点「生成/重试」。没有配置视觉模型时照片只会停在待处理队列。

也可以用环境变量配置视觉模型（优先于页面保存的设置）：

```bash
export SG_MISTAKE_VISION_BASE_URL="https://api.openai.com/v1"
export SG_MISTAKE_VISION_MODEL="your-vision-model"
export SG_MISTAKE_VISION_API_KEY="your-api-key"
```

`deepseek-chat` 是文本模型，不能直接读图；请配置一个支持图片输入的模型接口（例如 OpenAI、Qwen-VL、Gemini 等兼容接口）。当前实现会把 skill 的参考说明和照片一起发给视觉模型；如果模型上下文不够大，可设 `SG_MISTAKE_VISION_SLIM_REFS=1` 只发核心参考文件。

如需学校网络访问，可以先安装 `cloudflared`，再用 Cloudflare Tunnel；而且**只把 capture 的 8766 端口放进隧道**，不要把看板的 8765 端口暴露到公网：

```bash
cloudflared tunnel --url http://127.0.0.1:8766
```

Quick Tunnel 的随机地址适合试用；长期使用建议在 Cloudflare 配置命名隧道并加上 Cloudflare Access。无论哪种方式，配对码仍然必填。配对码保存在 `~/.sg-math-mistake-review/capture.json`，可在「手机上传」tab 重置；重置后旧手机需要重新配对。

#### 一键生成考卷

1. 在「考卷」tab 选中学生，展开「模型设置」。
2. 默认目标模型是 DeepSeek：Base URL `https://api.deepseek.com`，模型 `deepseek-chat`，填入 DeepSeek API key。
3. 也可以使用任意 OpenAI-compatible 接口；本机接口（如 `http://127.0.0.1:11434/v1`）可以不需要 key。
4. 点击「一键生成考卷」。结果写入 SQLite 并打开 `/paper/<id>`，其中有印刷试卷和手写答案页两个视图，可以分别打印。

也可以用环境变量配置（优先于页面保存的设置）：

```bash
export SG_MISTAKE_LLM_BASE_URL="https://api.deepseek.com"
export SG_MISTAKE_LLM_MODEL="deepseek-chat"
export SG_MISTAKE_LLM_API_KEY="your-api-key"   # 或 DEEPSEEK_API_KEY
```

页面保存的 API key 在本机 `~/.sg-math-mistake-review/llm.json`（权限 600）。只有点击「一键生成考卷」时，所选学生的错题摘要才会发送给配置的模型；摘要会去掉学生别名和本地数据库路径。没有配置模型时按钮会禁用。模型生成的题目、答案和解析需要家长 / 老师抽查。

#### 试试演示数据

```bash
python3 examples/sg-demo/seed.py --db examples/sg-demo/demo.db
python3 sg-math-mistake-review/scripts/study_app.py --db examples/sg-demo/demo.db --open
```

演示包含 5 个模拟学生、13 道模拟错题、复习状态，以及 1 份由本地 mock 模型生成的考卷。详见 [examples/sg-demo/README.md](examples/sg-demo/README.md)。生成的 `demo.db` 已被 git 忽略。

### 隐私与限制

- 复习单上不出现孩子的姓名、班级、学校等个人信息；本地档案建议用昵称 / 代号。
- SQLite 数据库和 API key 只保存在本机；看板默认只监听 `127.0.0.1`。
- 手机上传的原图保存在 `~/.sg-math-mistake-review/uploads/`；配对码和签名密钥保存在 `~/.sg-math-mistake-review/capture.json`。上传通过 Cloudflare Tunnel 时，流量会经过 Cloudflare。
- 如果配置了视觉模型，手机上传会立即把照片和 skill 的参考文本发送到你配置的模型接口；未配置时不发送。自动生成的复习单顶部会有需要家长检查的 ⚠ 提示，**不要跳过人工核对**。
- 数学公式和手写字体通过 CDN 加载 KaTeX / Caveat；断网时会退回系统字体或原始公式文本。
- 模型解题、模型出卷都可能出错。尤其模型生成的考卷不能直接当作官方评分材料，**需要人工检查**。
- 只做数学。误传中文教辅题时，新加坡版仍按新加坡课纲讲解并输出英文。

完整课纲范围、限制和使用提示见 [sg-math-mistake-review/README.md](sg-math-mistake-review/README.md)。

---

## 中考版：math-mistake-review-skill

将初中数学错题照片转化为结构化复习素材的 AI 技能。上传错题图片，自动生成包含原题还原、考点分析、破题关键、答案解析、变式训练和 SVG 几何示意图的完整复习文档。

### 功能

- 从错题图片中识别并还原题目（LaTeX 公式排版）
- 基于 2025-2026 中考数学考纲分析核心考点
- 指出解题的“题眼”和关键逻辑转换步
- 还原完整答案解析
- 生成 2 道同维度、同难度的变式训练题
- 为几何/函数题目自动生成 SVG 示意图
- 输出以考点命名的 Markdown 文件

### 安装

推荐使用 `install.sh`：

```bash
chmod +x install.sh
./install.sh                          # 自动检测平台
./install.sh --platform claude-code   # Claude Code
./install.sh --platform cursor        # Cursor（自动生成 .mdc）
./install.sh --platform copilot       # GitHub Copilot
./install.sh --all                    # 安装到所有检测到的平台
./install.sh --dry-run                # 预览安装路径
```

手动安装时，把仓库根目录的 `SKILL.md`、`references/`、`scripts/`、`assets/` 复制到目标平台的技能目录，目录名使用 `math-mistake-review-skill`。需要格式转换的平台（例如 Cursor、Copilot）建议直接用 `install.sh`。

### 前提条件

- **无需外部 API** — 此 skill 不需要任何 API 密钥
- **无需特定 Python 包** — 辅助脚本仅使用 Python 标准库
- Python 3.8+（仅用于保存输出文件）
- 需要支持图片识别（vision）的 LLM

### 使用示例

#### 示例 1：上传几何错题

```
用户: /math-mistake-review-skill [上传圆的切线证明题照片]

输出: 生成以“圆的切线性质与勾股定理综合”命名的 .md 文件，包含：
  - 原题还原 + SVG 示意图
  - 核心考点：圆的切线性质、勾股定理
  - 破局关键：连接切点与圆心构造直角三角形
  - 答案解析（完整步骤）
  - 2 道变式题 + SVG + 折叠解析
```

#### 示例 2：上传函数错题

```
用户: /math-mistake-review-skill [上传二次函数最值题照片]

输出: 生成以“二次函数区间最值问题”命名的 .md 文件，包含：
  - 原题还原 + 函数图像 SVG
  - 核心考点：二次函数顶点式、对称轴、区间最值
  - 破局关键：判断对称轴是否在给定区间内
  - 答案解析 + 2 道变式题
```

#### 示例 3：上传代数计算错题

```
用户: /math-mistake-review-skill [上传分式方程错题照片]

输出: 生成以“分式方程的解法与增根检验”命名的 .md 文件，包含：
  - 原题还原（本题无需 SVG 示意图）
  - 核心考点：分式方程解法、增根概念
  - 破局关键：去分母后验证解是否使分母为零
  - 答案解析 + 2 道变式题
```

### 故障排除

#### Skill 未被激活

- 确保 skill 安装在正确的目录中
- 在新的对话会话中尝试
- 使用明确的触发短语，如“帮我把这道错题整理成复习素材”

#### 生成的 SVG 不显示

- 确保 Markdown 渲染器支持内联 SVG
- 在支持 SVG 的 Markdown 预览器中查看（VS Code、Typora 等）

#### 变式题计算无解

- 变式题经数值验证后生成，如遇问题可重新运行 skill

---

## 仓库结构

```
starich-ai-math-mistake-review-skill/
├── SKILL.md                    # 中考版主技能文件
├── install.sh                  # 中考版跨平台安装脚本
├── references/                 # 中考版课纲速查
├── scripts/                    # 中考版生成脚本
├── assets/                     # 中考版配置
├── sg-math-mistake-review/     # 新加坡版（独立 skill）
│   ├── SKILL.md
│   ├── scripts/
│   │   ├── build_worksheet.py  # 检查 + 生成互动 HTML
│   │   ├── mistake_store.py    # SQLite 错题本
│   │   ├── study_app.py        # 本地看板 / 复习单 / 考卷服务
│   │   ├── capture_server.py   # 手机拍照上传服务（适合放到 Cloudflare Tunnel）
│   │   ├── capture_auth.py     # 配对码 + 设备 cookie
│   │   ├── vision_generator.py # 视觉模型 → 复习单草稿
│   │   ├── upload_processor.py # 上传队列处理
│   │   └── paper_generator.py  # 模型配置 + 一键出卷
│   ├── assets/                 # Memphis 主题、看板、拍照页、纸质考卷、手写答案页和 README 截图
│   └── references/             # 新加坡课纲、书写规范、术语、图示规范
├── examples/sg-demo/           # 可重建的模拟错题数据
├── tests/                      # 82 项自动测试（含本地 mock 模型与假视觉模型）
├── tools/package-sg-skill.sh   # 打包新加坡版 zip
└── docs/
    └── sg-localization.md      # 新加坡版调研与设计理由
```

## 开发与测试

```bash
python3 -m unittest discover -s tests -v   # 82 项测试
sh tools/package-sg-skill.sh               # 先跑测试，再打包到 dist/
```

- 新加坡版和测试都只需要 Python 标准库；模型出卷和视觉草稿测试使用本地 fake OpenAI-compatible server，不需要真实 API key。
- `dist/` 是生成目录，不提交；`examples/sg-demo/demo.db` 也由 `.gitignore` 忽略。
- 重新打包：`sh tools/package-sg-skill.sh` → `dist/sg-math-mistake-review.zip`。

## 文档

- [新加坡版完整说明](sg-math-mistake-review/README.md)
- [新加坡课纲本地化调研与设计理由](docs/sg-localization.md)
- [本地看板演示数据](examples/sg-demo/README.md)

## 许可

MIT License
