# Teach Me The Code

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

一个 agent skill：把**真实代码**——一个提交、一个 PR，或者你指定的某一段——讲成一个幻灯片式的交互式网页，可以自动播放，也可以手动一步步推进，批注就钉在代码本身上。

这份交互式网页是代码优先，不是概念优先。它先把这段代码在改动里的位置定位出来，再剥成骨架，拿一份具体数据贴着骨架走一遍，最后把真实世界的复杂性一层层叠回去——直到读者能把原始代码从头读到尾。

> 状态：早期 v1。工作流、文案规则、模板引擎和构建检查脚本都已就位，并已在一个真实提交上完整跑通——已发布的示例见 [`examples/find-my-session-codebuddy-cn/`](examples/find-my-session-codebuddy-cn/)。边角还粗糙。

每份交互式网页都用用户的语言写（内容里带 `lang` 字段），页面界面提供英文和中文两种语言。

[English README](README.md)

## 为什么

大多数代码讲解工具是反着来的：先挑一个概念，再拿代码当例证。读者学完，照样读不懂那个真实的函数。

Teach Me The Code 把顺序倒过来：

1. **定位**——一张抽象过的目录树，讲清目标代码在这次改动里站在什么位置、同提交的其他改动各自在哪。
2. **骨架**——真实代码剥到只剩主干机制：防御性判断、归一化、日志先拿掉，只留主路径。
3. **追踪**——一份具体数据贴着骨架走一遍，旁边有实时变化的状态面板，读者先建立「正常情况长什么样」的心智模型。
4. **真实代码逐层叠加**——回到原文，但只展开有讲解价值的行，套路化的部分用省略带过；每叠一层，讲清它改动了哪几行、为什么必须存在。
5. **收尾**——一句话本质总结、调用方怎么用它，再加一道自测题，测的是换个情形还能不能推对，不测背原文。

## 交互式网页的形态

- PPT 式翻页：**自动播放**（可暂停、可调速），也支持**手动步进**（按钮和方向键）
- 代码批注按业务逻辑单元组织：一个批注把多行代码串成一件事讲，绝不一行配一个批注
- 定位用的目录树在定位场景后收成左边缘抽屉，之后悬浮或点击把手都能打开
- 当前需要关注的行组带呼吸光圈（只有最新一步在闪，已走过的保持静态点亮）
- 明 / 暗双主题（跟随系统，可手动切换），苹果式磨砂玻璃风格
- 每份交互式网页都是一个自包含的 HTML 文件，浏览器直接打开，无需服务器、无依赖

## 安装

本仓库就是一个 skill，遵循通用的 Agent Skills 格式；各 harness 的专门说明会在实测后逐个补上。这个 skill 需要一个能读文件、能跑 shell 命令（Python 3.9 或更高版本、git；Node 可选，只用于 JS 语法检查）、能在用户项目里写文件的 harness。

把这个目录放进（或软链进）你的 agent harness 的 skills 目录即可，例如：

```bash
git clone https://github.com/SomeNoneAI/teach-me-the-code.git
# Claude Code：
mkdir -p ~/.claude/skills
ln -s "$PWD/teach-me-the-code" ~/.claude/skills/teach-me-the-code
# 其他 harness：按各自的 skill 加载约定指向这个目录。
```

## 用法

这样跟你的 agent 说：

> 用 teach-me-the-code 讲一下提交 `<sha>`，讲真正改了行为的那部分。

之后 agent 会：

1. 通读真实代码及其直接上下文（调用方、常量、数据格式来源）。讲提交或 PR 时，读的是那个版本的代码，并把它钉为 `sourceRev`。
2. 选出最值得讲的那一段。
3. 其余改动只在定位场景里交代位置。
4. 把这段代码剥成骨架。
5. 组织场景：定位、骨架、追踪、核心实现、收尾。
6. 在你的项目里写一份 **content JSON**（数据结构见 [`references/content-schema.md`](references/content-schema.md)；建议放在 `.teach-me-the-code/` 文件夹里，并把这个文件夹加进 `.gitignore`），再用 skill 目录的绝对路径跑构建脚本，脚本先检查再生成交互式网页：

```bash
python3 /path/to/teach-me-the-code/scripts/build_deck.py content.json -o deck-<slug>.html
# 只检查、不生成：
python3 /path/to/teach-me-the-code/scripts/build_deck.py content.json --check-only
```

产物是一个单文件 `deck-<slug>.html`，就在你的项目里，浏览器直接打开即可，无需服务器。

## 靠检查，不靠自觉

能机械查的规则都由 `scripts/build_deck.py` 查，有 error 直接**拒绝生成**。warning 不拦生成——比如疑似逐行批注——只标出来留给人工复核。

- 结构：封面卡片 ≤3；定位场景恰好 2 步、恰好 1 个目标行；所有高亮引用必须存在；id 不许重复
- 按行号范围读真实代码：真实代码由脚本按行号范围从源文件读出（可用 `git show` 钉住某个版本），所以交互式网页里永远是它所讲的那个提交的代码
- 流程性文案：文案只许描述代码本身，不许描述交互式网页自身的界面与翻页流程（硬词表命中 = error，软词表命中 = warning）
- 疑似重复表述、逐行批注嫌疑、批注长度、骨架注释里出现原因词、示例数量配给
- 产物内嵌 JS 的语法检查（`node --check`）

脚本查不了的，留在 [`SKILL.md`](SKILL.md) §4 的人工自检清单里：事实溯源、骨架保真、追踪数据手推、示例是否值得配。

文案规则一句话版：同一事实只说一遍；代码注释只写「这一行做什么效果」，批注讲多行串起来的业务逻辑；示例只配给真正反直觉的概念；不加英文小标题（kicker）；真实代码一字不改、标真实行号。

## 仓库结构

```
.
├── SKILL.md                  # skill 本体：工作流、场景序列、文案规则、自检清单
├── assets/
│   └── deck-template.html    # 模板引擎 + 播放器；agent 不许改这个文件
├── references/
│   └── content-schema.md     # agent 要填的 content JSON 数据结构
└── scripts/
    └── build_deck.py         # 检查 + 构建：content JSON -> 单文件交互式网页（HTML）
```

## 路线图

项目方向见 [ROADMAP.md](ROADMAP.md)；紧急事项记录在 [TODOS.md](TODOS.md)。

## 参与贡献

<!-- TODO: 贡献指南。 -->

欢迎 issue 和 PR。

## 许可证

[MIT](LICENSE)
