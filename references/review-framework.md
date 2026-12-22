# Ark Nova BGA Strategic Review Framework (Championship Edition)

Use this checklist when turning parsed metrics from `parse_bga_log.py` into high-signal strategic coaching. Incorporates BGA 700+ ELO Marine Worlds meta and championship Chinese Ark Nova methodology (e.g., Bilibili「方舟动物园王后雄」《从入门到进阶冠军教学》: 价值模型、变体评级、开局与盾轨奖励、行动效率与轮转、大规划与小规划).

## 1. Mode & Benchmark Calibration
- **Solo Mode (27 actions: 7-6-5-4-3-2 across 6 rounds / 5 breaks)**:
  - Victory threshold is 100 points (0 in BGA's legacy display).
  - Strong benchmark: 110–125+ pts; elite runs often reach 130+ pts.
  - Because breaks are fixed by turn count, **Break 1–2 compounding income/CP engines** (`园区边门 (Side Entrance)`, `医学突破 (Medical Breakthrough)`, `贩售亭 (Kiosk)` clusters) have massive ROI; **upgrading `协会 II (Association II)`** for donations is usually mandatory when cash is abundant.
  - Target average action strength >= 4.0 and score/action >= 4.0.
- **Multiplayer (2P–4P)**:
  - 2P typically lasts 4–6 breaks (~26–38 actions); 3P/4P often finishes in **4–5 breaks** (fewer breaks = lower ROI for slow per-break sponsors like `医学突破 (Medical Breakthrough)` if played at Break 4!).
  - Track interactive Break timing, Break discards, and Conservation Project slot races (1st slot 5 CP vs 2nd 4 CP vs 3rd 2 CP).

## 2. Macro vs Micro Planning (大规划与小规划) & Map/Variant Synergy
- **Opening Hand (8 Keep 4) & Macro Plan**:
  - Evaluate 4 kept vs 4 discarded cards for **Break 1–2 playability**, **Base Conservation Project alignment**, **Endgame Scoring Card feasibility**, and **Marine Worlds Action Card Variants** (`赞助 2/3/4 (Sponsors 2/3/4)`, `动物 1/3 (Animals 1/3)`, `建造 1/3 (Build 1/3)`, `协会 2/3/4 (Association 2/3/4)`, `抽牌 2/3 (Cards 2/3)`).
  - Flag **never-played opening keeps** and **discarding high-synergy early economy sponsors** (e.g., `食肉动物专家 (Expert In Predators)`, `园区边门 (Side Entrance)`).
- **Mandatory Build Net Cost & Placement/Map Bonus ROI Check (CRITICAL)**:
  - **NEVER criticize an enclosure's cost (e.g., building a size-5 enclosure for a size-3 animal) without FIRST checking Section 7 (`建造与地图/放置奖励明细`)!**
  - Always compute **Net Cost = Build Cost − Immediate Placement Bonuses (`+5 钱`, `+1 声望`, `+1 X 标记`, free draw) − Recurring Map Effect ROI** (e.g., `Map 11 洞穴 (Cave)` storing 1 card = `+2 钱/Break` × remaining breaks + hand-limit shelter; `Map 8a 好莱坞山 (Hollywood Hills)` free sponsor draw; `Map 13 测绘板 (Survey)` quarter recurring bonus).
  - Flag **unfilled special enclosures** (`大型水族馆 (Large Aquarium)`, `大鸟舍 (Large Bird Aviary)`, `爬行动物馆 (Reptile House)`, `抚摸动物园 (Petting Zoo)`) only when they housed 0–1 animals AND yielded minimal placement bonus.
- **Card Detail & Requirement-Ignoring Check**:
  - For every card referenced in the review, explicitly state its cost/strength, enclosure size (+ rock/water/special enclosure), prerequisites, and final effect in bilingual `中文 (English)` format.
  - Explicitly flag `⚡ 忽略前置条件能力` (`Map 6 / 6a 研究院 (Research Institute)` ignoring 1 non-terrain condition, `综合研究员 (Diversity Researcher)` ignoring rock/water, `世界动物园协会大型动物计划 (WAZA Large Animal Program)` ignoring 1 condition for size ≥ 4 animals).

## 3. Action Card Upgrade Order, Variants & Rotation Efficiency (行动效率与轮转)
- **Conditional `建造 II (Build II)` Rule (No Dogmatic Extremes!)**:
  - **Do NOT reflexively 1st-upgrade `建造 II (Build II)`** when standard 1–3 size enclosures suffice; prioritize `动物 II (Animals II)` (reliable +1 `声望 (Reputation)` at strength 5 + double-animal plays) or `协会 II (Association II)` / `赞助 II (Sponsors II)` (ONLY if you actually hold `赞助 II` cards!).
  - **DO upgrade `建造 II (Build II)` 2nd/3rd** when playing a small-animal swarm (needing 10+ builds), filling maps (`Map 5a 主题餐厅`, `Map 13 测绘板`), or holding ≥2 animals for special enclosures. **Never skip `建造 II` while still clicking `建造 I (Build I)` 11–12 times at strength ≤3!**
- **Rotation & Strength Audit**:
  - Flag excessive **`低强行动 (Str ≤ 2)`**, low **`赞助转化率`** (`sponsors_played / sponsors_actions < 0.50` = chronic Sponsors-for-money stalling), and underuse of `机智 (Clever)` / `强化 (Boost)` rotation.
  - Evaluate **Conservation Shield Track (盾轨 2/5/8 CP)** and **Reputation Track (声望 5/8)** reward timing (extra worker vs upgrade vs +5 cash/Break vs +3 X-tokens vs Snapping/Break).

## 4. Card Access Quality: Snapping & Display Takes vs Blind Drawing (牌效与控牌)
- **Check `牌效与轮转指标` in parser output**:
  - Flag **chronic blind-drawing** (`盲抽牌库` high while `抢牌 (Snap)` = 0–1 and `展示区拿牌` low): drawing blind from a 200+ card deck is pure RNG and causes **`休息弃牌 (Break Discards)`** waste.
  - Coach players to use `抽牌 I (Cards I)` strength 5 for **targeted `抢牌 (Snapping)`** of synergistic cards, rush `声望 (Reputation)` to 6+, and use `抽牌 II (Cards II)` to pick known cards from the display.

## 5. Animal/Project Value Model, Release Timing & Endgame Crossing Math
- **Animal & Discount Efficiency**: Check `合作动物园 (Partner Zoo)` discount rate (target ≥65% on hand animals) vs expensive display surcharges, and flag "3-Appeal small-animal traps" that starve midgame Appeal income.
- **Release Timing (`放生记录`)**: Evaluate **early vs late releases**! Releasing a 5–6 Appeal animal in Break 2–3 costs immediate Appeal + multi-break cash income, AND **placing a release project on the shared board can hand an opponent an easy 1st-slot (5 CP) swing** (especially in 3P!).
- **Exact Endgame Crossing Math (CRITICAL)**:
  - Crossing occurs when `Appeal + score_from_CP >= 100` (where `score_from_CP(10) = 6`, and every CP above 10 adds `+3` points).
  - **Before claiming "you should have crossed 1 turn earlier to block opponent's combo"**, verify the exact crossing math AND remember that the opponent still gets 1 final turn (plus any `果断 (Determination)` extra turn!). Only recommend an earlier cross when it actually denies 2+ opponent turns or saves a concrete point swing.

## 6. Actionable Takeaways
Always end with **3 concrete, specific improvements** tied to actual Move numbers / Breaks from the log (not generic Ark Nova platitudes), keeping all game terms in bilingual `中文 (English)` format.

## 7. Multiplayer Loss Gap Diagnosis (`you vs winner`)
When reviewing a lost multiplayer game using `### 输局差距诊断`:
- **Appeal deficit vs Conservation deficit**: Remember 1 CP ≈ 3 Appeal above 10 CP.
- **Tempo & Engine deficit**: Compare `首次升级 Break`, `赞助转化率`, `休息累计现金`, `抢牌次数`, `终局计分卡得分`, and `X 标记利用率`.
- **Batch loss patterns**: Across 5+ losses, prioritize fixing the single largest recurring negative delta shown in `## 输局共性诊断` before optimizing rare edge cases, always enriching cited cards from `data/cards_db.json`.
