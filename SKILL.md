---
name: bga-ark-nova-review
description: >-
  Parses Board Game Arena (BGA) Ark Nova replay text logs (single game or batch folder)
  using the Next-Ark-Nova-Cards database, computes multiplayer loss-gap diagnostics, and
  generates structured strategic review reports. Use when the user pastes an Ark Nova BGA
  game log, provides a .txt log file/folder, or asks to analyze or review their Ark Nova
  gameplay on BGA.
---

# BGA Ark Nova Replay Review (`bga-ark-nova-review`)

This skill parses English BGA Ark Nova replay logs (including full-page Ctrl+A copies or
bookmarklet exports from `boardgamearena.com/gamereview?table=...`), enriches every card
and map with metadata from `Ender-Wiggin2019/Next-Ark-Nova-Cards` (cost, size, tags,
abilities, zh-CN & EN names), computes multiplayer **Loss Gap Analysis (`you vs winner`)**,
and produces a structured coaching/review report.

## Bundled Assets

- Parser & analytics script: [parse_bga_log.py](./scripts/parse_bga_log.py)
- Card DB builder (refresh from GitHub): [build_cards_db.py](./scripts/build_cards_db.py)
- Compiled card database: [cards_db.json](./data/cards_db.json) (292 cards + 25 maps, Base + Marine Worlds)
- Strategic review rubric: [review-framework.md](./references/review-framework.md)
- Championship coaching knowledge base (Wang Houxiong 9-episode distilled guide, incl. 81-card Marine Worlds Sponsor Tier List): [wanghouxiong-guide.md](./references/wanghouxiong-guide.md)
- One-click browser bookmarklets installer: [install_bookmarklets.html](./resources/install_bookmarklets.html) (supports both `/gamestats` table & `/player` feed; local folder dedup, auto-pagination, throttled export with rate-limit circuit breaker)

## Workflow

### Step 1: Obtain & Parse the Log

- **If the user provides a `.txt` file or directory** (e.g. `~/Desktop/BGA`):
  ```bash
  python scripts/parse_bga_log.py "<path_to_txt_or_dir>" --sync-downloads --format md
  ```
  *(Run from the skill directory, or use the full path to `scripts/parse_bga_log.py`. Pass `--sync-downloads` when targeting a folder so any newly exported `arknova_*.txt` files in `~/Downloads` are automatically moved into the target folder before parsing.)*
- **If the user pastes raw log text directly into chat**:
  Save the pasted text to a temporary `.txt` file in the scratch directory and run `parse_bga_log.py` on it.
- **Optional flags**:
  - `--player <name>`: filter report to `<name>` only (recommended for batch folder summaries to aggregate your Loss Gap stats; for 2P/multiplayer single-game reviews, omit `--player` so both your Loss Gap table and the winner's full breakdown are rendered in one pass).
  - `--format json`: emit machine-readable JSON (includes `loss_gap` when applicable).
  - `--out <file>`: save the parsed output to disk.
  - `--lookup "Card A,Card B"`: look up arbitrary cards in `data/cards_db.json` with full bilingual metadata (no custom Python script needed).

### Step 2: Load the Strategic Rubric

Read [review-framework.md](./references/review-framework.md) and [wanghouxiong-guide.md](./references/wanghouxiong-guide.md) before writing the qualitative analysis so your coaching covers all core Ark Nova dimensions (value model, Marine Worlds variant tiering, 5/8 shield bonuses, action rotation, and multiplayer **Loss Gap Diagnosis** when the player did not finish 1st).

### Step 3: Deliver the Structured Review Report

Combine the parser's quantitative output with qualitative strategic coaching in Chinese (or the user's language).

**Mandatory Card & Map Detail Rules (Applies to Single-Game Reviews, Batch Summaries, Habit Audits & Card Comparisons)**:
- **Every card mentioned in the review** (whether in a single-game breakdown, multi-game batch summary, recurring-habit audit, or good/bad card list) MUST explicitly list its **费用/强度、占格子数（含岩/水/特殊围栏）、前置条件、最终效果** using this format (read directly from parser output or `data/cards_db.json`):
  - **Animal**: `中文名 (English Name)｜费用 X / 占格 Y（含岩石/水域/特殊围栏）｜前置：...｜效果：...`
  - **Sponsor**: `中文名 (English Name)｜强度 X｜前置：...｜效果：...`
  - **Endgame Scoring / Project**: `中文名 (English Name)｜效果/条件：...`
- **Custom Aggregation Scripts & Built-in Lookups**: Read **阶段资源与撞线轨迹表 (Break Resource & Crossing Snapshots)**, **终局撞线验算轨迹 (Endgame Crossing Math)**, and **`### 8. 本局其他提及卡牌元数据速查 (Other Mentioned Cards)`** directly from `parse_bga_log.py` output (and use `--lookup "Card A,Card B"` for any extra card not listed) instead of writing ad-hoc Python lookup/scoring scripts. If you write a custom script over `parse_bga_log.py --format json` for multi-game statistics or habit analysis, enrich every referenced card via `data/cards_db.json` (or `CardDB.format_card(..., with_meta=True)`) instead of printing bare card names.
- **Efficient Single-Pass Invocation Discipline**:
  - For 2P/multiplayer single-game reviews, run `parse_bga_log.py "<log_path>" --format md` **without `--player`** so both target and winner reports are captured in a single pass.
  - When using `--lookup "Card A,Card B"`, omit `input_path` so only the requested card metadata is printed.
  - Rely directly on `parse_bga_log.py` output (Sections 1–9) instead of spawning multiple fragmented scratch Python scripts; if deep counterfactual math is genuinely required, consolidate it into at most **1** verification script.
- **Mandatory Pre-Critique Fact & Rules Verification**: Before critiquing any move or recommending any alternative, ALWAYS cross-check the parser's factual outputs (Header `地图解锁结构 (Map Unlocks)` & `⚡ 忽略前置条件能力`; Section 1 `协会行动与工人明细`; Section 3 `触发者`/`工人`/阶段资源及撞线轨迹; Section 4 `实得收益`; Section 6 项目来源/`牌效与轮转指标`/`放生记录`/`资敌追踪`; Section 7 净成本/地图覆盖/空置标准围栏; Section 9 逐动流水与 `~` Trade 近似值) and enforce every **CRITICAL** rules-exact gate in [review-framework.md](./references/review-framework.md) (extra-action timing, `协会 II` 0-strength donation, Rep 5–16 rewards, project ownership, worker count & map unlocks, endgame crossing math, and the impact magnitude gate comparing `|Δ|` against `loss_gap.score_diff`).
- **Bilingual Game Terminology (`中文 (English)`)**: Every game term in the review report — including card names, action cards (`动物 (Animals)`, `协会 (Association)`, `建造 (Build)`, `抽牌 (Cards)`, `赞助 (Sponsors)`), tags/requirements (`鸟类 (Bird)`, `食肉动物 (Predator)`, `岩石 (Rock)`, `水域 (Water)`), animal abilities (`拾荒 (Scavenging)`, `狩猎 (Hunter)`, `群居 (Flocking)`), enclosures (`大鸟舍 (Large Bird Aviary)`), maps, and core resources (`魅力 (Appeal)`, `保育 (Conservation)`, `声望 (Reputation)`, `X 标记 (X-Token)`) — MUST be displayed in bilingual `中文 (English)` format.

Organize the report into:
1. **对局概览与核心指标**（地图及其特殊效果、是否具备忽略前置条件能力、模式、分数构成、总行动数、单动均分）
2. **输局差距诊断（多人局未获第 1 时必写）**（基于 `你 vs 本局冠军` 差值表，定位是魅力差距、保育差距、升级节奏还是经济落后）
3. **起手 8 留 4 与终局计分卡复盘**（逐张列出费用/栏位/前置条件/效果，结合地图与忽略前置能力评估留牌与可行性）
4. **节奏与行动卡升级复盘**（每个 Break 的行动分配、升级顺位与时机、行动平均强度）
5. **经济、赞助引擎与 X-Token 效率**（每次 Break 收入增长曲线、赞助前置/效果与回本周期、捐款性价比）
6. **动物打出、保育项目与终局冲刺**（逐只列出费用/占格/岩水/前置条件/最终效果及忽略条件标记、保育项目槽位与 10 CP 弃计分卡节点）
7. **核心亮点 & 3 条可落地改进建议**（具体到某个 Move/Break 的替代决策）

### Updating Card Data

If new expansions or card updates are added to `Ender-Wiggin2019/Next-Ark-Nova-Cards`, refresh `data/cards_db.json` with:
```bash
python scripts/build_cards_db.py
```
