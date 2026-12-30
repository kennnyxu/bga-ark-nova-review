#!/usr/bin/env python3
"""Unit tests for parse_bga_log.py, Loss Gap Analysis, and privacy hygiene."""

from __future__ import annotations

import pathlib
import re
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import parse_bga_log as parser  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures"
DB_PATH = REPO_ROOT / "data" / "cards_db.json"


class TestArkNovaParser(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.db = parser.CardDB(DB_PATH)

    def test_card_db_lookups(self) -> None:
        rhino = self.db.lookup("White Rhinoceros")
        self.assertIsNotNone(rhino)
        assert rhino is not None
        self.assertEqual(rhino["category"], "animal")
        self.assertEqual(rhino["price"], 24)

        lab = self.db.lookup("Science Institute")
        self.assertIsNotNone(lab)
        assert lab is not None
        self.assertEqual(lab["category"], "sponsor")

        proj = self.db.lookup("Americas")
        self.assertIsNotNone(proj)
        assert proj is not None
        self.assertEqual(proj["category"], "project")

        map2a = self.db.lookup_map("Map 2a")
        self.assertIsNotNone(map2a)

    def test_solo_win_fixture(self) -> None:
        txt = (FIXTURES / "solo_win_sample.txt").read_text(encoding="utf-8")
        res = parser.parse_single_log(txt, self.db, "solo_win_sample.txt")
        self.assertEqual(res["table_id"], "900000001")
        self.assertEqual(res["mode"], "solo")
        self.assertEqual(res["total_breaks"], 1)
        self.assertNotIn("loss_gap", res)

        p = res["players"]["DemoPlayer"]
        self.assertEqual(p["final_score"], 117)
        self.assertEqual(p["appeal_final"], 66)
        self.assertEqual(p["conservation_final"], 25)
        self.assertEqual(len(p["initial_hand_kept"]), 4)
        self.assertEqual(len(p["initial_hand_discarded"]), 4)
        self.assertEqual(p["xtokens_gained"], 2)
        self.assertEqual(p["xtokens_spent"], 1)
        self.assertEqual(len(p["animals_played"]), 2)
        self.assertEqual(len(p["sponsors_played"]), 3)
        self.assertEqual(len(p["donations"]), 1)

    def test_mp_2p_loss_gap_and_pov_isolation(self) -> None:
        txt = (FIXTURES / "mp_2p_loss_sample.txt").read_text(encoding="utf-8")
        res = parser.parse_single_log(txt, self.db, "mp_2p_loss_sample.txt")
        self.assertEqual(res["mode"], "2P")
        self.assertEqual(res["pov_player"], "DemoPlayer")
        self.assertEqual(res["winner"], "ChampPlayer")
        self.assertEqual(res["players"]["ChampPlayer"]["rank"], 1)
        self.assertEqual(res["players"]["DemoPlayer"]["rank"], 2)
        self.assertEqual(len(res["final_score_lines"]), 2)

        # POV isolation: ChampPlayer must NOT receive DemoPlayer's private hand
        self.assertEqual(len(res["players"]["DemoPlayer"]["initial_hand_kept"]), 4)
        self.assertEqual(len(res["players"]["ChampPlayer"]["initial_hand_kept"]), 0)

        # Extra BGA patterns: release animal + coffee token
        self.assertEqual(len(res["players"]["ChampPlayer"]["animals_released"]), 1)
        self.assertGreaterEqual(res["players"]["ChampPlayer"]["break_triggers"], 1)

        # Loss Gap exact calculations (DemoPlayer - ChampPlayer)
        gap = res.get("loss_gap")
        self.assertIsNotNone(gap)
        assert gap is not None
        self.assertEqual(gap["player"], "DemoPlayer")
        self.assertEqual(gap["winner"], "ChampPlayer")
        self.assertEqual(gap["score_diff"], 70 - 108)
        self.assertEqual(gap["appeal_diff"], 48 - 72)
        self.assertEqual(gap["conservation_diff"], 14 - 20)
        self.assertEqual(gap["first_upgrade_break_player"], 2)
        self.assertEqual(gap["first_upgrade_break_winner"], 1)
        self.assertEqual(gap["first_upgrade_break_diff"], 1)
        self.assertEqual(gap["total_upgrades_diff"], 1 - 2)
        self.assertEqual(gap["projects_count_diff"], 1 - 2)
        self.assertEqual(gap["donations_cp_diff"], 0 - 1)
        self.assertEqual(gap["total_break_money_diff"], (12 + 16 + 20) - (18 + 24 + 30))

        md = parser.render_markdown(res, target_player="DemoPlayer")
        self.assertIn("输局差距诊断", md)
        self.assertIn("-38", md)
        self.assertIn("ChampPlayer", md)

    def test_batch_summary_and_corrupted_log(self) -> None:
        solo = parser.parse_single_log((FIXTURES / "solo_win_sample.txt").read_text(encoding="utf-8"), self.db)
        mp = parser.parse_single_log((FIXTURES / "mp_2p_loss_sample.txt").read_text(encoding="utf-8"), self.db)
        bad = parser.parse_single_log("Unrelated text without any game log", self.db, "bad.txt")
        summary = parser.render_batch_summary([solo, mp, bad], target_player="DemoPlayer")
        self.assertIn("#900000001", summary)
        self.assertIn("#900000002", summary)
        self.assertIn("输局共性诊断", summary)
        self.assertIn("1 胜 / 1 负", summary)
        self.assertIn("Map 1", summary)

    def test_sync_from_downloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dl = pathlib.Path(tmp) / "dl"
            dest = pathlib.Path(tmp) / "dest"
            dl.mkdir()
            dest.mkdir()
            (dl / "arknova_123456.txt").write_text("sample", encoding="utf-8")
            (dl / "unrelated.txt").write_text("keep", encoding="utf-8")
            moved = parser.sync_from_downloads(dest, dl)
            self.assertEqual(len(moved), 1)
            self.assertTrue((dest / "arknova_123456.txt").exists())
            self.assertTrue((dl / "unrelated.txt").exists())

    def test_flocking_animal_not_classified_as_sponsor(self) -> None:
        log = """
Replay Ark Nova #900000010
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 6a
Move 2 :10:00:10 AM
DemoPlayer advances break token of 5 space(s), now at 5/9
DemoPlayer chooses action card AnimalsI with strength 5
DemoPlayer plays Moose for 16 and places it using Flocking ability
DemoPlayer gains 7 appeal (Moose)
Move 3 :10:01:00 AM
DemoPlayer has 50 and scores 20 for having 12. DemoPlayer scores 70.
End of game
"""
        res = parser.parse_single_log(log, self.db, "flocking.txt")
        p = res["players"]["DemoPlayer"]
        self.assertEqual(len(p["animals_played"]), 1)
        self.assertEqual(p["animals_played"][0]["card"], "Moose")
        self.assertEqual(len(p["sponsors_played"]), 0)
        self.assertEqual(p["break_triggers"], 1)

    def test_mp_reversed_initial_discard_subset_matching(self) -> None:
        log = """
Replay Ark Nova #900000011
Game log
Move 1 :10:00:00 AM
Alice will play Map 1
Bob will play Map 5
Move 2 :10:00:10 AM
You draw White Rhinoceros, Scarlet Macaw, Science Institute, Medical Breakthrough, Donkey, Guinea Pig, Slow Worm, Barn Owl from the deck
You draw Moose, Cheetah, Emu, Kangaroo, African Penguin, Jaguar, Sumatran Tiger, Polar Bear from the deck
Alice draws 8 card(s) from the deck
Bob draws 8 card(s) from the deck
Move 3 :10:00:20 AM
You discard Emu, Kangaroo, Jaguar, Polar Bear
You discard Donkey, Guinea Pig, Slow Worm, Barn Owl
Alice discards 4 cards (initial selection)
Bob discards 4 cards (initial selection)
End of game
"""
        res = parser.parse_single_log(log, self.db, "mp_rev.txt")
        alice_kept = " ".join(res["players"]["Alice"]["initial_hand_kept"])
        bob_kept = " ".join(res["players"]["Bob"]["initial_hand_kept"])
        self.assertIn("White Rhinoceros", alice_kept)
        self.assertNotIn("Donkey", alice_kept)
        self.assertIn("Moose", bob_kept)
        self.assertNotIn("Emu", bob_kept)

    def test_batch_summary_reports_empty_shells_cleanly(self) -> None:
        solo = parser.parse_single_log((FIXTURES / "solo_win_sample.txt").read_text(encoding="utf-8"), self.db)
        shell = parser.parse_single_log("Replay Ark Nova #900000099\nGame log\nThinking time evolution", self.db, "shell.txt")
        summary = parser.render_batch_summary([solo, shell], target_player="DemoPlayer")
        self.assertIn("有效解析 1 局 / 共 2 文件", summary)
        self.assertIn("#900000099", summary)
        self.assertIn("空壳/残缺日志", summary)

    def test_x_actions_and_multiplier_exact_turn_count(self) -> None:
        log = """
Replay Ark Nova #900000020
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 2a
Move 2 :10:00:10 AM
DemoPlayer chooses action card SponsorsI with strength 4
DemoPlayer plays Science Institute
DemoPlayer places action card Sponsors at position 1 (finishing action)
Move 3 :10:00:20 AM
DemoPlayer gains 1 xtoken
DemoPlayer places action card Cards at position 1 (finishing action)
Move 4 :10:00:30 AM
DemoPlayer chooses action card SponsorsII with strength 4
DemoPlayer gains 8 money
DemoPlayer chooses action card SponsorsII with strength 4
DemoPlayer uses a multiplier token
DemoPlayer gains 8 money
DemoPlayer places action card Sponsors at position 1 (finishing action)
End of game
"""
        res = parser.parse_single_log(log, self.db, "x_mult.txt")
        p = res["players"]["DemoPlayer"]
        # 3 distinct turns: normal Sponsors, X-Action (Cards), Multiplier-doubled Sponsors
        self.assertEqual(p["total_actions"], 3)
        self.assertEqual(p["x_actions"], 1)
        self.assertEqual(p["multiplier_uses"], 1)
        self.assertEqual(p["action_counts"]["Sponsors"], 3)

    def test_free_donation_and_card_aliases_and_misc_events(self) -> None:
        log = """
Replay Ark Nova #900000021
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 1
DemoPlayer plays Archaeologist
DemoPlayer plays Indian Cobra for 12 and places it in a size-2 enclosure
DemoPlayer plays a new conservation project
DemoPlayer donates for free to get 1 conservation
DemoPlayer sells 2 card(s) for 8 money
DemoPlayer pouches 1 card(s) for 2 appeal
DemoPlayer pays 2 money for Venom
DemoPlayer gets an extra action (Bald Eagle)
DemoPlayer takes White Rhinoceros in reputation range from the display
End of game
"""
        res = parser.parse_single_log(log, self.db, "misc.txt")
        p = res["players"]["DemoPlayer"]
        self.assertEqual(len(p["sponsors_played"]), 1)
        self.assertEqual(p["sponsors_played"][0]["name_zh"], "考古学家")
        self.assertEqual(p["animals_played"][0]["name_zh"], "印度眼镜蛇")
        self.assertEqual(len(p["donations"]), 1)
        self.assertEqual(p["donations_total_cost"], 0)
        self.assertEqual(p["donations_total_cp"], 1)
        self.assertEqual(p["money_gained_by_source"]["sell_cards"], 8)
        self.assertEqual(p["appeal_sources"]["pouch"], 2)
        self.assertEqual(p["money_spent_by_category"]["venom"], 2)
        self.assertEqual(p["extra_actions"], 1)
        self.assertEqual(len(p["display_takes"]), 1)

    def test_mp_swapped_pov_initial_hand_attribution(self) -> None:
        # Exact BGA gamereview pattern when POV (PlayerB) is 2nd in turn order:
        # You draw prints PlayerB first, PlayerA second; public draws print PlayerA first, PlayerB second!
        log = """
Replay Ark Nova #900000022
Game log
Move 3 :10:00:00 AM
PlayerA will play Map 12
PlayerB will play Map 14
Move 9 :10:00:10 AM
You draw Cheetah, Andean Condor, Rhesus Monkey Park, Sea Turtle Tank, Sheep, Llama, American Alligator, Ring-tailed Lemur from the deck
You draw Expert On Australia, Proboscis Monkey, New Zealand Fur Seal, Muskox, Asian Elephant, Barn Owl, Reindeer, Platypus from the deck
PlayerA draws 8 card(s) from the deck
PlayerB draws 8 card(s) from the deck
Move 11 :10:00:20 AM
You discard Proboscis Monkey, New Zealand Fur Seal, Muskox, Asian Elephant
You discard Rhesus Monkey Park, Llama, Ring-tailed Lemur, Expert On Europe
PlayerA discards 4 cards (initial selection)
PlayerB discards 4 cards (initial selection)
Move 15 :10:01:00 AM
PlayerA plays Expert On Australia
PlayerA plays Barn Owl for 12 and places it in a size-1 enclosure
PlayerB plays Sea Turtle Tank
PlayerB plays Andean Condor for 14 and places it in the Large Bird Aviary
End of game
"""
        res = parser.parse_single_log(log, self.db, "mp_swap.txt")
        a_kept = " ".join(res["players"]["PlayerA"]["initial_hand_kept"])
        b_kept = " ".join(res["players"]["PlayerB"]["initial_hand_kept"])
        self.assertIn("Expert On Australia", a_kept)
        self.assertIn("Barn Owl", a_kept)
        self.assertNotIn("Sea Turtle Tank", a_kept)
        self.assertIn("Sea Turtle Tank", b_kept)
        self.assertIn("Andean Condor", b_kept)
        self.assertNotIn("Expert On Australia", b_kept)

    def test_ignore_condition_map_and_sponsor_and_full_card_metadata(self) -> None:
        log = """
Replay Ark Nova #900000030
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 6a
Move 2 :10:00:10 AM
DemoPlayer plays Diversity Researcher
DemoPlayer plays Andean Condor for 17 and places it in the Large Bird Aviary
End of game
"""
        res = parser.parse_single_log(log, self.db, "ign.txt")
        p = res["players"]["DemoPlayer"]
        scopes = {s["scope"] for s in p["ignore_condition_sources"]}
        self.assertIn("animal_non_terrain", scopes)
        self.assertIn("terrain", scopes)

        condor = p["animals_played"][0]
        self.assertEqual(condor["size"], 5)
        self.assertEqual(condor["rock"], 1)
        self.assertEqual(condor["requirements"], ["Bird"])
        self.assertIn("拾荒 (Scavenging 4)", condor["effect"])

        md = parser.render_markdown(res)
        self.assertIn("忽略前置条件能力", md)
        self.assertIn("⚡免岩水", md)
        self.assertIn("⚡可忽略1前置", md)
        self.assertIn("前置条件", md)
        self.assertIn("最终效果", md)

    def test_bilingual_terminology_utf8_bom_and_none_safety(self) -> None:
        log = """Replay Ark Nova #900000031
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 6a
Move 2 :10:00:10 AM
DemoPlayer chooses action card AnimalsI with strength 5
DemoPlayer plays Andean Condor for 17 and places it in the Large Bird Aviary
DemoPlayer plays Mystery Beast for 9 and places it in a size-2 enclosure
DemoPlayer plays Mystery Sponsor
DemoPlayer places action card Animals at position 1 (finishing action)
End of game
"""
        with tempfile.TemporaryDirectory() as tmp:
            bom_file = pathlib.Path(tmp) / "arknova_900000031.txt"
            bom_file.write_text(log, encoding="utf-8-sig")
            text = bom_file.read_text(encoding="utf-8-sig")
            res = parser.parse_single_log(text, self.db, str(bom_file))
            self.assertEqual(res["table_id"], "900000031")
            md = parser.render_markdown(res)

            # Bilingual terminology checks
            self.assertIn("动物 (Animals)", md)
            self.assertIn("鸟类 (Bird)", md)
            self.assertIn("岩石 (Rock)", md)
            self.assertIn("拾荒 (Scavenging 4)", md)
            self.assertIn("大鸟舍 (Large Bird Aviary)", md)
            self.assertIn("2 格围栏 (Size-2 Enclosure)", md)

            # None-safety checks (never emit raw "None" for unknown card attributes)
            self.assertNotIn("/ None", md)
            self.assertNotIn("| None |", md)
            self.assertIn("9 / ?", md)

    def test_project_tags_and_html_placeholder_cleanup(self) -> None:
        small_proj = self.db.format_card("Small Animals", with_meta=True)
        large_proj = self.db.format_card("Large Animals", with_meta=True)
        hab_proj = self.db.format_card("Habitat Diversity", with_meta=True)
        self.assertIn("小型动物 ≤2 格 (Small Animals Size ≤2)", small_proj)
        self.assertIn("大型动物 ≥4 格 (Large Animals Size ≥4)", large_proj)
        self.assertIn("全大洲 (All Continents)", hab_proj)

        raw_token_re = re.compile(r"<br\s*/?>|\{[^}]+\}|\b(?:ConservationPoint|XToken)\b", re.I)
        for card in self.db.cards:
            eff = parser.format_card_effect(card)
            self.assertIsNone(
                raw_token_re.search(eff),
                f"Unresolved HTML/token in card {card.get('id')} ({card.get('name_en')}): {eff}",
            )

    def test_building_bonuses_map_effects_and_bilingual_buildings(self) -> None:
        log = """Replay Ark Nova #900000040
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 11
Move 2 :10:00:10 AM
DemoPlayer chooses action card BuildI with strength 5
DemoPlayer pays 10 for building a size-5 enclosure
DemoPlayer gains 5 money (placement bonus)
You store Secretary Bird from your hand (Map 11 Effect)
DemoPlayer stores 1 card from their hand (Map 11 Effect)
DemoPlayer places action card Build at position 1 (finishing action)
Move 3 :10:00:30 AM
DemoPlayer chooses action card BuildII with strength 4
DemoPlayer pays 2 for building a Kiosk
DemoPlayer gains 1 xtoken (placement bonus)
DemoPlayer draws 1 card(s) from the deck
DemoPlayer takes White Rhinoceros in reputation range from the display
DemoPlayer pays 2 for building a pavilion
DemoPlayer draws Aquarium sponsor card(s) from the deck (Map 8 effect)
DemoPlayer draws 1 card: Explorer (Map 14 effect)
DemoPlayer gains 2 appeal (Map 13 quarter bonus)
DemoPlayer adds a unique building (Adventure Playground)
DemoPlayer gains 7 appeal (filling the map)
DemoPlayer places action card Build at position 1 (finishing action)
Move 4 :10:01:00 AM
You takes Secretary Bird back into your hand (Map 11 Effect)
DemoPlayer takes 1 stored card back into their hand (Map 11 Effect)
End of game
"""
        res = parser.parse_single_log(log, self.db, "build_bonuses.txt")
        p = res["players"]["DemoPlayer"]
        self.assertEqual(len(p["buildings"]), 4)
        self.assertIn("+5 钱 (placement bonus)", p["buildings"][0]["bonuses"])
        self.assertIn("Map 11 存牌: 蛇鹫 (Secretary Bird) (+2 钱/休息)", p["buildings"][0]["bonuses"])
        self.assertIn("+1 X 标记 (placement bonus)", p["buildings"][1]["bonuses"])
        self.assertIn("抽牌 ×1 (Draw)", p["buildings"][1]["bonuses"])
        self.assertIn("拿展示区牌: 白犀牛 (White Rhinoceros)", p["buildings"][1]["bonuses"])
        self.assertIn("Map 8 免费抽赞助: 水族馆 (Aquarium)", p["buildings"][2]["bonuses"])
        self.assertIn("Map 14 免费抽牌: 探险家 (Explorer)", p["buildings"][2]["bonuses"])
        self.assertIn("+2 魅力 (Map 13 quarter bonus)", p["buildings"][2]["bonuses"])
        self.assertIn("+7 魅力 (filling the map)", p["buildings"][3]["bonuses"])
        self.assertTrue(any("Map 11 取回存牌: 蛇鹫 (Secretary Bird)" in e["effect"] for e in p["map_effects"]))

        md = parser.render_markdown(res)
        self.assertIn("### 7. 建造与地图/放置奖励明细 (Buildings & Placement/Map Bonuses)", md)
        self.assertIn("5 格围栏 (Size-5 Enclosure)", md)
        self.assertIn("售货亭 (Kiosk)", md)
        self.assertIn("休憩亭 (Pavilion)", md)
        self.assertIn("特殊建筑 (Unique Building)", md)

    def test_releases_appeal_lost_and_card_access_rotation_metrics(self) -> None:
        log = """Replay Ark Nova #900000041
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 1
Move 2 :10:00:10 AM
DemoPlayer chooses action card CardsI with strength 5
DemoPlayer draws 3 card(s) from the deck
DemoPlayer places Cards at position 1 (Clever effect)
DemoPlayer places action card Cards at position 1 (finishing action)
Move 3 :10:00:20 AM
DemoPlayer chooses action card CardsII with strength 2
DemoPlayer draws 1 card(s) from the deck
DemoPlayer places Sponsors at position 5 (Boost effect)
DemoPlayer places action card Cards at position 1 (finishing action)
Move 4 :10:00:30 AM
DemoPlayer chooses action card AssociationI with strength 5
DemoPlayer supports a conservation project on the 5 conservation, -1 slot : Africa
DemoPlayer releases African Ostrich into the wild and loses 8 appeal and frees a size-5 enclosure
DemoPlayer places action card Association at position 1 (finishing action)
Move 5 :10:00:40 AM
Starting a new break
You discard Barn Owl, Slow Worm
DemoPlayer discards 2 cards during break
End of the break
End of game
"""
        res = parser.parse_single_log(log, self.db, "rotation_release.txt")
        p = res["players"]["DemoPlayer"]
        self.assertEqual(p["cards_blind_draws"], 4)
        self.assertEqual(p["clever_uses"], 1)
        self.assertEqual(p["boost_uses"], 1)
        self.assertEqual(p["low_strength_actions"], 1)
        self.assertEqual(len(p["animals_released"]), 1)
        self.assertEqual(p["animals_released"][0]["appeal_lost"], 8)
        self.assertEqual(p["animals_released"][0]["freed_enclosure"], "a size-5 enclosure")

        md = parser.render_markdown(res)
        self.assertIn("非洲鸵鸟 (African Ostrich, B1 M4, -8 魅力, 腾出 5 格围栏 (Size-5 Enclosure))", md)
        self.assertIn("盲抽牌库 4 张", md)
        self.assertIn("机智 (Clever) 1 / 强化 (Boost) 1 / 低强行动 (Str≤2) 1 次", md)
        self.assertIn("休息弃牌明细 (Break Discards)", md)

    def test_extra_card_aliases_symmetric_map4a_and_10cp_scoring_discard(self) -> None:
        log = """Replay Ark Nova #900000042
Game log
Move 1 :10:00:00 AM
You draw Architectural Zoo, Designer Zoo from the deck (scoring cards)
You draw Research Zoo, International Zoo from the deck (scoring cards)
PlayerA draws 2 scoring cards from the deck
PlayerB draws 2 scoring cards from the deck
Move 2 :10:00:10 AM
PlayerA plays Llama for 10 and places it using Flocking ability
PlayerA plays Coquerel's Sifaka for 14 and places it in a size-3 enclosure
PlayerB plays Mediterranean Rainbow Wrasse for 5 and places it in the small aquarium
PlayerB sells 1 card(s) for 3 money
Move 3 :10:00:20 AM
You discard International Zoo (scoring card)
PlayerB discards 1 scoring card
You discard Designer Zoo (scoring card)
PlayerA discards 1 scoring card
End of game
"""
        res = parser.parse_single_log(log, self.db, "aliases_map4a.txt")
        pa = res["players"]["PlayerA"]
        pb = res["players"]["PlayerB"]
        self.assertEqual(pa["animals_played"][0]["name_zh"], "大羊驼")
        self.assertEqual(pa["animals_played"][1]["name_zh"], "克氏冕狐猴")
        self.assertEqual(pb["animals_played"][0]["name_zh"], "杂斑盔鱼")
        self.assertEqual(pb["map"], "Map 4a")
        self.assertEqual(pb["map_zh"], "商业港口")
        self.assertIn("International Zoo", " ".join(pb["scoring_cards_discarded"]))
        self.assertIn("Research Zoo", " ".join(pb["scoring_cards_kept"]))
        self.assertNotIn("International Zoo", " ".join(pb["scoring_cards_kept"]))
        self.assertIn("Designer Zoo", " ".join(pa["scoring_cards_discarded"]))
        self.assertIn("Architectural Zoo", " ".join(pa["scoring_cards_kept"]))

    def test_tournament_map_t1_and_other_mentioned_cards(self) -> None:
        log = """Replay Ark Nova #900000050
Game log
Move 1 :10:00:00 AM
PlayerA snaps Aquarium from the display
PlayerA takes Guineafowl Puffer in reputation range from the display
Move 2 :10:00:10 AM
You discard Cougar
PlayerA discards 1 card during break
Move 3 :10:00:20 AM
You discard Medical Breakthrough for Map T1 effect
PlayerA discards 1 card for Map T1 effect
PlayerB discards 1 card for Map T1 effect
End of game
"""
        res = parser.parse_single_log(log, self.db, "map_t1.txt")
        pa = res["players"]["PlayerA"]
        pb = res["players"]["PlayerB"]
        self.assertEqual(pa["map"], "Map T1")
        self.assertEqual(pa["map_zh"], "锦标赛地图1")
        self.assertEqual(pb["map"], "Map T1")
        other_joined = "\n".join(pa["other_mentioned_cards"])
        self.assertIn("美洲狮 (Cougar)", other_joined)
        self.assertIn("水族馆 (Aquarium)", other_joined)
        self.assertIn("白点叉鼻鲀 (Guineafowl Puffer)", other_joined)
        self.assertIn("医学突破 (Medical Breakthrough)", other_joined)
        md = parser.render_markdown(res, target_player="PlayerA")
        self.assertIn("### 8. 本局其他提及卡牌元数据速查 (Other Mentioned Cards)", md)

    def test_crossing_math_and_break_snapshots(self) -> None:
        self.assertEqual(parser.score_from_cp(0), -14)
        self.assertEqual(parser.score_from_cp(10), 6)
        self.assertEqual(parser.score_from_cp(24), 48)
        self.assertEqual(parser.score_from_cp(25), 51)
        log = """Replay Ark Nova #900000051
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 1
DemoPlayer gains 70 appeal (Demo)
DemoPlayer gains 12 conservation (Demo)
Starting a new break
DemoPlayer gains 10 money (appeal income)
End of the break
Move 2 :10:01:00 AM
DemoPlayer gains 6 appeal (Demo)
DemoPlayer gains 5 conservation (Demo)
DemoPlayer has 76 and scores 27 for having 17. DemoPlayer scores 103.
End of game
"""
        res = parser.parse_single_log(log, self.db, "crossing.txt")
        p = res["players"]["DemoPlayer"]
        self.assertEqual(len(p["break_snapshots"]), 1)
        snap = p["break_snapshots"][0]
        self.assertEqual(snap["pre_break_money"], 25)
        self.assertEqual(snap["money"], 35)
        self.assertEqual(snap["appeal"], 70)
        self.assertEqual(snap["cp"], 12)
        self.assertEqual(snap["score"], 82)
        self.assertTrue(any(ev["crossed"] and ev["score"] == 103 for ev in p["crossing_events"]))
        md = parser.render_markdown(res)
        self.assertIn("阶段资源与撞线轨迹表", md)
        self.assertIn("25 → 35", md)
        self.assertIn("终局撞线验算轨迹", md)
        self.assertIn("🏁撞线", md)
        # Verify Breeding Program exact CP rule + Squirrel Monkey / Victory Column aliases
        primate_fmt = self.db.format_card("Primate breeding program", with_meta=True)
        self.assertIn("每槽固定 2 保育 (CP)", primate_fmt)
        self.assertIsNotNone(self.db.lookup("Ecuadorian Squirrel Monkey"))
        self.assertEqual(self.db.lookup("Ecuadorian Squirrel Monkey")["name_zh"], "厄瓜多尔松鼠猴")
        self.assertIsNotNone(self.db.lookup("Victory Column"))
        self.assertEqual(self.db.lookup("Victory Column")["name_zh"], "吉祥物雕塑")

    def test_opponent_feed_tracker_and_sponsor_realized_yield(self) -> None:
        log = """Replay Ark Nova #900000052
Game log
Move 1 :10:00:00 AM
You draw Horse Whisperer, Cougar, Donkey, Guinea Pig, Slow Worm, Barn Owl, Emu, Kangaroo from the deck
You draw Moose, Cheetah, Jaguar, Polar Bear, Reindeer, Platypus, Llama, Sheep from the deck
PlayerA draws 8 card(s) from the deck
PlayerB draws 8 card(s) from the deck
Move 3 :10:00:10 AM
You discard Horse Whisperer, Donkey, Guinea Pig, Slow Worm
You discard Reindeer, Platypus, Llama, Sheep
PlayerA discards 4 cards (initial selection)
PlayerB discards 4 cards (initial selection)
Move 20 :10:01:00 AM
PlayerA plays Cougar for 10 and places it in a size-3 enclosure
PlayerA snaps Aquarium from the display
The display is replenished with Giant Panda
Move 25 :10:01:20 AM
PlayerB plays Horse Whisperer
PlayerB gains 2 money (Horse Whisperer)
PlayerB gains 2 money (Horse Whisperer)
Move 28 :10:01:40 AM
PlayerB buys Giant Panda from display for 27 and places it in a size-3 enclosure
PlayerB gains 10 appeal (Giant Panda)
PlayerB gains 2 conservation (Giant Panda)
End of game
"""
        res = parser.parse_single_log(log, self.db, "feed_tracker.txt")
        pa = res["players"]["PlayerA"]
        pb = res["players"]["PlayerB"]
        self.assertEqual(pb["sponsors_played"][0]["realized_yield"], "+4 钱 (Money)")
        feed_types = {(f["type"], f["card"]) for f in pa["opponent_feeds"]}
        self.assertIn(("discard_feed", "Horse Whisperer"), feed_types)
        self.assertIn(("display_feed", "Giant Panda"), feed_types)
        md = parser.render_markdown(res)
        self.assertIn("实得收益 (Realized Yield)", md)
        self.assertIn("资敌追踪 (Opponent-Feed Events)", md)
        self.assertIn("弃牌资敌", md)
        self.assertIn("翻牌资敌", md)

    def test_map_coverage_remaining_hexes_and_empty_enclosures(self) -> None:
        # Map A starts with 4 covered hexes (size-3 enclosure + kiosk)
        log_ma = """Replay Ark Nova #900000060
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map A
Move 2 :10:00:10 AM
DemoPlayer chooses action card BuildI with strength 5
DemoPlayer pays 4 for building a size-2 enclosure
DemoPlayer places action card Build at position 1 (finishing action)
Move 3 :10:00:20 AM
DemoPlayer chooses action card AnimalsI with strength 5
DemoPlayer plays Cougar for 10 and places it in a size-3 enclosure
DemoPlayer places action card Animals at position 1 (finishing action)
Move 4 :10:00:30 AM
DemoPlayer plays Underwater Tunnel
DemoPlayer adds the underwater tunnel for free
DemoPlayer plays Conference On Australia
DemoPlayer increase the size of a a size-2 enclosure
DemoPlayer releases Cougar into the wild and loses 5 appeal and frees a size-3 enclosure
End of game
"""
        res_ma = parser.parse_single_log(log_ma, self.db, "ma_cov.txt")
        p_ma = res_ma["players"]["DemoPlayer"]
        mc_ma = p_ma["map_coverage"]
        self.assertEqual(mc_ma["total_buildable_hexes"], 42)
        self.assertEqual(mc_ma["starting_covered_hexes"], 4)
        # size-2 (2) + underwater tunnel (0) + Conference On Australia enlargement (1) = 3 built
        self.assertEqual(mc_ma["built_hexes"], 3)
        self.assertEqual(mc_ma["total_covered_hexes"], 7)
        self.assertEqual(mc_ma["remaining_hexes"], 35)
        self.assertFalse(mc_ma["is_lower_bound"])
        # Started with size-3 (1), built size-2 (1), enlarged size-2 -> size-3 (now size-3 x2, occupied 0 after release)
        self.assertEqual(p_ma["empty_standard_enclosures"], {"3": 2})

        # Build 4 / Diversity Researcher lower-bound handling & filling the map -> 0
        log_b4 = """Replay Ark Nova #900000061
Game log
Move 1 :10:00:00 AM
PlayerA will play Map 5a
PlayerB will play Map 5a
PlayerA will play with action cards: Build 4, Cards, Animals, Association and Sponsors
Move 2 :10:00:10 AM
PlayerA pays 10 for building the Large Bird Aviary
PlayerA pays 4 for building a size-2 enclosure
PlayerA pays 6 for building a size-3 enclosure
PlayerA plays Excavation Site
PlayerA adds a unique building for free
PlayerB pays 8 for building a size-4 enclosure
PlayerB gains 7 appeal (filling the map)
End of game
"""
        res_b4 = parser.parse_single_log(log_b4, self.db, "b4_cov.txt")
        pa = res_b4["players"]["PlayerA"]
        pb = res_b4["players"]["PlayerB"]
        self.assertEqual(pa["map_coverage"]["total_buildable_hexes"], 43)
        # 5 + 2 + 3 + 5 (Excavation Site) = 15
        self.assertEqual(pa["map_coverage"]["built_hexes"], 15)
        self.assertEqual(pa["map_coverage"]["remaining_hexes"], 28)
        self.assertTrue(pa["map_coverage"]["is_lower_bound"])
        self.assertTrue(pb["map_coverage"]["map_filled"])
        self.assertEqual(pb["map_coverage"]["remaining_hexes"], 0)
        md_b4 = parser.render_markdown(res_b4)
        self.assertIn("≥ 28 格", md_b4)
        self.assertIn("✅ 已铺满地图", md_b4)
        self.assertIn("发掘现场 (Excavation Site)", md_b4)

        # Build 4 overbuilding terrain > total_buildable_hexes clamps remaining to 0 (non-negative)
        log_over = """Replay Ark Nova #900000062
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 5a
DemoPlayer will play with action cards: Build 4, Cards, Animals, Association and Sponsors
Move 2 :10:00:10 AM
""" + "\n".join("DemoPlayer pays 10 for building a size-5 enclosure" for _ in range(9)) + "\nEnd of game\n"
        res_over = parser.parse_single_log(log_over, self.db, "over.txt")
        mc_over = res_over["players"]["DemoPlayer"]["map_coverage"]
        self.assertEqual(mc_over["built_hexes"], 45)
        self.assertEqual(mc_over["remaining_hexes"], 0)
        self.assertTrue(mc_over["is_lower_bound"])

    def test_break_triggerer_and_last_2_breaks_timeline(self) -> None:
        log = """Replay Ark Nova #900000063
Game log
Move 1 :10:00:00 AM
Alice will play Map 2a
Bob will play Map 5a
Move 2 :10:00:10 AM
Alice chooses action card SponsorsI with strength 5
Alice advances break token of 9 space(s) and reaches the last space of the Break track. At the end of the turn, all players must take a break
Alice gains 1 xtoken (triggering break)
Alice gains 10 money
Alice places action card Sponsors at position 1 (finishing action)
Starting a new break
Alice gains 10 money (appeal income)
Bob gains 10 money (appeal income)
End of the break
Move 5 :10:00:20 AM
Alice upgrades AssociationII
Alice pays 1 xtoken for increasing card strength
Alice chooses action card AssociationII with strength 5
Alice takes a new university
Alice places action card Association at position 1 (finishing action)
Move 6 :10:00:30 AM
Alice gains 1 xtoken
Alice places action card Build at position 1 (finishing action)
Move 7 :10:00:40 AM
Alice chooses action card SponsorsI with strength 4
Alice gains 8 money
Alice chooses action card SponsorsI with strength 4
Alice uses a multiplier token
Alice gains 8 money
Alice places action card Sponsors at position 1 (finishing action)
End of game
"""
        res = parser.parse_single_log(log, self.db, "timeline.txt")
        pa = res["players"]["Alice"]
        self.assertEqual(pa["break_incomes"][0]["triggered_by"], "Alice")
        self.assertEqual(res["breaks_timeline"][0]["triggered_by"], "Alice")

        md = parser.render_markdown(res, target_player="Alice")
        self.assertIn("触发者 (Triggered By)", md)
        self.assertIn("| Break 1 | M2 | Alice |", md)
        self.assertIn("### 9. 终局前 2 阶段逐动事实流水 (Last 2 Breaks Action Timeline)", md)
        self.assertIn("5 (X×1)", md)
        self.assertIn("未捐款", md)
        self.assertIn("X 行动 (建造 (Build))", md)
        self.assertIn("[乘数第2动]", md)

        # Solo mode break triggerer should render "-"
        solo_txt = (FIXTURES / "solo_win_sample.txt").read_text(encoding="utf-8")
        solo_res = parser.parse_single_log(solo_txt, self.db, "solo.txt")
        self.assertIsNone(solo_res["breaks_timeline"][0]["triggered_by"])
        solo_md = parser.render_markdown(solo_res)
        self.assertIn("| Break 1 |", solo_md)
        self.assertIn("| - |", solo_md)

    def test_management_plans_and_fixed_map_inference(self) -> None:
        plans = {
            "Predator Management Plan": "食肉动物管理计划",
            "Herbivore Management Plan": "食草动物管理计划",
            "Bird Management Plan": "鸟类管理计划",
            "Reptile Management Plan": "爬行动物管理计划",
            "Primate Management Plan": "灵长类管理计划",
            "Sea Animal Management Plan": "海洋动物管理计划",
        }
        for en, zh in plans.items():
            c = self.db.lookup(en)
            self.assertIsNotNone(c, f"Missing management plan: {en}")
            assert c is not None
            self.assertEqual(c["name_zh"], zh)
            self.assertEqual(c["category"], "project")
            self.assertIn("管理计划 (Management Plan)", parser.format_card_effect(c))

        # Fixed-map inference without "will play Map ..."
        for snippet, expected_map in [
            ("DemoPlayer draws Okapi Stable sponsor card(s) from the deck (Map 8 effect)", "Map 8a"),
            ("DemoPlayer stores 1 card from their hand (Map 11 Effect)", "Map 11"),
            ("DemoPlayer gains 2 appeal (Map 13 quarter bonus)", "Map 13"),
            ("DemoPlayer draws 1 card: Explorer (Map 14 effect)", "Map 14"),
        ]:
            log = f"Replay Ark Nova #900000064\nGame log\nMove 1 :10:00:00 AM\n{snippet}\nEnd of game\n"
            res = parser.parse_single_log(log, self.db, "infer.txt")
            self.assertEqual(res["players"]["DemoPlayer"]["map"], expected_map)

    def test_project_source_multiplier_attribution_and_size5_unique_buildings(self) -> None:
        log = """Replay Ark Nova #900000065
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 4a
Move 2 :10:00:10 AM
DemoPlayer chooses action card AssociationI with strength 5
DemoPlayer supports a conservation project on the second slot : Africa
DemoPlayer places action card Association at position 1 (finishing action)
Move 3 :10:00:20 AM
DemoPlayer chooses action card AssociationI with strength 5
DemoPlayer supports a conservation project on the first slot : Sea Cave
DemoPlayer plays a new conservation project: Sea Cave
DemoPlayer places action card Association at position 1 (finishing action)
Move 4 :10:00:30 AM
DemoPlayer chooses action card AssociationI with strength 5
DemoPlayer supports a conservation project on the first slot : Savanna
DemoPlayer buys a new conservation project from display: Savanna
DemoPlayer places action card Association at position 1 (finishing action)
Move 5 :10:00:40 AM
DemoPlayer chooses action card AnimalsI with strength 5
DemoPlayer adds a pavilion (Greater Flamingo)
Move 6 :10:00:45 AM
DemoPlayer adds a multiplier token on action card AssociationII
DemoPlayer places action card Animals at position 1 (finishing action)
Move 7 :10:00:50 AM
DemoPlayer chooses action card BuildI with strength 4
DemoPlayer pays 4 for building a size-2 enclosure
DemoPlayer gets 1 x Multiplier (conservation track bonus)
Move 8 :10:00:55 AM
DemoPlayer adds a multiplier token on action card BuildI
DemoPlayer places action card Build at position 1 (finishing action)
Move 9 :10:01:00 AM
DemoPlayer chooses action card AnimalsI with strength 5
DemoPlayer plays Red Panda for 10 and places it in a size-2 enclosure
DemoPlayer adds a pavilion (bonus)
Move 10 :10:01:05 AM
DemoPlayer adds a multiplier token on action card SponsorsII
DemoPlayer places action card Animals at position 1 (finishing action)
Move 11 :10:01:10 AM
DemoPlayer chooses action card SponsorsI with strength 5
DemoPlayer plays Excavation Site
Move 12 :10:01:15 AM
DemoPlayer adds a size-5 enclosure for free
DemoPlayer places action card Sponsors at position 1 (finishing action)
Move 13 :10:01:20 AM
DemoPlayer chooses action card SponsorsI with strength 5
DemoPlayer plays Amazon House
Move 14 :10:01:25 AM
DemoPlayer adds a size-5 enclosure for free
DemoPlayer places action card Sponsors at position 1 (finishing action)
Move 15 :10:01:30 AM
DemoPlayer chooses action card SponsorsI with strength 5
DemoPlayer plays WAZA Large Animal Program
Move 16 :10:01:35 AM
DemoPlayer adds a size-5 enclosure for free
DemoPlayer places action card Sponsors at position 1 (finishing action)
End of game
"""
        res = parser.parse_single_log(log, self.db, "batch2.txt")
        p = res["players"]["DemoPlayer"]

        # 1. Project source labels
        srcs = [(pr["project"], pr["source"]) for pr in p["projects_supported"]]
        self.assertEqual(
            srcs,
            [
                ("Africa", "场上已有 (Board)"),
                ("Sea Cave", "手牌新打 (From Hand)"),
                ("Savanna", "展示区直买 (From Display)"),
            ],
        )

        # 2. Multiplier attribution: only M5 pavilion gets placement bonus
        mult_bonuses = [
            (b["move"], b["what"], [x for x in b["bonuses"] if "乘数标记" in x])
            for b in p["buildings"]
            if any("乘数标记" in x for x in b["bonuses"])
        ]
        self.assertEqual(len(mult_bonuses), 1)
        self.assertEqual(mult_bonuses[0][0], 5)
        self.assertIn("乘数标记→协会 (Association) II (placement bonus)", mult_bonuses[0][2])

        # 3. Excavation Site & Amazon House = unique buildings (excluded from empty size-5 enclosures);
        #    WAZA Large Animal Program = genuine standard size-5 enclosure (counted as empty).
        b_by_move = {b["move"]: b for b in p["buildings"]}
        self.assertTrue(b_by_move[12].get("is_unique_building"))
        self.assertEqual(b_by_move[12].get("sponsor_card"), "Excavation Site")
        self.assertEqual(b_by_move[12].get("hexes"), 5)
        self.assertTrue(b_by_move[14].get("is_unique_building"))
        self.assertEqual(b_by_move[14].get("sponsor_card"), "Amazon House")
        self.assertEqual(b_by_move[14].get("hexes"), 5)
        self.assertFalse(b_by_move[16].get("is_unique_building"))
        self.assertIsNone(b_by_move[16].get("sponsor_card"))
        self.assertEqual(b_by_move[16].get("hexes"), 5)
        self.assertEqual(p["empty_standard_enclosures"], {"5": 1})

        md = parser.render_markdown(res)
        self.assertIn("（second 槽位｜场上已有 (Board)）", md)
        self.assertIn("（first 槽位｜手牌新打 (From Hand)）", md)
        self.assertIn("（first 槽位｜展示区直买 (From Display)）", md)
        self.assertIn("特殊建筑 (Unique Building): 发掘现场 (Excavation Site)", md)
        self.assertIn("特殊建筑 (Unique Building): 亚马逊馆 (Amazon House)", md)
        self.assertIn("[手牌]", md)
        self.assertIn("[展示区]", md)
        self.assertIn("贴乘数→协会II", md)
        self.assertIn("贴乘数→建造I", md)
        self.assertIn("贴乘数→赞助II", md)

    def test_exact_resource_tracking_appeal_cash_cutdown_trade_and_caps(self) -> None:
        # 1. Solo mode starting appeal = 20
        solo_txt = (FIXTURES / "solo_win_sample.txt").read_text(encoding="utf-8")
        solo_res = parser.parse_single_log(solo_txt, self.db, "solo.txt")
        self.assertEqual(solo_res["players"]["DemoPlayer"]["starting_appeal"], 20)

        # 2. MP Seat 1 = 0 appeal, Seat 2 = 1 appeal; Pilfering, Mark, Cards4, Animals3, Cut Down, Trade, X/Rep caps
        log = """Replay Ark Nova #900000066
Game log
Move 1 :10:00:00 AM
PlayerA will play Map 3a
PlayerB will play Map 11
Move 2 :10:00:10 AM
PlayerA chooses action card AnimalsI with strength 5
PlayerA pays to gain (Animals3 ability)
PlayerA places action card Animals at position 1 (finishing action)
Move 3 :10:00:20 AM
PlayerB chooses action card BuildI with strength 5
PlayerB pays 6 for building a size-3 enclosure
PlayerB gains 2 money for their mark on Cougar
PlayerB pays 2 money for Cards4 effect
PlayerB gives 5 money to PlayerA for Pilfering effect
PlayerB removes a size-3 empty standard enclosure and gains 6 money (Cut Down effect)
PlayerB gains 10 xtoken (demo)
PlayerB gains 12 reputation (demo)
PlayerB places action card Build at position 1 (finishing action)
Move 4 :10:00:30 AM
PlayerB chooses action card SponsorsI with strength 4
PlayerB trades 1 for (Trade effect)
PlayerB places action card Sponsors at position 1 (finishing action)
Starting a new break
PlayerA gains 10 money (appeal income)
PlayerB gains 10 money (appeal income)
End of the break
Move 5 :10:00:40 AM
PlayerA has 1 and scores -14 for having 0. PlayerA scores -13.
PlayerB has 1 and scores -14 for having 0. PlayerB scores -13.
End of game
"""
        res = parser.parse_single_log(log, self.db, "exact_res.txt")
        pa = res["players"]["PlayerA"]
        pb = res["players"]["PlayerB"]

        # Starting appeal: Seat 1 = 0 (+1 Animals3 = 1), Seat 2 = 1
        self.assertEqual(pa["starting_appeal"], 0)
        self.assertEqual(pb["starting_appeal"], 1)
        self.assertEqual(pa["action_log"][0]["appeal_after"], 1)
        self.assertEqual(pb["action_log"][0]["appeal_after"], 1)

        # Cash exactness:
        # PlayerA: 25 - 2 (Animals3) + 5 (Pilfering) = 28 before break -> 38 after break
        self.assertEqual(pa["break_snapshots"][0]["pre_break_money"], 28)
        self.assertEqual(pa["break_snapshots"][0]["money"], 38)
        self.assertFalse(pa["has_opaque_trade"])
        # PlayerB: 25 - 6 (size-3) + 2 (mark) - 2 (Cards4) - 5 (Pilfering) + 6 (Cut Down) = 20 before break -> 30 after
        self.assertEqual(pb["break_snapshots"][0]["pre_break_money"], 20)
        self.assertEqual(pb["break_snapshots"][0]["money"], 30)
        self.assertTrue(pb["has_opaque_trade"])
        # Cut Down removed the size-3 enclosure -> 0 built hexes & 0 empty enclosures
        self.assertEqual(pb["map_coverage"]["built_hexes"], 0)
        self.assertEqual(pb["empty_standard_enclosures"], {})
        # X-token capped at 5; Rep capped at 9 before Cards II
        self.assertEqual(pb["break_snapshots"][0]["x"], 5)
        self.assertEqual(pb["break_snapshots"][0]["rep"], 9)

        md = parser.render_markdown(res)
        self.assertIn("~20 → ~30", md)
        self.assertIn("交易(Trade)", md)

    def test_worker_tracking_and_all_25_map_unlock_profiles(self) -> None:
        # Verify all 25 official maps have verified unlock profiles
        self.assertEqual(set(parser.MAP_UNLOCK_PROFILES.keys()), set(parser.MAP_BUILDABLE_HEXES.keys()))
        self.assertIn("1合作园+1大学=升级(II)", parser.MAP_UNLOCK_PROFILES["m11"])
        self.assertIn("1合作园+1大学=升级(II)", parser.MAP_UNLOCK_PROFILES["m12"])
        self.assertIn("1合作园+1大学=升级(II)", parser.MAP_UNLOCK_PROFILES["mt1"])

        log = """Replay Ark Nova #900000067
Game log
Move 1 :10:00:00 AM
DemoPlayer will play Map 11
Move 2 :10:00:10 AM
DemoPlayer chooses action card AssociationI with strength 3
DemoPlayer takes a new Partner zoo
DemoPlayer places action card Association at position 1 (finishing action)
Move 3 :10:00:20 AM
DemoPlayer gains 1 xtoken
DemoPlayer places action card Association at position 1 (finishing action)
Starting a new break
All workers go back to each player's reserve
DemoPlayer gains 10 money (appeal income)
End of the break
Move 4 :10:00:30 AM
DemoPlayer chooses action card AssociationII with strength 5
DemoPlayer hires a new worker (Association2 effect)
DemoPlayer takes a new university
DemoPlayer takes 1 worker(s) back from the university zone to their notepad (Extra Shift effect)
DemoPlayer gets 1 x Fac
DemoPlayer takes a new university
DemoPlayer uses Association2 effect to reduce the strength of the task
DemoPlayer supports a conservation project on the first slot : Africa
DemoPlayer places action card Association at position 1 (finishing action)
End of game
"""
        res = parser.parse_single_log(log, self.db, "workers.txt")
        p = res["players"]["DemoPlayer"]
        self.assertEqual(p["workers_total"], 2)
        self.assertEqual(p["workers_gained"], 1)
        self.assertIn("1合作园+1大学=升级(II)", p["map_unlocks"])

        # B1 M2: Partner Zoo spends 1 -> 0/1
        # B1 M3: Association X-Action with 0/1 available workers -> explicitly annotated 无可用工人
        # Break returns 1/1 -> B2 M4: hire +1 (2/2), uni (-1 -> 1/2), Extra Shift (+1 -> 2/2),
        # free gets 1 x Fac uni (0 cost -> 2/2), Assoc2 boost (-1 -> 1/2), Project (-1 -> 0/2)
        at = p["association_timeline"]
        self.assertEqual(len(at), 3)
        self.assertEqual((at[0]["workers_before"], at[0]["workers_after"], at[0]["workers_total"]), (1, 0, 1))
        self.assertEqual((at[1]["workers_before"], at[1]["workers_after"], at[1]["workers_total"]), (0, 0, 1))
        self.assertIn("无可用工人", at[1]["details"][0])
        self.assertEqual((at[2]["workers_before"], at[2]["workers_after"], at[2]["workers_total"]), (1, 0, 2))

        md = parser.render_markdown(res)
        self.assertIn("地图解锁结构 (Map Unlocks)", md)
        self.assertIn("协会行动与工人明细 (Association & Worker Timeline)", md)
        self.assertIn("协会换X(无可用工人)(工0/1)", md)
        self.assertIn("工人 (前→后/总)", md)

    def test_zero_personal_leaks_in_repo(self) -> None:
        home_user = pathlib.Path.home().name
        patterns = [r"[A-Za-z]:\\Users\\", re.escape("awesome" + "-" + "llama")]
        if len(home_user) >= 3:
            patterns.append(re.escape(home_user))
        forbidden = re.compile("|".join(patterns), re.I)
        for p in sorted(REPO_ROOT.rglob("*")):
            if ".git" in p.parts or "__pycache__" in p.parts:
                continue
            if p.is_file() and p.suffix in (".py", ".js", ".mjs", ".html", ".md", ".txt"):
                txt = p.read_text(encoding="utf-8")
                m = forbidden.search(txt)
                self.assertIsNone(m, f"Personal reference leaked in {p}: {m.group(0) if m else ''}")


if __name__ == "__main__":
    unittest.main()
