# bga-ark-nova-review

[![CI](https://github.com/kennnyxu/bga-ark-nova-review/actions/workflows/ci.yml/badge.svg)](https://github.com/kennnyxu/bga-ark-nova-review/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](https://www.python.org/)

一套开源的 **Board Game Arena (BGA)《方舟动物园》（Ark Nova）** 复盘工具包与 AI Agent Skill：  
提供 **浏览器一键输局归档书签** + **基于 `Next-Ark-Nova-Cards` 卡牌库的零依赖 Python 解析器** + **多人输局差距诊断（你 vs 本局冠军）**，帮助玩家快速定位自己在节奏、升级、经济与保育上的核心短板。

An open-source toolkit and AI Agent Skill for reviewing **Board Game Arena (BGA) Ark Nova** replays: includes **browser bookmarklets** for deduplicated loss archiving, a **zero-dependency Python log parser** enriched with `Next-Ark-Nova-Cards` metadata (Base + Marine Worlds), and **multiplayer Loss Gap Analysis (`you vs winner`)**.

---

## 核心特性 / Features

- **⚡ 浏览器输局全自动归档书签（[`bookmarklets/install.html`](./bookmarklets/install.html) · v2.5）**
  - **真机适配 BGA `/gamestats` 战绩表（`#gamelist_inner` + `#see_more_tables`）与 `/player` 动态流**，自动跳过 `(Table abandoned)` 废弃局
  - **一键增量同步**：`localStorage` 自动记住玩家名与筛选偏好；支持 **「遇本地已有ID即停翻」**，每次打完新局只需点一下，绝不重复翻页或重抓
  - **本地文件夹直存 & 残缺自动修复**：基于 Chrome / Edge 原生 `showDirectoryPicker` API 直接写入本地目录；自动校验文件完整性，发现未加载完的空壳日志自动标为 `⚠️残缺重下` 并重抓覆盖
  - **四层防无限翻页 + 安全限速熔断**：实时侦测 `No more results` 提示、尾页不足 10 条早停、每批上限可调（默认 `20`）、`2.5s–4s` 随机抖动间隔、遇限流/登录失效自动熔断、失败局一键重试
- **📊 零依赖本地解析与多人输局差距引擎（[`scripts/parse_bga_log.py`](./scripts/parse_bga_log.py)）**
  - 纯 Python 3.10+ 标准库，无需 `pip install`
  - 内置 `Next-Ark-Nova-Cards` **292 张卡牌 + 25 张地图**（基础版 + 海洋世界扩展，全术语中英双语 `中文 (English)` 展示：卡牌名、行动卡、标签、前置条件、能力关键词与特殊围栏）
  - **精确行动数与牌效轮转诊断**：准确区分 **X 行动（`x_actions`）** 与 **乘数标记（`multiplier_uses`）**（与 BGA 真实回合数 100% 对齐），并自动追踪每次建造触发的**放置奖励与地图特效**（如 `Map 11 洞穴` 存牌、`Map 8 好莱坞山` 抽赞助、`Map 13` 区域奖）、**放生退魅与腾出围栏**，以及**抢牌/展示区拿牌 vs 盲抽牌库**与**机智/强化轮转**指标
  - **后验最大重合起手归属**：自动修正多人局后手 POV 时 BGA `You draw / You discard` 顺序错位，精准还原双方起手 8 留 4 与终局计分卡
  - **输局差距诊断（Loss Gap Analysis）**：自动生成 **你 vs 本局冠军** 差值对比表，并在多局汇总中输出**输局共性诊断**与**低胜率地图**
- **🤖 开箱即用的冠军级 Agent Skill（[`SKILL.md`](./SKILL.md) + [`references/review-framework.md`](./references/review-framework.md) + [`references/wanghouxiong-guide.md`](./references/wanghouxiong-guide.md)）**
  - 内置冠军教学知识库（BGA 前十升级率基准、曹大师价值模型、海洋扩 20 张变体行动卡与 81 张赞助商全卡评级、5/8 盾轨奖励梯度）
  - 支持一键安装到 Antigravity（`~/.gemini/config/skills/bga-ark-nova-review`）或任何兼容 `SKILL.md` 的 AI Agent，直接对话贴入日志或指定文件夹即可输出教练级复盘报告

---

## 3 分钟保姆级上手教程 / Quick Start

### 第 1 步：下载仓库 / Clone Repository

```bash
git clone https://github.com/kennnyxu/bga-ark-nova-review.git
cd bga-ark-nova-review
```

> 环境要求：Python 3.10+（无需任何第三方依赖）；浏览器书签建议使用最新版 **Chrome** 或 **Edge**（支持本地文件夹直存）。

### 第 2 步：安装浏览器归档书签（只需 5 秒）

1. 用 Chrome 或 Edge 打开本地文件 [`bookmarklets/install.html`](./bookmarklets/install.html)。
2. 按 `Ctrl + Shift + B` 显示浏览器书签栏。
3. 按住蓝色按钮 **「BGA 输局全自动归档」**，**直接拖到书签栏松手**即可（绿色按钮「BGA 存单局日志」可按需一并拖入）。

### 第 3 步：在 BGA 战绩页一键归档输局日志

> ⚠️ **注意**：目前解析脚本面向 BGA **英文界面**导出的回放日志（`Game log`）。若你的 BGA 为中文界面，建议先将 BGA 语言临时切换为 English 再导出。

1. 在浏览器登录 Board Game Arena，进入你的历史战绩页：  
   `https://boardgamearena.com/gamestats?player=<你的玩家ID>`  
   *(推荐在顶部 `By game` 筛选框中选择 **Ark Nova**，只看方舟动物园战绩。)*
2. 点击书签栏里的 **「BGA 输局全自动归档」**，右上角会弹出控制面板（确认标题为 **`v2.5`**）。
3. 点击 **「⚡ 一键增量同步（选目录 → 翻页 → 导出）」**：
   - 选择一个本地文件夹存放日志（例如桌面新建一个 `BGA` 文件夹），浏览器询问读写权限时点「允许」；
   - 如果浏览器拦截了临时回放标签页弹窗，点击地址栏右侧的弹窗拦截图标并选择 **始终允许 `boardgamearena.com`**；
   - 脚本会自动完成查重 → 翻页（遇本地已有 ID 或到尾页自动停）→ 温和限速逐局保存 `arknova_<桌号>.txt` 到你选的文件夹！

### 第 4 步：生成结构化复盘报告

#### 方式 A：命令行直接生成（纯本地，无需 AI）

```bash
# 1. 分析单局对局（输出 Markdown）
python scripts/parse_bga_log.py path/to/arknova_900000002.txt --player YourBGAName --format md

# 2. 分析整个文件夹的全部输局并保存报告文件
python scripts/parse_bga_log.py path/to/BGA_logs --player YourBGAName --format md --out review_report.md

# 3. 如果你用单局书签下载到了浏览器默认 Downloads 目录，可加 --sync-downloads 自动归档并解析
python scripts/parse_bga_log.py path/to/BGA_logs --sync-downloads --player YourBGAName --format md

# 4. 导出机器可读 JSON（含完整 loss_gap 字段，方便二次统计/画图）
python scripts/parse_bga_log.py path/to/arknova_900000002.txt --player YourBGAName --format json --out report.json

# 5. 按需查询任意卡牌的完整双语四要素（无需手写脚本）
python scripts/parse_bga_log.py --lookup "Cougar,Science Museum"
```

#### 方式 B：作为 AI Agent Skill 使用（强烈推荐）

运行一键同步脚本安装到全局 Skill 目录：

```bash
python scripts/install_skill.py
```

安装完成后，在 Antigravity 或兼容 `SKILL.md` 的 AI 助手中直接发一句话即可自动出深度教练报告：
- `帮我深度复盘 ~/Desktop/BGA/arknova_123456789.txt 这局`
- `帮我分析 ~/Desktop/BGA 文件夹里所有的输局，找出我的共性短板`

---

## 输出效果示例 / Sample Output

在多人输局中，脚本会自动生成 **「输局差距诊断（你 vs 本局冠军）」** 对比表：

```markdown
### 输局差距诊断（你：`DemoPlayer` 第 2 名 vs 本局冠军：`ChampPlayer`）
| 指标 | 你 | 冠军 | 差值（你 - 冠军） |
| :--- | :---: | :---: | :---: |
| 总分 (Score) | 70 | 108 | -38 |
| 魅力 (Appeal) | 48 | 72 | -24 |
| 保育 (Conservation) | 14 | 20 | -6 |
| 总行动数 (Actions) | 7 | 7 | 0 |
| 其中 X 行动 (X-Actions) | 1 | 0 | +1 |
| 首次升级 (First Upgrade Break) | 2 | 1 | +1 |
| 升级卡总数 (Upgrades) | 1 | 2 | -1 |
| 打出动物数 (Animals) | 2 | 2 | 0 |
| 打出赞助数 (Sponsors) | 1 | 2 | -1 |
| 支持保育项目 (Projects) | 1 | 2 | -1 |
| 捐款保育 (Donation CP) | 0 | 1 | -1 |
| 休息累计现金 (Break Income) | 48 | 72 | -24 |
```

多局汇总会自动输出 **「输局共性诊断」** 与 **低胜率地图**：

```markdown
## 输局共性诊断（基于 10 场多人输局 vs 本局冠军）
- **场均总分差距**：-26.5（魅力 -14.2 / 保育 -4.1）
- **场均引擎与数量差距**：动物 -2.1 / 赞助 -1.4 / 保育项目 -0.8 / 捐款保育 -0.5
- **场均节奏与经济差距**：行动数 -1.2 / 首次升级 Break +0.8 / 休息现金收入 -18.0
- **低胜率地图**：Map 8a (0/4, 0.0%), Map 6a (0/3, 0.0%)
```

---

## 目录结构 / Repository Layout

```text
bga-ark-nova-review/
├── .github/workflows/ci.yml     # GitHub Actions CI（书签构建校验 + Python/Node 自动化测试）
├── README.md
├── LICENSE                      # MIT License
├── SKILL.md                     # AI Agent Skill 定义入口
├── references/
│   ├── review-framework.md      # 战略复盘与多人输局差距评估框架
│   └── wanghouxiong-guide.md    # 冠军教学核心知识库（价值模型/变体评级/81 张赞助全评级）
├── bookmarklets/
│   ├── src/
│   │   ├── archive_losses.js    # 输局归档书签源码（v2.5）
│   │   └── export_single.js     # 单局回放导出书签源码
│   ├── template.html            # 安装页 HTML 模板
│   └── install.html             # 构建产物：浏览器一键拖拽安装页
├── scripts/
│   ├── build_bookmarklets.py    # 书签单行编译与 Node.js 语法校验
│   ├── build_cards_db.py        # 从 Next-Ark-Nova-Cards 拉取编译卡牌数据库
│   ├── parse_bga_log.py         # 核心日志解析器与输局差距诊断引擎
│   └── install_skill.py         # 一键同步到 ~/.gemini/config/skills/bga-ark-nova-review
├── data/
│   └── cards_db.json            # 编译后的卡牌与地图数据库（292 卡 + 25 图）
└── tests/
    ├── fixtures/                # 脱敏的 Solo 与 2P 多人测试日志样本
    ├── test_parser.py           # Python 单元测试（21 项用例含零隐私泄露检查）
    └── test_bookmarklets.mjs    # Node.js 书签测试（8 项用例含真机 DOM 规则校验）
```

---

## 开发与维护 / Development & Testing

```bash
# 重新编译 bookmarklets/install.html（自动用 Node.js 校验单行语法）
python scripts/build_bookmarklets.py

# 运行 Python 单元测试（21 项）
python -m unittest discover -s tests -v

# 运行 Node.js 书签逻辑测试（8 项）
node tests/test_bookmarklets.mjs

# 从 Next-Ark-Nova-Cards 拉取最新卡牌/扩展数据并更新 data/cards_db.json
python scripts/build_cards_db.py
```

---

## 常见问题 / FAQ

1. **为什么点击导出时，某些很早以前的局显示「⏭️无日志」或超时？**  
   BGA 仅对当前登录账号有权查看的已结束对局提供完整回放文本（部分过期归档或免费账号的历史回放可能受 BGA 会员权限限制）。遇到无日志对局脚本会自动快跳，遇到偶发超时可点 **「🔁 重试失败局」**。
2. **如果以后 BGA 改版导致翻页或识别失效怎么办？**  
   点击书签面板底部的 **「🔍 复制页面DOM诊断」** 按钮，将复制出来的脱敏 JSON 贴进 Issue，即可快速定位新 DOM 结构。
3. **为什么推荐在 Chrome / Edge 中使用？**  
   Chrome 与 Edge 原生支持 `File System Access API`（`showDirectoryPicker`），允许书签直接读取本地目录做去重、自动修复残缺文件并直存。其他浏览器会退回默认下载模式，此时配合 `parse_bga_log.py --sync-downloads` 一样可用。

---

## 致谢与免责声明 / Credits & Disclaimer

- **卡牌与地图数据致谢**：源自开源项目 [**Ender-Wiggin2019/Next-Ark-Nova-Cards**](https://github.com/Ender-Wiggin2019/Next-Ark-Nova-Cards)。
- **合规声明**：
  - 本项目**仅用于个人已结束对局的复盘与打法分析**，绝不提供任何实时排位辅助功能。
  - 浏览器书签仅在用户本人已登录的浏览器会话中按温和随机间隔读取个人有权查看的历史回放，**不存储、不上传任何密码、Cookie 或个人隐私数据**。
  - 请严格遵守 [Board Game Arena 服务条款](https://boardgamearena.com/legal)，请勿修改代码移除限速或用于高频批量抓取。
