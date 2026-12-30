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
  - Track interactive Break timing, **Break triggerer (`触发者`)** vs per-break engine income (`休息现金 + X 标记` — avoid pushing breaks with excess cash when feeding a stronger per-break opponent engine like `技术研究所`/`园区边门`/`Map 5a`), Break discards, and Conservation Project slot races (1st slot 5 CP vs 2nd 4 CP vs 3rd 2 CP).

## 2. Macro vs Micro Planning (大规划与小规划) & Map/Variant Synergy
- **Opening Hand (8 Keep 4) & Macro Plan**:
  - Evaluate 4 kept vs 4 discarded cards for **Break 1–2 playability**, **Base Conservation Project alignment**, **Endgame Scoring Card feasibility**, and **Marine Worlds Action Card Variants** (`赞助 2/3/4 (Sponsors 2/3/4)`, `动物 1/3 (Animals 1/3)`, `建造 1/3 (Build 1/3)`, `协会 2/3/4 (Association 2/3/4)`, `抽牌 2/3 (Cards 2/3)`).
  - Flag **never-played opening keeps** and **discarding high-synergy early engines** (e.g., `科学图书馆 (Science Library)`, `技术研究所 (Technology Institute)`, `探险家 (Explorer)`, `联邦资助金 (Federal Grants)`).
- **Mandatory Build Net Cost & Placement/Map Bonus ROI Check (CRITICAL)**:
  - **NEVER criticize an enclosure's cost (e.g., building a size-5 enclosure for a size-3 animal) without FIRST checking Section 7 (`建造与地图/放置奖励明细`)!**
  - Always compute **Net Cost = Build Cost − Immediate Placement Bonuses (`+5 钱`, `+1 声望`, `+1 X 标记`, free draw) − Recurring Map Effect ROI** (e.g., `Map 11 洞穴 (Cave)` storing 1 card = `+2 钱/Break` × remaining breaks + hand-limit shelter; `Map 8a 好莱坞山 (Hollywood Hills)` free sponsor draw; `Map 13 测绘板 (Survey)` quarter recurring bonus).
  - Inspect **Map Coverage & Remaining Spaces** (`地图覆盖与剩余格子`) and **Empty Standard Enclosures** (`终局空置标准围栏`) in Section 7: account for `Map A` starting with a pre-placed size-3 enclosure + kiosk (4 hexes), `海底隧道 (Underwater Tunnel)` occupying 2 water spaces (0 buildable hexes), and treat remaining hexes as a **lower bound (`≥`)** whenever `山水建 (Build 4)` or `综合研究员 (Diversity Researcher)` can cover rock/water spaces.
  - Flag **unfilled special enclosures** (`大型水族馆 (Large Aquarium)`, `大鸟舍 (Large Bird Aviary)`, `爬行动物馆 (Reptile House)`, `抚摸动物园 (Petting Zoo)`) only when they housed 0–1 animals AND yielded minimal placement bonus.
- **Card Detail & Requirement-Ignoring Check**:
  - For every card referenced in the review, explicitly state its cost/strength, enclosure size (+ rock/water/special enclosure), prerequisites, and final effect in bilingual `中文 (English)` format.
  - Explicitly flag `⚡ 忽略前置条件能力` (`Map 6 / 6a 研究院 (Research Institute)` ignoring 1 non-terrain condition, `综合研究员 (Diversity Researcher)` ignoring rock/water, `世界动物园协会大型动物计划 (WAZA Large Animal Program)` ignoring 1 condition for size ≥ 4 animals).
  - **Symmetric Fixed-Map Detection**: On BGA fixed-map tables, the log may omit `<player> will play Map ...`; always infer the map from recurring triggers (e.g., `sells 1 card(s) for 3 money` = `Map 4a 商业港口 (Commercial Harbor)`).

## 3. Action Card Upgrade Order, Variants & Rotation Efficiency (行动效率与轮转)
- **Conditional `建造 II (Build II)` Rule (No Dogmatic Extremes!)**:
  - **Do NOT reflexively 1st-upgrade `建造 II (Build II)`** when standard 1–3 size enclosures suffice; prioritize `动物 II (Animals II)` (reliable +1 `声望 (Reputation)` at strength 5 + double-animal plays), `赞助 II (Sponsors II)` (especially strong with T0/T0.5 Marine Worlds variants `赞助 2/4 (Sponsors 2/4)`, or when holding `赞助 II` / multiple strong sponsors), or `抽牌 II (Cards II)` / `协会 II (Association II)`.
  - **DO upgrade `建造 II (Build II)` 2nd/3rd** when playing a small-animal swarm (needing 10+ builds), filling maps (`Map 5a 主题餐厅`, `Map 13 测绘板`), or holding ≥2 animals for special enclosures. **Never skip `建造 II` while still clicking `建造 I (Build I)` 11–12 times at strength ≤3!**
- **Rotation, Action Ordering & Rules-Exact Alternative Checks (CRITICAL)**:
  - Flag excessive **`低强行动 (Str ≤ 2)`**, low **`赞助转化率`** (`sponsors_played / sponsors_actions < 0.50` = chronic Sponsors-for-money stalling), repeated `协会 2 (Association 2)` strength-5 worker hires that delay 1st upgrade to Break 3, and underuse of `机智 (Clever)` / `强化 (Boost)` rotation.
  - **Extra Action Timing Rule (`Action: Sponsors / Association / Cards / Build` & `果断 (Determination)`)**: An animal-triggered extra action ALWAYS resolves **after the entire `动物 (Animals)` action finishes** — NEVER between the 1st and 2nd animal of `动物 II (Animals II)`! Before recommending a `≤ 25 魅力` sponsor (`发布专利 (Release Of Patents)` Str 5, no `赞助 II` req; `基础研究 (Basic Research)` Str 4, requires `赞助 II`), ALWAYS verify: (a) the exact `魅力 (Appeal)` before each animal, (b) `赞助 (Sponsors)` slot position and `X 标记 (X-Token)` count before the `动物` turn (playing Sponsors first with X is lossless), or (c) explicitly account for forfeiting the 2nd animal if playing `动物` first.
  - **`协会 II (Association II)` Donation & `兽医 (Veterinarian)` Rule**: The bonus donation on `协会 II` costs **0 extra action strength**. With `兽医 (Veterinarian)` in play, `Support Conservation Project + Donate` requires only **strength 4** (flag overpaying an extra X-token to reach strength 5).
  - **Discard Pile, Sponsor Preconditions & Track Timing**: Flag playing `驯马师 (Horse Whisperer)` when the discard pile contains 0 Petting Zoo animals, and evaluate Conservation Shield Track (2/5/8 CP) & Reputation Track reward timing.
  - **Official Reputation Track Rewards Gate (CRITICAL)**: Official rewards are strictly: `5` = 升级 (`upgrade-card`), `8` = 工人 (`add-worker`), `9` = **无奖励**（未升 `抽牌 II (Cards II)` 时的声望上限）, `10` = 拿牌 (`take-in-range-or-deck`), `11` = 1 保育 (`conservation`), `12` = 1 X 标记 (`xtoken`), `13` = 拿牌, `14` = 1 保育, `15` = 1 X 标记；**海洋扩 `16`（15 声望后首次满轨溢出 `maxing out reputation`）** 可拿 1 块剩余的 5/8 盾轨奖励板块（仅此时可能拿到未领走的 `乘数标记 (Multiplier)`），之后每次溢出 `+1 魅力`。**NEVER** claim Rep 9 (or Rep 1–15) grants a `乘数标记 (Multiplier)`; multipliers come only from 5/8-CP bonus tiles (incl. Marine Worlds Rep 16 leftover tile), animals with `MULTIPLIER_*` ability, or map placement bonuses (`×2`, e.g. `Map 4a` right side — check Section 7).
  - **Conservation Project Ownership Gate (CRITICAL)**: Always check the source label in Section 6 (`场上已有 (Board)` / `手牌新打 (From Hand)` / `展示区直买 (From Display)`). **NEVER** claim a player could have "sniped" a `手牌新打 (From Hand)` project before the opponent played it, because it was private in the opponent's hand.
  - **Association Worker Count & Map Unlock Gate (CRITICAL)**:
    - Every player starts with **1 Association worker** (spent on Association board tasks, costing **2 workers** if reusing the same zone in the same Break; returned at Break, increased by `+1 worker` / `Association 2` hire, recalled by `加班 (Extra Shift)`). **NEVER** criticize an `Association → X-Action` or claim a player missed taking a University / Partner Zoo / Project without FIRST checking Section 1's **`协会行动与工人明细 (Association & Worker Timeline)`** and Section 9's **`工人 (前→后/总)`** column (`工0/1` = no available worker; Association X-Action is legal and normal!).
    - **NEVER** assume standard 2-Partner-Zoo / 2-University upgrade paths without FIRST checking **`- 地图解锁结构 (Map Unlocks)`** in the parser header (especially horizontal-pair maps `Map 11 洞穴`, `Map 12 人工智能`, `Map T1`, and non-standard right/left tracks on `Map 3a/4a/6a/7a/9/10/13/14`).
    - When `~` prefixes running Cash/X/Rep (after a BGA icon-stripped `交易 (Trade)` effect), treat values as approximate and never claim exact cash shortfalls without inspecting raw `Trade` lines.
  - **Mandatory `-` Yield & Final-Turn Sponsor Check**: Whenever a played sponsor shows `-` in `实得收益 (Realized Yield)` OR is played on the final turn of the game, NEVER dismiss it as "low ROI / dead card" before checking: (a) whether it contributed a critical tag to a Conservation Project or Endgame Scoring card (e.g., `海龟水族箱 (Sea Turtle Tank)` giving the 2nd Reptile tag for `爬行类`, or `科研` tags for `科研动物园` — note that BGA logs do NOT print whether a silent university is `5 手牌 + 1 科研` vs `2 科研`, and `协会 1 (Association 1)` lets players take already-taken Partner Zoos / Universities in the same Break, so never make a hard exclusion guess when the log does not prove it; state the range instead); (b) whether the player missed a superior branch on a modal sponsor (e.g., choosing `蛙潜 3` instead of `考察` to discard a Person sponsor like `美洲专家` for +1 CP on the final turn).
  - **No Speculative "Near Opponent-Feed" Claims**: Before claiming a discard "almost fed the opponent", verify whether the opponent actually has a discard-retrieval mechanism (`拾荒 (Scavenging)` or `驯马师 (Horse Whisperer)`).

## 4. Card Access Quality: Snapping & Display Takes vs Blind Drawing (牌效与控牌)
- **Check `牌效与轮转指标` in parser output**:
  - Flag **chronic blind-drawing** (`盲抽牌库` high while `抢牌 (Snap)` = 0–1 and `展示区拿牌` low): drawing blind from a 200+ card deck is pure RNG and causes **`休息弃牌 (Break Discards)`** waste.
  - Coach players to use `抽牌 I (Cards I)` strength 5 for **targeted `抢牌 (Snapping)`** of synergistic cards, rush `声望 (Reputation)` to 6+, and use `抽牌 II (Cards II)` to pick known cards from the display.
  - **Display Snap Priority (Universal vs Exclusive)**: When the display holds both a **universal high-value card** (e.g., `导游学校参观 (Guided School Tours)` Str 3, no req, 7 pts) and a **self-only card** (e.g., a management plan the opponent cannot support), prioritize snapping the universal card first.
  - **Hypothetical Swap Honesty**: Never present a counterfactual earlier-Snap branch as if the player missed a legal play with their actual later hand; clearly label it as a **conditional earlier-Snap swap** and deduct the displaced card's points plus wave-discard risk.

## 5. Animal/Project Value Model, Release Timing & Endgame Crossing Math
- **Animal & Discount Efficiency**: Check `合作动物园 (Partner Zoo)` discount rate (target ≥65% on hand animals) vs expensive display surcharges, and flag "3-Appeal small-animal traps" that starve midgame Appeal income.
- **Release Timing & Capacity Check (`放生记录`)**: Evaluate **early vs late releases** AND **freed enclosure/aquarium capacity**! Check Wang Houxiong's net-gain thresholds (5-CP release ≤9 Appeal, 4-CP ≤6 Appeal, 3-CP ≤3 Appeal) AND whether freeing an aquarium/size-4 enclosure directly enabled a follow-up bomb (e.g., freeing 2 aquarium spaces for 4-space `锥齿鲨`, or freeing a size-4 enclosure for `白头海雕`), while watching for early-break income loss and 1st-slot spillover.
- **Exact Endgame Crossing Math & Buzzer-Beater Chains (CRITICAL)**:
  - Crossing occurs when `Appeal + score_from_CP >= 100` (where `score_from_CP(10) = 6`, each CP below 10 is `-2`, and each CP above 10 is `+3`).
  - **Before claiming "you should have crossed 1 turn earlier to block opponent's combo"**, verify the exact crossing math AND account for the opponent's final turn, any visible `果断 (Determination)` (`白头海雕`/`金雕`), `Map 3a 银湖` Conservation-track extra action, `乘数标记 (Multiplier)` chains, and endgame sponsor/scoring-card bursts (which can swing 40–60 pts in a single final turn).

## 6. Actionable Takeaways
Always end with **3 concrete, specific improvements** tied to actual Move numbers / Breaks from the log (not generic Ark Nova platitudes), keeping all game terms in bilingual `中文 (English)` format.

## 7. Multiplayer Loss Gap Diagnosis (`you vs winner`)
When reviewing a lost multiplayer game using `### 输局差距诊断`:
- **Appeal deficit vs Conservation deficit**: Remember 1 CP ≈ 3 Appeal above 10 CP.
- **Tempo & Engine deficit**: Compare `首次升级 Break`, `赞助转化率`, `休息累计现金`, `抢牌次数`, `终局计分卡得分`, and `X 标记利用率`.
- **Impact Magnitude Gate & Opponent-Feed Attribution**: Inspect `实得收益 (Realized Yield)` in the Sponsors table and `资敌追踪 (Opponent-Feed Events)` (discard-to-opponent and display-reveal-to-opponent) to separate **high-impact early feeds / engine misses** from low-swing endgame micro-plays. Always compare a move's realistic swing `|Δ|` against `loss_gap.score_diff` before calling it a primary cause of loss.
- **Batch loss patterns**: Across 5+ losses, prioritize fixing the single largest recurring negative delta shown in `## 输局共性诊断` before optimizing rare edge cases, always enriching cited cards from `data/cards_db.json`.
