# Ark Nova BGA Strategic Review Framework

Use this checklist when turning the parsed metrics from `parse_bga_log.py` into high-signal strategic coaching.

## 1. Mode & Benchmark Calibration
- **Solo Mode (27 actions: 7-6-5-4-3-2 across 6 rounds / 5 breaks)**:
  - Victory threshold is 100 points (0 in BGA's legacy display).
  - Strong benchmark: 110–125+ pts; elite runs often reach 130+ pts.
  - Because breaks are fixed by turn count (not opponent-driven), **Break 1–2 income engines** (Sponsors, Kiosks, Side Entrance, Science/X-token generators, per-break CP like Medical Breakthrough) compound across all 5 breaks and have massive ROI.
  - Action economy is strictly capped at 27 actions: every low-strength action (strength 1–2 without X-tokens or big payoff) is expensive. Target average action strength >= 4.0 and score/action >= 4.0.
- **Multiplayer (2P–4P)**:
  - Break timing is interactive; monitor whether the player was forced into unfavorable break discards or missed key conservation project top slots (5 CP vs 4 CP / 2 CP) to opponents.
  - Typical 2P game lasts 4–6 breaks (~25–35 actions). Race tempo matters more than pure long-term engine greed.

## 2. Opening Hand (8 Keep 4) & Map Synergy
- Evaluate the 4 kept vs 4 discarded cards against:
  - **Playability in Break 1–2**: Did the player keep too many high-requirement cards (Animals II, multiple icons, size 4–5 enclosures) without a path to play them early?
  - **Map & Unique Action Card Synergy**: Check whether kept cards leverage the map's placement bonuses (e.g. Map 2a Outdoor Areas, rock/water access) and unique action cards (e.g. Build 4, Sponsors 2).
  - **Tag Cohesion**: Do kept cards align with available base conservation projects or a clear University/Partner Zoo line?
- **Card Detail & Requirement-Ignoring Check**: For every card referenced in the review, explicitly state its cost/strength, enclosure size (+ rock/water/special enclosure), prerequisites, and final effect. Highlight whether the player's map (`Map 6 / 6a 研究院 (Research Institute)`) or sponsors (`综合研究员 (Diversity Researcher)`, `世界动物园协会大型动物计划 (WAZA Large Animal Program)`) waive prerequisites, and check whether the player actually connected/leveraged them cleanly or got stuck on un-ignorable rock/water requirements.
- **Bilingual Terminology**: Keep all game terms (card names, action cards, tags, requirements, abilities, enclosures, maps, and core resources) in bilingual `中文 (English)` format so reviews stay unambiguous for both Chinese and English BGA clients.

## 3. Action Card Upgrade Order & Action Efficiency
- **Upgrade timing**: Upgrading 2–3 key cards by Break 3 is ideal. Delaying the first upgrade past Break 2 usually slows tempo.
- **Upgrade choice**:
  - `Association II` early unlocks donations (key in high-income games) + 2 actions per Association turn.
  - `Build II` unlocks Kiosks/Pavilions + special enclosures (Aquariums/Aviaries) + multi-building turns.
  - `Animals II` unlocks buying from display + playing 2 animals in one action (huge action-economy multiplier).
  - `Cards II` / `Sponsors II`: evaluate whether upgrading them actually paid off in remaining actions.
- **Action distribution & average strength**:
  - Flag overuse of low-value `Cards` actions (drawing blind instead of Snapping high-impact cards or cycling via Universities/Reputation).
  - Flag `Sponsors` used purely for money when strength was low (unless boosted by Sponsors 2 / strong synergy).

## 4. Economy, Sponsors & X-Token ROI
- **Break income curve**: Track `appeal income + kiosk income + sponsor income` from Break 1 to final Break.
- **Sponsor ROI**: Count actual triggers across the game (e.g. `Technology Institute` producing X-tokens every break, `Medical Breakthrough` producing CP every break, `Side Entrance` money scaling with kiosks).
- **Donation efficiency**: Check total money spent on donations vs CP gained (5 / 7 / 10 / 12 / 12 ...). Donating at 12 money/CP is strong only when cash is abundant and doesn't starve a higher-value animal play.
- **X-Token balance**: Ideal is near 100% utilization (`spent ≈ gained`). Leftover X-tokens at game end represent wasted strength/tempo.

## 5. Animals, Conservation Projects & Endgame Push
- **Animal plays**: Check cost paid vs base price (Partner Zoo discounts vs display surcharge) and appeal/CP per money spent.
- **Conservation projects**: Did the player only take 3rd-slot (2 CP) projects, or could earlier tag alignment have secured 4 CP / 5 CP slots?
- **Scoring cards**: Evaluate the 10-CP discard choice and Adapt swaps—did the final kept scoring card yield the full 4 CP?

## 6. Actionable Takeaways
Always end with **3 concrete, specific improvements** tied to actual Move numbers / Breaks from the log (not generic Ark Nova platitudes), keeping all game terms in bilingual `中文 (English)` format.

## 7. Multiplayer Loss Gap Diagnosis (`you vs winner`)
When reviewing a lost multiplayer game using the parser's **`### 输局差距诊断`** table (or `loss_gap` JSON object):
- **Appeal deficit vs Conservation deficit**: Determine whether the loss came primarily from lagging appeal engine (fewer/smaller animals, weaker income curve) or conservation gap (missing high project slots, fewer donations, weak scoring card). Remember: 1 CP ≈ 2–3 appeal in the mid/endgame crossing zone!
- **Tempo deficit (`actions_diff` & `first_upgrade_break_diff`)**: If `first_upgrade_break_diff > 0`, you upgraded later than the winner. Check what slowed your first 2 CP / University / Reputation bonus.
- **Engine deficit (`sponsors_count_diff` & `total_break_money_diff`)**: If you fell behind in break income by Break 2–3, trace whether you skipped an early economic sponsor or delayed kiosks/Side Entrance.
- **Action quality vs count**: If `actions_diff ≈ 0` but `score_diff < -15`, focus on action strength, Partner Zoo discounts, X-token spending, and Animals II double-plays.
- **Batch loss patterns**: Across 5+ losses, prioritize fixing the single largest recurring negative delta shown in `## 输局共性诊断` before optimizing rare edge cases. Every specific card cited in a batch/habit/card-performance summary MUST still include its cost/strength, enclosure size (+ rock/water/special enclosure), prerequisites, final effect, and bilingual `中文 (English)` terminology (enrich from `data/cards_db.json` if aggregating JSON output).
