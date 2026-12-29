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
- **Explicitly flag requirement-ignoring maps & cards** (`⚡ 忽略前置条件能力`, e.g., `Map 6 / 6a 研究院 (Research Institute)` ignoring 1 non-terrain condition, `综合研究员 (Diversity Researcher)` ignoring rock/water, `世界动物园协会大型动物计划 (WAZA Large Animal Program)` ignoring 1 condition for size ≥ 4 animals) whenever analyzing opening hand keeps, enclosure/terrain planning, or why an animal could be played early/late.
- **Mandatory Build Net Cost & Placement/Map Bonus Verification**: Before critiquing any enclosure build or cash spend, ALWAYS inspect `### 7. 建造与地图/放置奖励明细 (Buildings & Placement/Map Bonuses)` from the parser output so you account for immediate placement bonuses (`+5 钱`, `+1 声望`, `+1 X 标记`), recurring map triggers (e.g., `Map 11 洞穴 (Cave)` storing cards for `+2 钱/休息`, `Map 8a 好莱坞山 (Hollywood Hills)` free sponsor draws), **map coverage & remaining buildable spaces** (`地图覆盖与剩余格子`, accounting for `Map A` 4 starting hexes and `山水建 (Build 4)` / `综合研究员 (Diversity Researcher)` lower-bound caveats), and **empty 1–5 hex standard enclosures** (`终局空置标准围栏`).
- **Break Triggerer & Last-2-Breaks Factual Timeline**: Check the `触发者 (Triggered By)` column in Section 3 (`每次休息（Break）经济产出`) to see who pushed breaks, and inspect `### 9. 终局前 2 阶段逐动事实流水 (Last 2 Breaks Action Timeline)` for exact move-by-move strength, X-tokens spent, post-action cash/X/score, and factual summaries (e.g., `协会 II` turns marked `未捐款`).
- **Efficient Single-Pass Invocation Discipline**:
  - For 2P/multiplayer single-game reviews, run `parse_bga_log.py "<log_path>" --format md` **without `--player`** so both target and winner reports are captured in a single pass.
  - When using `--lookup "Card A,Card B"`, omit `input_path` so only the requested card metadata is printed.
  - Rely directly on `parse_bga_log.py` output (Sections 1–9) instead of spawning multiple fragmented scratch Python scripts; if deep counterfactual math is genuinely required, consolidate it into at most **1** verification script.
- **Mandatory Card Access, Release, Rules-Exact Alternatives & Endgame Crossing Verification**: Always check `牌效与轮转指标` (`赞助转化率`, `抢牌 (Snap)` vs `盲抽牌库`, `休息弃牌`, `低强行动 (Str≤2)`), `放生记录 (Releases)` (including appeal loss, freed enclosure/aquarium capacity for follow-up animals, and opponent spillover), and verify exact crossing math (`Appeal + score_from_CP >= 100`) before claiming an earlier endgame trigger would have blocked an opponent. Before recommending ANY alternative move, verify exact Ark Nova rules & state: (1) animal-triggered extra actions (`Action: Sponsors/Association/Cards/Build`, `Determination`) ONLY resolve **after the entire `Animals` action finishes** (never between Animal 1 and Animal 2); (2) `Association II` bonus donation costs **0 extra strength** (with `Veterinarian`, Project + Donate needs only strength 4); (3) for `≤ 25 Appeal` sponsors (`Release Of Patents` Str 5 / `Basic Research` Str 4), verify exact Appeal, `Sponsors` slot position, and `X-Token` balance before proposing a play; (4) clearly distinguish actual missed plays from counterfactual earlier-Snap swaps; (5) follow the official Reputation Track rewards in review-framework.md (Rep 9 has NO reward and is the cap without Cards II; Multiplier tokens come only from 5/8-CP bonus tiles — or Marine Worlds Rep 16 taking a leftover tile — MULTIPLIER_* animals, or map placement bonuses); (6) check Section 6 Conservation Project source labels before claiming a player could have sniped an opponent's 手牌新打 (From Hand) project.
- **Mandatory Impact Magnitude Gate & Opponent-Feed Check**: Always inspect **`实得收益 (Realized Yield)`** in the Sponsors table and **`资敌追踪 (Opponent-Feed Events)`** before judging engine ROI or discard/display mistakes. Before calling ANY single move a "fatal mistake / primary cause of loss", estimate its realistic score swing interval `Δ` and compare `|Δ|` against the final score deficit (`loss_gap.score_diff`). If `|Δ|` is small relative to the deficit (e.g., `< 25%` of total deficit or dependent on unseen-deck RNG), classify it strictly as a **minor micro-optimization (次要微操 / 锦上添花)** rather than a primary cause of loss.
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
