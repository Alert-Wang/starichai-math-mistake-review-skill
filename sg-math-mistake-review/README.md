# sg-math-mistake-review — 新加坡数学错题复习单

把新加坡孩子的数学错题照片，变成一页手机上能直接看、也能打印的英文复习单（HTML）：

1. 原题还原（含图）
2. 对应 MOE 课纲知识点
3. **错在哪**：看孩子的草稿，指出具体哪一步、背后的误区
4. 解题关键（1–2 句）
5. 新加坡考试规范的完整解答：小学用线段图（model）加 units 解法，中学写全步骤，几何要写理由
6. 2 道同技能变式题，解答折叠隐藏
7. 可选的中文**家长笔记**：家长用中文提问时自动加上

覆盖 Primary 1–6（PSLE）、Secondary 1–4 G1/G2/G3 数学和 Additional Mathematics。
与中考版（仓库根目录的 `SKILL.md`）是两个独立 skill，改动和理由见 `../docs/sg-localization.md`。

## 谁来用

**操作者是成年人**（家长、补习老师、学校老师），读者是孩子。
Claude 个人版（claude.ai 和手机 app）只对 18 岁以上开放，孩子不能自己登录使用。
家长把生成的 HTML 文件发给孩子（WhatsApp、打印都行），孩子打开就能看，不需要账号。

## 三种用法

### A. Claude app（网页 / 手机）——最快上手

1. 打包：`sh tools/package-sg-skill.sh`，生成 `dist/sg-math-mistake-review.zip`
2. claude.ai 上传 zip：Customize → Skills → Upload（新版界面是侧边栏 Plugins → Add → Upload plugin）。需要先在 Settings → Capabilities 打开 code execution
3. 新对话里发错题照片，说"帮我整理成复习单"
4. 下载生成的 `.html`，发给孩子

### B. Claude Code

```bash
cp -R sg-math-mistake-review ~/.claude/skills/
```
新会话里给图片路径，说"整理这道错题"即可。

### C. 自家 app 的后端（Claude API）

同一个 zip 用 Skills API 上传（`POST /v1/skills`），在 Messages 请求里通过 `container.skills` 引用，并启用 code execution 工具；生成的 HTML 通过 Files API 取回。
这条路面向未成年人上线，必须满足 Anthropic 对未成年人产品的要求（年龄验证、内容过滤、告知用户在和 AI 交互）以及新加坡 PDPA 儿童数据指南（13 岁以下要家长同意）。

## 使用提示

- **拍照前遮住或裁掉姓名、班级、学校**。skill 会把这些从复习单里去掉，但照片本身仍会上传给模型。
- 照片里有答案页最好，没有也行：skill 会自己解题，并用代码复核。
- 复习单顶部出现 ⚠ 框，说明有地方需要大人确认（看不清的数字、答案页和验算结果不一致、年级是推断的）。**不要跳过它。**
- 数学公式靠 KaTeX 渲染，打开时需要联网；断网时会显示原始公式文本，并有提示。页面没有公式时（例如纯几何题）就不加载 KaTeX，离线也能完整显示。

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
├── scripts/build_worksheet.py   # 检查 + 生成 HTML（不合格直接拒绝并列出问题）
│                                #   检查项：章节齐全且顺序正确、2 道练习各带答案、SVG 合法/字号/不出界、
│                                #   公式分隔符、LaTeX 里的 %、孩子部分不能有中文和贬义词、无脚本/外链
└── assets/template.html         # 手机优先的页面外壳
```

## 已知限制

- 模型的解题和识图仍可能出错。skill 用代码验算加构建检查兜底，但**不能替代老师**。
- 只做数学。题目如果是中文的（比如国内教辅），仍按新加坡课纲讲解，输出英文。
- 课纲依据是调研时（2026 年 12 月）能找到的 MOE/SEAB 文件；标了 [unverified] 的条目尚未核到官方原文。

## 开发

```bash
python3 -m unittest discover -s tests -v   # 构建脚本测试（仓库根目录）
sh tools/package-sg-skill.sh               # 先跑测试，再打包到 dist/
```
