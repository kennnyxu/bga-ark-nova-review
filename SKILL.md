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
  - `--player <name>`: filter report and compute Loss Gap specifically for `<name>` (recommended in 2P–4P games).
  - `--format json`: emit machine-readable JSON (includes `loss_gap` when applicable).
  - `--out <file>`: save the parsed output to disk.

### Step 2: Load the Strategic Rubric

Read [review-framework.md](./references/review-framework.md) before writing the qualitative analysis so your coaching covers all core Ark Nova dimensions, including multiplayer **Loss Gap Diagnosis** when the player did not finish 1st.

### Step 3: Deliver the Structured Review Report

Combine the parser's quantitative output with qualitative strategic coaching in Chinese (or the user's language), organized into:
1. **对局概览与核心指标**（地图、模式、分数构成、总行动数、单动均分）
2. **输局差距诊断（多人局未获第 1 时必写）**（基于 `你 vs 本局冠军` 差值表，定位是魅力差距、保育差距、升级节奏还是经济落后）
3. **起手 8 留 4 与终局计分卡复盘**（结合实际打法评估留牌合理性）
4. **节奏与行动卡升级复盘**（每个 Break 的行动分配、升级顺位与时机、行动平均强度）
5. **经济、赞助引擎与 X-Token 效率**（每次 Break 收入增长曲线、赞助回本周期、捐款性价比）
6. **动物打出、保育项目与终局冲刺**（折扣利用、展示区直买时机、保育项目槽位与 10 CP 弃计分卡节点）
7. **核心亮点 & 3 条可落地改进建议**（具体到某个 Move/Break 的替代决策）

### Updating Card Data

If new expansions or card updates are added to `Ender-Wiggin2019/Next-Ark-Nova-Cards`, refresh `data/cards_db.json` with:
```bash
python scripts/build_cards_db.py
```
