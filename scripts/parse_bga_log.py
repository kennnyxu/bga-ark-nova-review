#!/usr/bin/env python3
"""
BGA Ark Nova Replay Log Parser & Analytics Engine.

Parses manually copied BGA gamereview text logs (single file or directory of .txt files)
and enriches every card/map mention with Ender-Wiggin2019/Next-Ark-Nova-Cards metadata
(cost, size, tags, abilities, Chinese & English names).

Usage:
  python parse_bga_log.py <path_to_txt_or_dir> [--player NAME] [--format md|json] [--out FILE]
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


BGA_CARD_ALIASES: dict[str, str] = {
    "indian cobra": "king cobra",
    "northern giraffe": "giraffe",
    "short snouted seahorse": "lined seahorse",
    "archaeologist": "archeologist",
    "llama": "lama",
    "coquerel s sifaka": "coquerels sifaka",
    "mediterranean rainbow wrasse": "mediterranean rainbow",
    "ecuadorian squirrel monkey": "ecuadorian squirell monkey",
    "victory column": "mascot statue",
}

BGA_EXTRA_CARDS: dict[str, dict[str, Any]] = {
    "predator management plan": {
        "id": "134",
        "category": "project",
        "name_en": "Predator Management Plan",
        "name_raw": "PREDATOR MANAGEMENT PLAN",
        "name_zh": "食肉动物管理计划",
        "project_type": "MANAGEMENT",
        "tag": "Predator",
        "source": "MARINE_WORLD",
    },
    "herbivore management plan": {
        "id": "135",
        "category": "project",
        "name_en": "Herbivore Management Plan",
        "name_raw": "HERBIVORE MANAGEMENT PLAN",
        "name_zh": "食草动物管理计划",
        "project_type": "MANAGEMENT",
        "tag": "Herbivore",
        "source": "MARINE_WORLD",
    },
    "bird management plan": {
        "id": "136",
        "category": "project",
        "name_en": "Bird Management Plan",
        "name_raw": "BIRD MANAGEMENT PLAN",
        "name_zh": "鸟类管理计划",
        "project_type": "MANAGEMENT",
        "tag": "Bird",
        "source": "MARINE_WORLD",
    },
    "reptile management plan": {
        "id": "137",
        "category": "project",
        "name_en": "Reptile Management Plan",
        "name_raw": "REPTILE MANAGEMENT PLAN",
        "name_zh": "爬行动物管理计划",
        "project_type": "MANAGEMENT",
        "tag": "Reptile",
        "source": "MARINE_WORLD",
    },
    "primate management plan": {
        "id": "138",
        "category": "project",
        "name_en": "Primate Management Plan",
        "name_raw": "PRIMATE MANAGEMENT PLAN",
        "name_zh": "灵长类管理计划",
        "project_type": "MANAGEMENT",
        "tag": "Primate",
        "source": "MARINE_WORLD",
    },
    "sea animal management plan": {
        "id": "139",
        "category": "project",
        "name_en": "Sea Animal Management Plan",
        "name_raw": "SEA ANIMAL MANAGEMENT PLAN",
        "name_zh": "海洋动物管理计划",
        "project_type": "MANAGEMENT",
        "tag": "SeaAnimal",
        "source": "MARINE_WORLD",
    },
}

MAP_BUILDABLE_HEXES: dict[str, int] = {
    "ma": 42, "m0": 39,
    "m1": 42, "m1a": 42,
    "m2": 42, "m2a": 42,
    "m3": 42, "m3a": 42,
    "m4": 42, "m4a": 42,
    "m5": 43, "m5a": 43,
    "m6": 42, "m6a": 42,
    "m7": 42, "m7a": 42,
    "m8": 42, "m8a": 42,
    "m9": 43, "m10": 44,
    "m11": 42, "m12": 42, "m13": 42, "m14": 42,
    "mt1": 42,
}

# Map A pre-places a size-3 enclosure + kiosk (4 hexes) at setup without BGA log lines
MAP_STARTING_COVERED: dict[str, int] = {"ma": 4}
MAP_STARTING_STD_ENCLOSURES: dict[str, dict[int, int]] = {"ma": {3: 1}}

_STD_RIGHT_UNLOCK = "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园/第3学/第3额外工人各+1保育"
_STD_LEFT_UNLOCK = "左侧：上排(抢牌/免费2格/每休+5钱)；下排(升级/+1工人/+12钱/+3X)"

# Pixel-verified right-side Association & left-side Conservation track unlock profiles for all 25 official maps
MAP_UNLOCK_PROFILES: dict[str, str] = {
    "ma": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m0": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m1": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m1a": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m2": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m2a": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m3": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园=+1保育，第3学=+2保育（工人栏无奖励）｜左侧：下排第1格=额外行动(非升级)",
    "m3a": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园=+1保育，第3学=+2保育（工人栏无奖励）｜左侧：下排第1格=额外行动(非升级)",
    "m4": f"{_STD_RIGHT_UNLOCK}｜左侧：下排第1格=免费拿大学(非升级)",
    "m4a": f"{_STD_RIGHT_UNLOCK}｜左侧：下排第1格=免费拿大学(非升级)",
    "m5": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m5a": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m6": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园=+1保育，第3学无奖励，第3额外工人=+2保育｜左侧：上排多1格(2×拿牌)，下排无升级(+1工人/+12钱/+3X)",
    "m6a": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园=+1保育，第3学无奖励，第3额外工人=+2保育｜左侧：上排多1格(2×拿牌)，下排无升级(+1工人/+12钱/+3X)",
    "m7": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园无奖励，第3学=+1保育，第3额外工人=+2保育｜左侧：上排多1格(免费2格/黑亭)，下排无升级(+1工人/+12钱/+3X)",
    "m7a": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园无奖励，第3学=+1保育，第3额外工人=+2保育｜左侧：上排多1格(免费2格/黑亭)，下排无升级(+1工人/+12钱/+3X)",
    "m8": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m8a": f"{_STD_RIGHT_UNLOCK}｜{_STD_LEFT_UNLOCK}",
    "m9": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园=+2保育，第3学=+1保育（工人栏无奖励）｜左侧：下排第1格=移除大洲标记(非升级)",
    "m10": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园=+1保育，第3学无奖励，第3额外工人=+2保育｜左侧：下排第1格=+2声望(非升级)",
    "m11": "右侧（⚡横向配对）：1合作园+1大学=升级(II)、2园+2学=加班(Extra Shift)、3园+3学=+1保育；单列第3园=+1工人、第4园=+1保育、第2额外工人=升级(II)、第3额外工人=+1保育｜左侧：标准",
    "m12": "右侧（⚡横向配对）：1合作园+1大学=升级(II)、2园+2学=升级(II)；第2学另给1遮罩标记；第3园=+1工人、第4园=+2保育、第3额外工人=+1保育｜左侧：下排第1格=特殊捕获(非升级)",
    "m13": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园=+1保育，第3学=+2保育（工人栏无奖励）｜左侧：上排第2格=亭(非2格)、下排第1格=3×亭(非升级)",
    "m14": "右侧：第2合作园/第2大学=升级(II)，第3园=+1工人，第4园=+1保育，第3学=+1保育，第1/2/3额外工人各抓1张人物赞助(第3工人另+1保育)｜左侧：上排多1格(抓人物赞助)，下排无升级",
    "mt1": "右侧（⚡横向配对）：1合作园+1大学=升级(II)、2园+2学=升级(II)；第3园=+1工人、第4园=+1保育、第3学=+1保育；第1/2额外工人各+1声望、第3额外工人=+1保育｜左侧：上排第1格解锁弃牌+1强、下排第1格=+3声望(非升级)",
}

STANDARD_BUILDING_HEXES: dict[str, int] = {
    "a size-1 enclosure": 1,
    "a size-2 enclosure": 2,
    "a size-3 enclosure": 3,
    "a size-4 enclosure": 4,
    "a size-5 enclosure": 5,
    "a kiosk": 1,
    "a pavilion": 1,
    "the petting zoo": 3,
    "the small aquarium": 2,
    "the large aquarium": 5,
    "the reptile house": 5,
    "the large bird aviary": 5,
    "the underwater tunnel": 0,  # Placed ON 2 water spaces -> 0 buildable hexes
}

UNIQUE_BUILDING_HEXES: dict[str, int] = {
    "meerkat den": 3,
    "penguin pool": 4,
    "aquarium": 4,
    "cable car": 4,
    "baboon rock": 4,
    "rhesus monkey park": 4,
    "barred owl hut": 3,
    "sea turtle tank": 4,
    "polar bear exhibit": 4,
    "spotted hyena compound": 4,
    "okapi stable": 4,
    "zoo school": 3,
    "adventure playground": 2,
    "water playground": 2,
    "side entrance": 2,
    "excavation site": 5,
    "amazon house": 5,
    "underwater tunnel": 0,
}

ACTION_CARD_BILINGUAL: dict[str, str] = {
    "Animals": "动物 (Animals)",
    "Association": "协会 (Association)",
    "Build": "建造 (Build)",
    "Cards": "抽牌 (Cards)",
    "Sponsors": "赞助 (Sponsors)",
    "X-Action": "X 行动 (X-Action)",
}

TAG_REQ_BILINGUAL: dict[str, str] = {
    "Africa": "非洲 (Africa)",
    "Americas": "美洲 (Americas)",
    "Asia": "亚洲 (Asia)",
    "Australia": "澳洲 (Australia)",
    "Europe": "欧洲 (Europe)",
    "Bird": "鸟类 (Bird)",
    "Predator": "食肉动物 (Predator)",
    "Herbivore": "食草动物 (Herbivore)",
    "Primate": "灵长类 (Primate)",
    "Reptile": "爬行动物 (Reptile)",
    "SeaAnimal": "海洋动物 (Sea Animal)",
    "Pet": "宠物 (Pet)",
    "Bear": "熊类 (Bear)",
    "Science": "科研 (Science)",
    "Rock": "岩石 (Rock)",
    "Water": "水域 (Water)",
    "AnimalsII": "动物 II (Animals II)",
    "SponsorsII": "赞助 II (Sponsors II)",
    "Partner_Zoo": "合作动物园 (Partner Zoo)",
    "University": "大学 (University)",
    "Reputation": "声望 (Reputation)",
    "Reputation_3": "3 声望 (Reputation 3)",
    "Kiosk": "售货亭 (Kiosk)",
    "Appeal": "魅力 (Appeal)",
    "ALL_ANIMALS": "全动物类 (All Animals)",
    "ALL_CONTINENTS": "全大洲 (All Continents)",
    "ANIMAL_SIZE_2": "小型动物 ≤2 格 (Small Animals Size ≤2)",
    "ANIMAL_SIZE_4": "大型动物 ≥4 格 (Large Animals Size ≥4)",
}

SPECIAL_ENCLOSURE_BILINGUAL: dict[str, str] = {
    "LargeBirdAviary": "大鸟舍 (Large Bird Aviary)",
    "ReptileHouse": "爬行动物馆 (Reptile House)",
    "Aquarium": "水族馆 (Aquarium)",
    "PettingZoo": "抚摸动物园 (Petting Zoo)",
}

ABILITY_BILINGUAL: dict[str, tuple[str, str]] = {
    "ACTION_ASSOCIATION": ("额外协会行动", "Action: Association"),
    "ACTION_BUILDING": ("额外建造行动", "Action: Build"),
    "ACTION_CARDS": ("额外抽牌行动", "Action: Cards"),
    "ACTION_SPONSORS": ("额外赞助行动", "Action: Sponsors"),
    "ADAPT": ("适应", "Adapt"),
    "APPEAL": ("魅力", "Appeal"),
    "ASSERTION": ("宣示", "Assertion"),
    "BOOST_ANIMAL": ("强化动物卡", "Boost: Animals"),
    "BOOST_ASSOCIATION": ("强化协会卡", "Boost: Association"),
    "BOOST_BUILDING": ("强化建造卡", "Boost: Build"),
    "BOOST_CARD": ("强化抽牌卡", "Boost: Cards"),
    "BOOST_SPONSORS": ("强化赞助卡", "Boost: Sponsors"),
    "CAMOUFLAGE": ("伪装", "Camouflage"),
    "CLEVER": ("机智", "Clever"),
    "CONSERVATION_POINT": ("保育点", "Conservation"),
    "CONSTRICTION": ("缠绕", "Constriction"),
    "CUT_DOWN": ("削减", "Cut Down"),
    "DETERMINATION": ("果断", "Determination"),
    "DIGGING": ("挖掘", "Digging"),
    "DOMINANCE": ("支配", "Dominance"),
    "EXTRA_SHIFT": ("额外轮换", "Extra Shift"),
    "FLOCK_ANIMAL": ("群居动物", "Flock Animal"),
    "FULL_THROATED": ("高歌", "Full-Throated"),
    "GLIDE": ("滑翔", "Glide"),
    "HELPFUL": ("助益", "Helpful"),
    "HUNTER": ("狩猎", "Hunter"),
    "HYPNOSIS": ("催眠", "Hypnosis"),
    "ICONIC_ANIMAL": ("标志性动物", "Iconic Animal"),
    "INVENTIVE": ("创造力", "Inventive"),
    "INVENTIVE_BEAR": ("熊类创造力", "Inventive: Bear"),
    "INVENTIVE_PRIMARY": ("灵长创造力", "Inventive: Primate"),
    "JUMPING": ("跳跃", "Jumping"),
    "MARK": ("标记", "Mark"),
    "MARKETING": ("营销", "Marketing"),
    "MONKEY_GANG": ("猴群", "Monkey Gang"),
    "MULTIPLIER_ASSOCIATION": ("协会乘数", "Multiplier: Association"),
    "MULTIPLIER_BUILDING": ("建造乘数", "Multiplier: Build"),
    "MULTIPLIER_CARD": ("抽牌乘数", "Multiplier: Cards"),
    "MULTIPLIER_SPONSORS": ("赞助乘数", "Multiplier: Sponsors"),
    "PACK": ("群猎", "Pack"),
    "PEACOCKING": ("开屏", "Peacocking"),
    "PERCEPTION_4": ("感知", "Perception"),
    "PETTING_ZOO_ANIMAL": ("抚摸动物园动物", "Petting Zoo Animal"),
    "PILFERING_1": ("窃取 1", "Pilfering 1"),
    "PILFERING_2": ("窃取 2", "Pilfering 2"),
    "POSTURING": ("炫耀", "Posturing"),
    "POUCH": ("育儿袋", "Pouch"),
    "REEF_MONEY": ("礁石金钱", "Reef Money"),
    "REPUTATION": ("声望", "Reputation"),
    "RESISTANCE": ("韧性", "Resistance"),
    "SCAVENGING": ("拾荒", "Scavenging"),
    "SCUBA_DIVE": ("深潜", "Scuba Dive"),
    "SEA_ANIMAL_MAGNET": ("海洋磁铁", "Sea Animal Magnet"),
    "SHARK_ATTACK": ("鲨鱼袭击", "Shark Attack"),
    "SNAPPING_1": ("抢牌 1", "Snapping 1"),
    "SNAPPING_2": ("抢牌 2", "Snapping 2"),
    "SPONSOR_MAGNET": ("赞助磁铁", "Sponsor Magnet"),
    "SPRINT": ("冲刺", "Sprint"),
    "SUN_BATHING": ("日光浴", "Sun Bathing"),
    "SYMBIOSIS": ("共生", "Symbiosis"),
    "TAKE_CARD_IN_RANGE": ("声望范围拿牌", "Take Card in Range"),
    "TRADE": ("交易", "Trade"),
    "VENOM": ("毒液", "Venom"),
    "WATER_AFFINITY": ("亲水", "Water Affinity"),
}


def format_action_card_bilingual(ac: str) -> str:
    return ACTION_CARD_BILINGUAL.get(ac, ac)


def format_tag_bilingual(tag: str) -> str:
    return TAG_REQ_BILINGUAL.get(tag, tag)


def format_ability_bilingual(raw: str) -> str:
    m = re.match(r"^([A-Z0-9_]+)(?:\(([^)]*)\))?$", raw.strip())
    if not m:
        return raw
    key, param = m.group(1), m.group(2)
    pair = ABILITY_BILINGUAL.get(key)
    if not pair:
        return raw
    zh, en = pair
    if param is not None and param != "":
        return f"{zh} ({en} {param})"
    return f"{zh} ({en})"


def format_special_enclosure_bilingual(raw: str) -> str:
    m = re.match(r"^([A-Za-z0-9_]+)(?:\(([^)]*)\))?$", raw.strip())
    if not m:
        return raw
    key, param = m.group(1), m.group(2)
    label = SPECIAL_ENCLOSURE_BILINGUAL.get(key, key)
    if param is not None and param != "":
        return f"{label} ×{param}"
    return label


def format_enclosure_bilingual(enc: str) -> str:
    s = (enc or "").strip()
    if not s:
        return "未知 (Unknown)"
    m_sz = re.match(r"^a size-(\d+) enclosure$", s, re.I)
    if m_sz:
        n = m_sz.group(1)
        return f"{n} 格围栏 (Size-{n} Enclosure)"
    mapping = {
        "a kiosk": "售货亭 (Kiosk)",
        "a pavilion": "休憩亭 (Pavilion)",
        "a unique building": "特殊建筑 (Unique Building)",
        "the large bird aviary": "大鸟舍 (Large Bird Aviary)",
        "the reptile house": "爬行动物馆 (Reptile House)",
        "the petting zoo": "抚摸动物园 (Petting Zoo)",
        "the small aquarium": "小水族馆 (Small Aquarium)",
        "the large aquarium": "大水族馆 (Large Aquarium)",
        "the underwater tunnel": "海底隧道 (Underwater Tunnel)",
        "flocking ability": "群居能力 (Flocking)",
        "an inverted enclosure": "翻转围栏 (Inverted Enclosure)",
        "special/free": "特殊/免费 (Special/Free)",
        "unknown": "未知 (Unknown)",
    }
    return mapping.get(s.lower(), s)


def _fmt_num(val: Any) -> str:
    return "?" if val is None else str(val)


def score_from_cp(cp: int) -> int:
    """Exact Ark Nova BGA conservation-point score contribution (crossing threshold = 100)."""
    return (2 * cp - 14) if cp <= 10 else (6 + 3 * (cp - 10))


def compute_card_realized_yield(p: dict[str, Any], card_name: str) -> str:
    """Aggregate direct logged resource gains attributed to a specific card name."""
    target = normalize_name(card_name)
    if not target:
        return "-"
    buckets = (
        ("money_gained_by_source", "钱 (Money)"),
        ("appeal_sources", "魅力 (Appeal)"),
        ("conservation_sources", "保育 (Conservation)"),
        ("reputation_sources", "声望 (Reputation)"),
        ("xtokens_sources", "X 标记 (X-Token)"),
    )
    parts: list[str] = []
    for field, label in buckets:
        total = sum(v for k, v in p.get(field, {}).items() if normalize_name(k) == target)
        if total:
            parts.append(f"+{total} {label}")
    return " / ".join(parts) if parts else "-"


def normalize_name(name: str) -> str:
    s = name.strip().lower()
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("-", " ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def clean_effect_text(text: str) -> str:
    """Normalize Next-Ark-Nova-Cards HTML tags and placeholder tokens into readable bilingual text."""
    s = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    s = s.replace("**", "").strip()
    s = re.sub(r"\{Money-(\d+)\}", r"\1 钱 (Money)", s)
    s = re.sub(r"\{Money\}", "钱 (Money)", s)
    s = re.sub(r"\{ConservationPoint-(\d+)\}", r"\1 保育 (Conservation)", s)
    s = re.sub(r"\{ConservationPoint\}", "保育 (Conservation)", s)
    s = re.sub(r"\{Appeal-(\d+)\}", r"\1 魅力 (Appeal)", s)
    s = re.sub(r"\{Appeal\}", "魅力 (Appeal)", s)
    s = re.sub(r"\{Reputation-(\d+)\}", r"\1 声望 (Reputation)", s)
    s = re.sub(r"\{Reputation\}", "声望 (Reputation)", s)
    s = re.sub(r"\{XToken-(\d+)\}", r"\1 X 标记 (X-Token)", s)
    s = re.sub(r"\{XToken\}", "X 标记 (X-Token)", s)
    s = re.sub(r"\{Kiosk\}", "售货亭 (Kiosk)", s)
    s = re.sub(r"\{([^}]+)\}", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s+([，。；：！？])", r"\1", s)
    return s


def format_card_requirements(c: dict[str, Any]) -> str:
    parts: list[str] = [format_tag_bilingual(r) for r in c.get("requirements", [])]
    if c.get("rock"):
        parts.append(f"岩石 (Rock) ×{c['rock']}")
    if c.get("water"):
        parts.append(f"水域 (Water) ×{c['water']}")
    return ", ".join(parts) if parts else "无 (None)"


def format_card_effect(c: dict[str, Any]) -> str:
    cat = c.get("category")
    if cat == "animal":
        bits: list[str] = []
        if c.get("appeal"):
            bits.append(f"魅力 (Appeal) +{c['appeal']}")
        if c.get("conservation"):
            bits.append(f"保育 (Conservation) +{c['conservation']}")
        if c.get("reputation"):
            bits.append(f"声望 (Reputation) +{c['reputation']}")
        if c.get("abilities"):
            bits.append(" ".join(format_ability_bilingual(a) for a in c["abilities"]))
        if c.get("reef_effects"):
            bits.append("礁石效果 (Reef): " + " ".join(format_ability_bilingual(a) for a in c["reef_effects"]))
        return " | ".join(bits) if bits else "-"
    if cat == "sponsor":
        bits = []
        if c.get("appeal"):
            bits.append(f"魅力 (Appeal) +{c['appeal']}")
        if c.get("conservation"):
            bits.append(f"保育 (Conservation) +{c['conservation']}")
        if c.get("reputation"):
            bits.append(f"声望 (Reputation) +{c['reputation']}")
        effs = [clean_effect_text(e) for e in c.get("effects_zh", []) if e]
        if effs:
            bits.append("；".join(effs))
        return " | ".join(bits) if bits else "-"
    if cat == "endgame":
        return clean_effect_text(c.get("desc_zh") or c.get("desc_en") or "-")
    if cat == "project":
        tag = c.get("tag")
        tag_lbl = format_tag_bilingual(tag) if tag else "-"
        ptype = (c.get("project_type") or "").upper()
        if ptype == "BREED":
            return f"繁育计划 (Breeding): {tag_lbl}｜每槽固定 2 保育 (CP) + 2/1/0 声望 (Rep)（需 1 只对应物种动物 + 同大洲合作园）"
        if ptype == "RELEASE":
            return f"放生项目 (Release): {tag_lbl}｜放生 4-5/3/1-2 格动物得 5/4/3 保育 (CP)"
        if ptype == "BASE":
            return f"基础保育项目 (Base): {tag_lbl}｜1/2/3 号槽 5/4/2 或 5/3/2 保育 (CP)"
        if ptype == "NORMAL":
            return f"手牌保育项目 (Normal): {tag_lbl}｜1/2/3 号槽 4/3/2 保育 (CP)"
        if ptype == "MANAGEMENT":
            return f"管理计划 (Management Plan): {tag_lbl}｜保育项目（按槽位需求触发对应保育/声望与即时奖励）"
        return f"保育项目 (Conservation Project): {tag_lbl}"
    return "-"


def detect_ignore_condition_sources(map_info: dict[str, Any] | None, sponsors_played: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Identify maps and played sponsors that let the player ignore card requirements."""
    sources: list[dict[str, str]] = []
    if map_info and map_info.get("id", "").lower() in ("m6", "m6a"):
        sources.append(
            {
                "type": "map",
                "name": f"{map_info.get('id')} {map_info.get('name_zh', '')} (Research Institute)".strip(),
                "rule": "连接研究院后，每次打出动物卡可忽略 1 个前置条件（不可忽略岩石 (Rock)/水域 (Water) 需求）",
                "scope": "animal_non_terrain",
            }
        )
    for sp in sponsors_played:
        cid = str(sp.get("card_id") or "")
        cname = normalize_name(sp.get("card") or "")
        if cid == "219" or cname == "diversity researcher":
            sources.append(
                {
                    "type": "sponsor",
                    "name": f"{sp.get('name_zh')} (Diversity Researcher) (B{sp.get('break')} M{sp.get('move')})",
                    "rule": "忽略所有水域 (Water) 和岩石 (Rock) 需求，并可覆盖岩/水格",
                    "scope": "terrain",
                }
            )
        elif cid == "263" or cname == "waza large animal program":
            sources.append(
                {
                    "type": "sponsor",
                    "name": f"{sp.get('name_zh')} (WAZA Large Animal Program) (B{sp.get('break')} M{sp.get('move')})",
                    "rule": "打出大型动物（栏位 ≥4）时可忽略 1 个前置条件",
                    "scope": "large_animal",
                }
            )
    return sources


class CardDB:
    def __init__(self, db_path: Path):
        data = json.loads(db_path.read_text(encoding="utf-8"))
        self.cards: list[dict[str, Any]] = data["cards"]
        self.maps: dict[str, dict[str, Any]] = data["maps"]
        self.index: dict[str, dict[str, Any]] = {}
        for card in self.cards:
            for cand in (card.get("name_raw", ""), card.get("name_en", "")):
                k = normalize_name(cand)
                if k and k not in self.index:
                    self.index[k] = card

    def lookup(self, name: str) -> dict[str, Any] | None:
        k = normalize_name(name)
        if k in self.index:
            return self.index[k]
        alias = BGA_CARD_ALIASES.get(k)
        if alias and alias in self.index:
            return self.index[alias]
        # Try stripping trailing 's' or minor punctuation variations
        if k.endswith("s") and k[:-1] in self.index:
            return self.index[k[:-1]]
        if k in BGA_EXTRA_CARDS:
            return BGA_EXTRA_CARDS[k]
        return None

    def format_card(self, name: str, with_meta: bool = False) -> str:
        c = self.lookup(name)
        if not c:
            return name
        zh = c.get("name_zh") or name
        label = f"{zh} ({name})" if zh != name else name
        if not with_meta:
            return label
        cat = c["category"]
        reqs = format_card_requirements(c)
        eff = format_card_effect(c)
        if cat == "animal":
            tags = ", ".join(format_tag_bilingual(t) for t in c.get("tags", []))
            spec = f" ({', '.join(format_special_enclosure_bilingual(s) for s in c['special_enclosures'])})" if c.get("special_enclosures") else ""
            return f"{label} [动物 (Animal) | 费 {_fmt_num(c.get('price'))} | 栏 {_fmt_num(c.get('size'))}{spec} | 前置条件: {reqs} | 最终效果: {eff} | 标签: {tags or '-'}]"
        if cat == "sponsor":
            tags = ", ".join(format_tag_bilingual(t) for t in c.get("tags", []))
            return f"{label} [赞助 (Sponsor) | 强度 {_fmt_num(c.get('strength'))} | 前置条件: {reqs} | 最终效果: {eff} | 标签: {tags or '-'}]"
        if cat == "project":
            return f"{label} [保育项目 (Conservation Project) | {eff}]"
        if cat == "endgame":
            return f"{label} [终局计分 (Final Scoring) | 最终效果: {eff}]"
        return label

    def lookup_map(self, map_str: str) -> dict[str, Any] | None:
        # e.g. "Map 2a" -> "m2a", "Map 5" -> "m5", "Map 0" -> "m0", "Map A" -> "mA", "Map T1" -> "mt1"
        m = re.search(r"map\s*(t\d+|\d+[a-z]?|[a-z])\b", map_str, re.I)
        if not m:
            return None
        key = "m" + m.group(1).lower()
        if key in self.maps:
            return self.maps[key]
        for k, v in self.maps.items():
            if k.lower() == key:
                return v
        return None


def split_card_list(raw: str) -> list[str]:
    return [p.strip() for p in raw.split(",") if p.strip()]


def new_player_state(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "map": None,
        "action_cards_setup": None,
        "final_score": None,
        "appeal_final": None,
        "conservation_final": None,
        "initial_hand_drawn": [],
        "initial_hand_discarded": [],
        "initial_hand_kept": [],
        "scoring_cards_drawn": [],
        "scoring_cards_discarded": [],
        "total_actions": 0,
        "x_actions": 0,
        "multiplier_uses": 0,
        "extra_actions": 0,
        "actions_by_break": defaultdict(int),
        "action_counts": Counter(),
        "action_strength_sum": Counter(),
        "action_log": [],
        "upgrades": [],
        "animals_played": [],
        "animals_released": [],
        "sponsors_played": [],
        "projects_supported": [],
        "partner_zoos": 0,
        "universities": 0,
        "workers_gained": 0,
        "donations": [],
        "buildings": [],
        "snaps": [],
        "display_takes": [],
        "break_discards": [],
        "break_triggers": 0,
        "cards_blind_draws": 0,
        "clever_uses": 0,
        "boost_uses": 0,
        "low_strength_actions": 0,
        "map_effects": [],
        "xtokens_gained": 0,
        "xtokens_spent": 0,
        "xtokens_sources": Counter(),
        "appeal_sources": Counter(),
        "conservation_sources": Counter(),
        "reputation_sources": Counter(),
        "money_gained_by_source": Counter(),
        "money_spent_by_category": Counter(),
        "break_incomes": [],
        "break_snapshots": [],
        "crossing_events": [],
        "map_filled": False,
        "map_filled_move": None,
        "map_filled_break": None,
        "enclosure_expansions": [],
        "enclosure_removals": [],
        "enclosure_moves": [],
        "association_timeline": [],
        "starting_appeal": 0,
        "_run_money": 25,
        "_run_rep": 1,
        "_run_x": 0,
        "_run_appeal": 0,
        "_run_cp": 0,
        "_has_opaque_trade": False,
        "_cards_upgraded": False,
        "_workers_total": 1,
        "_workers_avail": 1,
        "_assoc_zones": {"rep": 0, "pz": 0, "uni": 0, "proj": 0},
        "_pending_free_pz_move": None,
        "_pending_free_uni_move": None,
        "_pending_x_spent": 0,
        "_last_expansion_idx": None,
        "_turn_has_chosen": False,
        "_current_action": None,
        "_last_building_idx": None,
        "_pending_track_mult_move": None,
        "_pending_animal_mults": [],
        "_card_evidence": set(),
    }


def parse_single_log(text: str, db: CardDB, source_file: str = "<stdin>") -> dict[str, Any]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    table_id = None
    for ln in lines[:40]:
        m = re.search(r"Replay Ark Nova\s*#(\d+)", ln, re.I)
        if m:
            table_id = m.group(1)
            break

    # Trim to Game log .. End of game if markers exist
    start_idx = 0
    end_idx = len(lines)
    for i, ln in enumerate(lines):
        if ln == "Game log":
            start_idx = i + 1
            break
    for i in range(start_idx, len(lines)):
        if ln := lines[i]:
            if ln == "End of game" or ln.startswith("Thinking time evolution"):
                end_idx = i
                break

    log_lines = lines[start_idx:end_idx]

    players: dict[str, dict[str, Any]] = {}
    pov_player: str | None = None
    current_move: int = 0
    current_time: str = ""
    current_break: int = 1
    in_break: bool = False
    current_break_income: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    pending_you_draws: list[dict[str, Any]] = []
    pending_you_discards: list[dict[str, Any]] = []
    pending_you_evidence: list[dict[str, Any]] = []
    pending_you_map11_store: list[dict[str, Any]] = []
    pending_you_map11_take: list[dict[str, Any]] = []
    initial_draw_pools: list[list[str]] = []
    initial_discard_pools: list[list[str]] = []
    initial_scoring_pools: list[list[str]] = []
    initial_draw_move: int | None = None
    initial_discard_move: int | None = None
    breaks_timeline: list[dict[str, Any]] = []
    display_events: list[dict[str, Any]] = []
    is_solo = any("solo mode" in ln.lower() for ln in lines) or (
        "Choose your point of view:" in lines[:40]
        and any(ln in ("Winner", "Loser") for ln in lines[:40])
    )
    # Pre-scan actual turn order for exact starting Appeal (Solo=20; MP Seat 1..4 = 0..3)
    turn_order: list[str] = []
    for _ln in log_lines:
        _m_to = re.match(r"^(.+?) (?:chooses action card|gains 1 xtoken$)", _ln)
        if _m_to:
            _pn = _m_to.group(1)
            if not _pn.startswith("You ") and _pn not in turn_order:
                turn_order.append(_pn)
    if len(turn_order) < 2:
        for _ln in log_lines:
            _m_mp = re.match(r"^(.+?) will play Map ", _ln)
            if _m_mp and _m_mp.group(1) not in turn_order:
                turn_order.append(_m_mp.group(1))
    final_score_lines: list[str] = []
    endgame_triggered = False
    observed_tournament_map: str | None = None
    last_display_actor: tuple[str, int, int] | None = None
    current_break_trigger: str | None = None

    def get_p(pname: str) -> dict[str, Any]:
        if pname not in players:
            ps = new_player_state(pname)
            start_ap = 20 if is_solo else (turn_order.index(pname) if len(turn_order) >= 2 and pname in turn_order else 0)
            ps["starting_appeal"] = start_ap
            ps["_run_appeal"] = start_ap
            players[pname] = ps
        return players[pname]

    def spend_assoc_worker(ps: dict[str, Any], zone_key: str) -> None:
        cost = 2 if ps["_assoc_zones"][zone_key] > 0 else 1
        ps["_workers_avail"] = max(0, ps["_workers_avail"] - cost)
        ps["_assoc_zones"][zone_key] += cost

    def stamp_last_action(ps: dict[str, Any]) -> None:
        if ps["action_log"]:
            last = ps["action_log"][-1]
            last["money_after"] = ps["_run_money"]
            last["x_after"] = ps["_run_x"]
            last["appeal_after"] = ps["_run_appeal"]
            last["cp_after"] = ps["_run_cp"]
            last["score_after"] = ps["_run_appeal"] + score_from_cp(ps["_run_cp"])
            last["workers_avail_after"] = ps["_workers_avail"]
            last["workers_total_after"] = ps["_workers_total"]
            last["approx_res"] = ps["_has_opaque_trade"]
            if last.get("action") == "Association" and not last.get("_assoc_recorded"):
                last["_assoc_recorded"] = True
                ps["association_timeline"].append(
                    {
                        "break": last["break"],
                        "move": last["move"],
                        "kind": "Association",
                        "level": last.get("level"),
                        "strength": last.get("strength"),
                        "workers_before": last.get("workers_avail_before", ps["_workers_avail"]),
                        "workers_after": ps["_workers_avail"],
                        "workers_total": ps["_workers_total"],
                        "details": list(last.get("details") or []),
                        "donated": bool(last.get("donated")),
                    }
                )

    def add_action_detail(ps: dict[str, Any], text: str) -> None:
        if ps["_turn_has_chosen"] and ps["action_log"]:
            ps["action_log"][-1].setdefault("details", []).append(text)

    def record_crossing_if_near(pname: str, event_desc: str) -> None:
        nonlocal endgame_triggered
        p = get_p(pname)
        sc = p["_run_appeal"] + score_from_cp(p["_run_cp"])
        if sc >= 85 or endgame_triggered:
            crossed = sc >= 100
            if crossed and not endgame_triggered:
                endgame_triggered = True
            p["crossing_events"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "event": event_desc,
                    "appeal": p["_run_appeal"],
                    "cp": p["_run_cp"],
                    "score": sc,
                    "crossed": crossed,
                }
            )

    def pop_matching_you(
        queue: list[dict[str, Any]],
        expected_types: tuple[str, ...],
        pname: str,
        allow_multi_player: bool = False,
        drawn_cards: list[str] | None = None,
    ) -> dict[str, Any] | None:
        """Match a POV 'You ...' event strictly on the same Move.

        In BGA finished gamereview replays, initial 8-card draws, 2-card scoring draws,
        and initial 4-card discards are logged for EVERY player in the same Move.
        When `drawn_cards` is provided for initial discard matching, match by subset
        intersection so reversed submission orders still attribute cleanly.
        """
        nonlocal pov_player
        while queue and queue[0]["move"] < current_move:
            queue.pop(0)
        if not queue:
            return None
        if not allow_multi_player and pov_player is not None and pname != pov_player:
            return None

        if drawn_cards:
            drawn_set = set(drawn_cards)
            for idx, ev in enumerate(queue):
                if ev["move"] == current_move and ev["type"] in expected_types:
                    if ev["cards"] and set(ev["cards"]).issubset(drawn_set):
                        if pov_player is None:
                            pov_player = pname
                        return queue.pop(idx)

        for idx, ev in enumerate(queue):
            if ev["move"] == current_move and ev["type"] in expected_types:
                if pov_player is None:
                    pov_player = pname
                return queue.pop(idx)
        return None

    for ln in log_lines:
        # Move header: "Move 2 :12/20/2026 11:22:47 PM" or "Move 3 :11:23:10 PM"
        m_move = re.match(r"^Move\s+(\d+)\s*:\s*(.*)$", ln)
        if m_move:
            current_move = int(m_move.group(1))
            current_time = m_move.group(2).strip()
            continue

        if ln.startswith("Game result notice:"):
            if "solo mode" in ln.lower():
                is_solo = True
            continue

        if ln == "Starting a new break":
            in_break = True
            last_display_actor = None
            current_break_income = defaultdict(lambda: defaultdict(int))
            for ps in players.values():
                ps["_pre_break_money"] = ps["_run_money"]
            continue

        if ln == "All workers go back to each player's reserve":
            for ps in players.values():
                ps["_workers_avail"] = ps["_workers_total"]
                ps["_assoc_zones"] = {"rep": 0, "pz": 0, "uni": 0, "proj": 0}
            continue

        if ln == "End of the break":
            in_break = False
            for pname, inc in current_break_income.items():
                get_p(pname)["break_incomes"].append(
                    {
                        "break": current_break,
                        "move": current_move,
                        "triggered_by": current_break_trigger,
                        "income": dict(inc),
                        "total_money": sum(v for k, v in inc.items() if k.endswith("_money")),
                    }
                )
            for pname, ps in players.items():
                sc = ps["_run_appeal"] + score_from_cp(ps["_run_cp"])
                ps["break_snapshots"].append(
                    {
                        "break": current_break,
                        "move": current_move,
                        "pre_break_money": ps.get("_pre_break_money", ps["_run_money"]),
                        "money": ps["_run_money"],
                        "rep": ps["_run_rep"],
                        "x": ps["_run_x"],
                        "workers_total": ps["_workers_total"],
                        "appeal": ps["_run_appeal"],
                        "cp": ps["_run_cp"],
                        "score": sc,
                        "approx_res": ps["_has_opaque_trade"],
                    }
                )
            breaks_timeline.append(
                {
                    "break": current_break,
                    "end_move": current_move,
                    "time": current_time,
                    "triggered_by": current_break_trigger,
                }
            )
            current_break_trigger = None
            current_break += 1
            continue

        # Display replenishment
        m_disp = re.match(r"^The display is replenished with (.+)$", ln)
        if m_disp:
            caused_by = None
            if not in_break and last_display_actor is not None and current_move <= last_display_actor[1] + 10:
                caused_by = last_display_actor[0]
            display_events.append(
                {
                    "move": current_move,
                    "break": current_break,
                    "cards": split_card_list(m_disp.group(1)),
                    "caused_by": caused_by,
                }
            )
            last_display_actor = None
            continue

        # POV "You ..." lines (always paired with the next player line in BGA logs)
        m_you_draw_score = re.match(r"^You draw (.+) from the deck \(scoring cards\)$", ln)
        if m_you_draw_score:
            sc_cards = split_card_list(m_you_draw_score.group(1))
            pending_you_draws.append({"type": "scoring", "cards": sc_cards, "move": current_move})
            if len(sc_cards) == 2 and (initial_draw_move is None or current_move == initial_draw_move):
                initial_draw_move = current_move
                initial_scoring_pools.append(sc_cards)
            continue

        m_you_draw = re.match(r"^You draw (.+) from the deck$", ln)
        if m_you_draw:
            d_cards = split_card_list(m_you_draw.group(1))
            pending_you_draws.append({"type": "deck", "cards": d_cards, "move": current_move})
            if len(d_cards) == 8 and (initial_draw_move is None or current_move == initial_draw_move):
                initial_draw_move = current_move
                initial_draw_pools.append(d_cards)
            continue

        m_you_sell = re.match(r"^You sell (.+?) cards? for \d+ money$", ln)
        if m_you_sell:
            pending_you_evidence.append({"move": current_move, "cards": split_card_list(m_you_sell.group(1))})
            continue

        m_you_pouch = re.match(r"^You pouch (.+?) cards? for \d+ appeal$", ln)
        if m_you_pouch:
            pending_you_evidence.append({"move": current_move, "cards": split_card_list(m_you_pouch.group(1))})
            continue

        m_you_map11_store = re.match(r"^You store (.+?) from your hand \(Map 11 Effect\)$", ln, re.I)
        if m_you_map11_store:
            cname = m_you_map11_store.group(1).strip()
            pending_you_map11_store.append({"move": current_move, "card": cname})
            pending_you_evidence.append({"move": current_move, "cards": [cname]})
            continue

        m_you_map11_take = re.match(r"^You takes? (.+?) back into your hand \(Map 11 Effect\)$", ln, re.I)
        if m_you_map11_take:
            pending_you_map11_take.append({"move": current_move, "card": m_you_map11_take.group(1).strip()})
            continue

        m_you_adapt_draw = re.match(r"^You draw (.+) for adapt effect$", ln)
        if m_you_adapt_draw:
            pending_you_draws.append({"type": "adapt_scoring", "cards": split_card_list(m_you_adapt_draw.group(1)), "move": current_move})
            continue

        m_you_disc_score = re.match(r"^You discard (.+) \(scoring card\)$", ln)
        if m_you_disc_score:
            pending_you_discards.append({"type": "scoring_10cp", "cards": split_card_list(m_you_disc_score.group(1)), "move": current_move})
            continue

        m_you_adapt_disc = re.match(r"^You discard (.+) for adapt effect$", ln)
        if m_you_adapt_disc:
            pending_you_discards.append({"type": "adapt_scoring", "cards": split_card_list(m_you_adapt_disc.group(1)), "move": current_move})
            continue

        m_you_map_t_disc = re.match(r"^You discard (.+?) for (Map T\d+) effect$", ln, re.I)
        if m_you_map_t_disc:
            map_tag = "Map " + m_you_map_t_disc.group(2).split()[-1].upper()
            observed_tournament_map = observed_tournament_map or map_tag
            pending_you_discards.append(
                {
                    "type": "map_t_disc",
                    "cards": split_card_list(m_you_map_t_disc.group(1)),
                    "map_tag": map_tag,
                    "move": current_move,
                }
            )
            continue

        m_you_disc = re.match(r"^You discard (.+)$", ln)
        if m_you_disc:
            disc_cards = split_card_list(m_you_disc.group(1))
            pending_you_discards.append({"type": "cards", "cards": disc_cards, "move": current_move})
            if len(disc_cards) == 4 and (initial_discard_move is None or current_move == initial_discard_move):
                if initial_draw_move is not None and current_move <= initial_draw_move + 5:
                    initial_discard_move = current_move
                    initial_discard_pools.append(disc_cards)
            continue

        # Map selection
        m_map = re.match(r"^(.+?) will play (Map .+)$", ln)
        if m_map:
            p = get_p(m_map.group(1))
            p["map"] = m_map.group(2).strip()
            continue

        # Action cards setup
        m_ac_setup = re.match(r"^(.+?) will play with action cards:\s*(.+)$", ln)
        if m_ac_setup:
            p = get_p(m_ac_setup.group(1))
            p["action_cards_setup"] = m_ac_setup.group(2).strip()
            continue

        # Initial hand / deck draw (match with pending POV on same move; multi-player gamereview logs all players)
        m_draw_n = re.match(r"^(.+?) draws (\d+) card\(s\) from the deck$", ln)
        if m_draw_n:
            pname, cnt = m_draw_n.group(1), int(m_draw_n.group(2))
            p = get_p(pname)
            ev = pop_matching_you(
                pending_you_draws,
                ("deck",),
                pname,
                allow_multi_player=(cnt == 8 and not p["initial_hand_drawn"]),
            )
            if ev and cnt == 8 and not p["initial_hand_drawn"]:
                p["initial_hand_drawn"] = ev["cards"]
            elif p["_current_action"] == "Cards":
                p["cards_blind_draws"] += cnt
            elif p["_current_action"] == "Build" and p["_last_building_idx"] is not None:
                p["buildings"][p["_last_building_idx"]]["bonuses"].append(f"抽牌 ×{cnt} (Draw)")
            continue

        # Map 8 Hollywood Hills sponsor draw
        m_map8 = re.match(r"^(.+?) draws (.+?) sponsor card\(s\) from the deck \(Map 8 effect\)$", ln, re.I)
        if m_map8:
            pname, cname = m_map8.group(1), m_map8.group(2).strip()
            p = get_p(pname)
            if p["map"] is None:
                p["map"] = "Map 8a"
            if cname.isdigit():
                label = f"Map 8 免费抽赞助 ×{cname}"
            else:
                cmeta = db.lookup(cname)
                label = f"Map 8 免费抽赞助: {cmeta['name_zh']} ({cname})" if cmeta else f"Map 8 免费抽赞助: {cname}"
            p["map_effects"].append({"move": current_move, "break": current_break, "effect": label})
            if p["_last_building_idx"] is not None:
                p["buildings"][p["_last_building_idx"]]["bonuses"].append(label)
            continue

        # Map 14 card draw effect
        m_map14 = re.match(r"^(.+?) draws \d+ cards?:\s*(.+?) \(Map 14 effect\)$", ln, re.I)
        if m_map14:
            pname, cname = m_map14.group(1), m_map14.group(2).strip()
            p = get_p(pname)
            if p["map"] is None:
                p["map"] = "Map 14"
            cmeta = db.lookup(cname)
            label = f"Map 14 免费抽牌: {cmeta['name_zh']} ({cname})" if cmeta else f"Map 14 免费抽牌: {cname}"
            p["map_effects"].append({"move": current_move, "break": current_break, "effect": label})
            if p["_last_building_idx"] is not None:
                p["buildings"][p["_last_building_idx"]]["bonuses"].append(label)
            continue

        # Map 11 Cave store / retrieve card
        m_map11 = re.match(r"^(.+?) stores (\d+) cards? from their hand \(Map 11 Effect\)$", ln, re.I)
        if m_map11:
            pname, cnt = m_map11.group(1), int(m_map11.group(2))
            p = get_p(pname)
            if p["map"] is None:
                p["map"] = "Map 11"
            while pending_you_map11_store and pending_you_map11_store[0]["move"] < current_move:
                pending_you_map11_store.pop(0)
            stored_card = None
            if pending_you_map11_store and pending_you_map11_store[0]["move"] == current_move:
                if pov_player is None or pname == pov_player:
                    stored_card = pending_you_map11_store.pop(0)["card"]
                    p["_card_evidence"].add(normalize_name(stored_card))
            if stored_card:
                cmeta = db.lookup(stored_card)
                clabel = f"{cmeta['name_zh']} ({stored_card})" if cmeta else stored_card
                label = f"Map 11 存牌: {clabel} (+{2 * cnt} 钱/休息)"
            else:
                label = f"Map 11 存牌 ×{cnt} (+{2 * cnt} 钱/休息)"
            p["map_effects"].append({"move": current_move, "break": current_break, "effect": label})
            if p["_last_building_idx"] is not None:
                p["buildings"][p["_last_building_idx"]]["bonuses"].append(label)
            continue

        m_map11_take = re.match(r"^(.+?) takes (\d+) stored cards? back into their hand \(Map 11 Effect\)$", ln, re.I)
        if m_map11_take:
            pname, cnt = m_map11_take.group(1), int(m_map11_take.group(2))
            p = get_p(pname)
            if p["map"] is None:
                p["map"] = "Map 11"
            while pending_you_map11_take and pending_you_map11_take[0]["move"] < current_move:
                pending_you_map11_take.pop(0)
            taken_card = None
            if pending_you_map11_take and pending_you_map11_take[0]["move"] == current_move:
                if pov_player is None or pname == pov_player:
                    taken_card = pending_you_map11_take.pop(0)["card"]
            if taken_card:
                cmeta = db.lookup(taken_card)
                clabel = f"{cmeta['name_zh']} ({taken_card})" if cmeta else taken_card
                label = f"Map 11 取回存牌: {clabel}"
            else:
                label = f"Map 11 取回存牌 ×{cnt}"
            p["map_effects"].append({"move": current_move, "break": current_break, "effect": label})
            continue

        m_draw_sc = re.match(r"^(.+?) draws (\d+) scoring cards? from the deck$", ln)
        if m_draw_sc:
            pname = m_draw_sc.group(1)
            p = get_p(pname)
            ev = pop_matching_you(
                pending_you_draws,
                ("scoring",),
                pname,
                allow_multi_player=(not p["scoring_cards_drawn"]),
            )
            if ev:
                p["scoring_cards_drawn"].extend(ev["cards"])
            continue

        m_draw_adapt = re.match(r"^(.+?) draws (\d+) scoring card\(s\) for adapt effect$", ln)
        if m_draw_adapt:
            pname = m_draw_adapt.group(1)
            p = get_p(pname)
            ev = pop_matching_you(pending_you_draws, ("adapt_scoring",), pname)
            if ev:
                p["scoring_cards_drawn"].extend(ev["cards"])
            continue

        # Initial discard (match by subset intersection with player's drawn hand if multiple players discarded)
        m_init_disc = re.match(r"^(.+?) discards (\d+) cards? \(initial selection\)$", ln)
        if m_init_disc:
            pname = m_init_disc.group(1)
            p = get_p(pname)
            ev = pop_matching_you(
                pending_you_discards,
                ("cards",),
                pname,
                allow_multi_player=True,
                drawn_cards=p["initial_hand_drawn"] or None,
            )
            if ev:
                p["initial_hand_discarded"] = ev["cards"]
                if p["initial_hand_drawn"]:
                    disc_set = set(ev["cards"])
                    p["initial_hand_kept"] = [c for c in p["initial_hand_drawn"] if c not in disc_set]
            continue

        # Break discard
        m_brk_disc = re.match(r"^(.+?) discards (\d+) cards? during break$", ln)
        if m_brk_disc:
            pname = m_brk_disc.group(1)
            p = get_p(pname)
            ev = pop_matching_you(pending_you_discards, ("cards",), pname)
            cards = ev["cards"] if ev else []
            p["break_discards"].append({"move": current_move, "break": current_break, "count": int(m_brk_disc.group(2)), "cards": cards})
            continue

        # Tournament map discard effect (e.g. Map T1)
        m_map_t_disc = re.match(r"^(.+?) discards (\d+) cards? for (Map T\d+) effect$", ln, re.I)
        if m_map_t_disc:
            pname = m_map_t_disc.group(1)
            map_tag = "Map " + m_map_t_disc.group(3).split()[-1].upper()
            observed_tournament_map = observed_tournament_map or map_tag
            p = get_p(pname)
            if p["map"] is None:
                p["map"] = map_tag
            ev = pop_matching_you(pending_you_discards, ("map_t_disc",), pname)
            cards = ev["cards"] if ev else []
            p["map_effects"].append(
                {"move": current_move, "break": current_break, "effect": f"{map_tag} 弃牌触发特效", "cards": cards}
            )
            continue

        # Scoring card discard
        m_sc_disc = re.match(r"^(.+?) discards (\d+) scoring card(?:\(s\) for adapt effect)?$", ln)
        if m_sc_disc:
            pname = m_sc_disc.group(1)
            p = get_p(pname)
            ev = pop_matching_you(
                pending_you_discards,
                ("scoring_10cp", "adapt_scoring"),
                pname,
                allow_multi_player=True,
                drawn_cards=p["scoring_cards_drawn"] or None,
            )
            if ev:
                p["scoring_cards_discarded"].extend(ev["cards"])
            continue

        # Choose action card (tracks multiplier repeats vs distinct turns)
        m_act = re.match(r"^(.+?) chooses action card (Animals|Association|Build|Cards|Sponsors)(I{1,2}) with strength (\d+)$", ln)
        if m_act:
            pname, ac, lvl, strength = m_act.group(1), m_act.group(2), m_act.group(3), int(m_act.group(4))
            p = get_p(pname)
            p["action_counts"][ac] += 1
            p["action_strength_sum"][ac] += strength
            p["_current_action"] = ac
            p["_last_building_idx"] = None
            if strength <= 2:
                p["low_strength_actions"] += 1
            entry: dict[str, Any] = {
                "move": current_move,
                "break": current_break,
                "action": ac,
                "level": lvl,
                "strength": strength,
                "x_spent": p["_pending_x_spent"],
                "workers_avail_before": p["_workers_avail"],
                "workers_total_before": p["_workers_total"],
                "details": [],
                "donated": False,
            }
            p["_pending_x_spent"] = 0
            if not p["_turn_has_chosen"]:
                p["total_actions"] += 1
                p["actions_by_break"][current_break] += 1
                p["_turn_has_chosen"] = True
            else:
                stamp_last_action(p)
                entry["multiplier_repeat"] = True
            p["action_log"].append(entry)
            continue

        # Clever / Boost rotation effects
        m_clever = re.match(r"^(.+?) places (Animals|Association|Build|Cards|Sponsors) at position 1 \(Clever effect\)$", ln)
        if m_clever:
            get_p(m_clever.group(1))["clever_uses"] += 1
            continue

        m_boost = re.match(r"^(.+?) places (Animals|Association|Build|Cards|Sponsors) at position 5 \(Boost effect\)$", ln)
        if m_boost:
            get_p(m_boost.group(1))["boost_uses"] += 1
            continue

        # Multiplier token usage
        m_mult = re.match(r"^(.+?) uses a multiplier token$", ln)
        if m_mult:
            get_p(m_mult.group(1))["multiplier_uses"] += 1
            continue

        # Track reward granting a multiplier token (e.g., 8 CP)
        m_get_mult = re.match(r"^(.+?) gets 1 x Multiplier\b", ln, re.I)
        if m_get_mult:
            get_p(m_get_mult.group(1))["_pending_track_mult_move"] = current_move
            continue

        # Placing a multiplier token onto an action card
        m_add_mult = re.match(
            r"^(.+?) adds a multiplier token on action card (Animals|Association|Build|Cards|Sponsors)(I{1,2})$",
            ln,
        )
        if m_add_mult:
            pname, ac, lvl = m_add_mult.group(1), m_add_mult.group(2), m_add_mult.group(3)
            p = get_p(pname)
            short_ac = format_action_card_bilingual(ac).split(" (")[0]
            add_action_detail(p, f"贴乘数→{short_ac}{lvl}")
            tm = p.get("_pending_track_mult_move")
            from_track = tm is not None and 0 <= current_move - tm <= 5
            if from_track:
                p["_pending_track_mult_move"] = None
            from_animal = False
            if not from_track:
                pending_am = p["_pending_animal_mults"]
                for i in range(len(pending_am) - 1, -1, -1):
                    am_mv, am_ac = pending_am[i]
                    if am_ac == ac and 0 <= current_move - am_mv <= 12:
                        from_animal = True
                        pending_am.pop(i)
                        break
            if not from_track and not from_animal and p["_last_building_idx"] is not None:
                b_last = p["buildings"][p["_last_building_idx"]]
                if 0 <= current_move - b_last["move"] <= 4:
                    b_last["bonuses"].append(
                        f"乘数标记→{format_action_card_bilingual(ac)} {lvl} (placement bonus)"
                    )
            continue

        # Finishing action (detects X-Actions where no "chooses action card" occurred)
        m_fin = re.match(r"^(.+?) places action card (Animals|Association|Build|Cards|Sponsors) at position 1 \(finishing action\)$", ln)
        if m_fin:
            pname, ac = m_fin.group(1), m_fin.group(2)
            p = get_p(pname)
            if not p["_turn_has_chosen"]:
                p["x_actions"] += 1
                p["total_actions"] += 1
                p["actions_by_break"][current_break] += 1
                x_details = ["X行动 (+1 X标记)"]
                if ac == "Association" and p["_workers_avail"] == 0:
                    x_details = [f"X行动 (+1 X标记, 无可用工人 0/{p['_workers_total']})"]
                p["action_log"].append(
                    {
                        "move": current_move,
                        "break": current_break,
                        "action": "X-Action",
                        "card": ac,
                        "level": None,
                        "strength": 0,
                        "x_spent": 0,
                        "workers_avail_before": p["_workers_avail"],
                        "workers_total_before": p["_workers_total"],
                        "details": x_details,
                        "donated": False,
                    }
                )
                if ac == "Association":
                    p["association_timeline"].append(
                        {
                            "break": current_break,
                            "move": current_move,
                            "kind": "X-Action",
                            "level": None,
                            "strength": 0,
                            "workers_before": p["_workers_avail"],
                            "workers_after": p["_workers_avail"],
                            "workers_total": p["_workers_total"],
                            "details": ["协会换X(无可用工人)" if p["_workers_avail"] == 0 else "协会换X"],
                            "donated": False,
                        }
                    )
            stamp_last_action(p)
            p["_pending_x_spent"] = 0
            p["_turn_has_chosen"] = False
            p["_current_action"] = None
            p["_last_building_idx"] = None
            continue

        # Upgrade action card
        m_upg = re.match(r"^(.+?) upgrades (Animals|Association|Build|Cards|Sponsors)II$", ln)
        if m_upg:
            pname, ac = m_upg.group(1), m_upg.group(2)
            p_u = get_p(pname)
            p_u["upgrades"].append({"move": current_move, "break": current_break, "card": ac})
            if ac == "Cards":
                p_u["_cards_upgraded"] = True
            continue

        # Play / buy animal (including special placements such as "using Flocking ability")
        m_ani = re.match(r"^(.+?) (plays|buys) (.+?)(?: from display)? for (\d+) and places it (?:in|using) (.+)$", ln)
        if m_ani:
            pname, verb, card_name, cost_s, enc = m_ani.group(1), m_ani.group(2), m_ani.group(3), m_ani.group(4), m_ani.group(5)
            cost = int(cost_s)
            p = get_p(pname)
            cmeta = db.lookup(card_name)
            p["animals_played"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "card": card_name,
                    "name_zh": cmeta["name_zh"] if cmeta else card_name,
                    "from_display": verb == "buys" or "from display" in ln,
                    "cost_paid": cost,
                    "base_price": cmeta.get("price") if cmeta else None,
                    "size": cmeta.get("size") if cmeta else None,
                    "rock": cmeta.get("rock", 0) if cmeta else 0,
                    "water": cmeta.get("water", 0) if cmeta else 0,
                    "special_enclosures": cmeta.get("special_enclosures", []) if cmeta else [],
                    "requirements": cmeta.get("requirements", []) if cmeta else [],
                    "effect": format_card_effect(cmeta) if cmeta else "-",
                    "enclosure": enc,
                    "tags": cmeta.get("tags", []) if cmeta else [],
                    "abilities": cmeta.get("abilities", []) if cmeta else [],
                }
            )
            p["money_spent_by_category"]["animals"] += cost
            p["_run_money"] -= cost
            p["_card_evidence"].add(normalize_name(card_name))
            if cmeta:
                _mult_map = {
                    "MULTIPLIER_ASSOCIATION": "Association",
                    "MULTIPLIER_BUILDING": "Build",
                    "MULTIPLIER_CARD": "Cards",
                    "MULTIPLIER_SPONSORS": "Sponsors",
                }
                for ab in cmeta.get("abilities", []):
                    if ab in _mult_map:
                        p["_pending_animal_mults"].append((current_move, _mult_map[ab]))
            add_action_detail(p, f"动物: {cmeta['name_zh'] if cmeta else card_name}(-{cost}$)")
            if verb == "buys" or "from display" in ln:
                last_display_actor = (pname, current_move, current_break)
            continue

        # Release animal into the wild
        m_rel = re.match(
            r"^(.+?) releases (.+?) into the wild(?: and loses (\d+) appeal)?(?: and frees (.+))?$",
            ln,
            re.I,
        )
        if m_rel:
            pname, card_name = m_rel.group(1), m_rel.group(2).strip()
            appeal_lost = int(m_rel.group(3)) if m_rel.group(3) else 0
            freed_enc = m_rel.group(4).strip() if m_rel.group(4) else None
            cmeta = db.lookup(card_name)
            p = get_p(pname)
            p["animals_released"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "card": card_name,
                    "name_zh": cmeta["name_zh"] if cmeta else card_name,
                    "appeal_lost": appeal_lost,
                    "freed_enclosure": freed_enc,
                }
            )
            add_action_detail(p, f"放生: {cmeta['name_zh'] if cmeta else card_name}(-{appeal_lost}魅)")
            if appeal_lost:
                p["_run_appeal"] -= appeal_lost
                record_crossing_if_near(pname, f"-{appeal_lost} 魅力 (放生 {card_name})")
            continue

        # Buy sponsor from display (without "and places it in" or "conservation project")
        m_buy_spon = re.match(r"^(.+?) buys (.+?) from display", ln)
        if m_buy_spon and "places it" not in ln and "conservation project" not in ln.lower():
            pname, card_name = m_buy_spon.group(1), m_buy_spon.group(2).strip()
            p = get_p(pname)
            cmeta = db.lookup(card_name)
            p["sponsors_played"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "card_id": cmeta.get("id") if cmeta else None,
                    "card": card_name,
                    "name_zh": cmeta["name_zh"] if cmeta else card_name,
                    "strength": cmeta.get("strength") if cmeta else None,
                    "rock": cmeta.get("rock", 0) if cmeta else 0,
                    "water": cmeta.get("water", 0) if cmeta else 0,
                    "requirements": cmeta.get("requirements", []) if cmeta else [],
                    "effect": format_card_effect(cmeta) if cmeta else "-",
                    "tags": cmeta.get("tags", []) if cmeta else [],
                    "from_display": True,
                }
            )
            add_action_detail(p, f"赞助: {cmeta['name_zh'] if cmeta else card_name}")
            last_display_actor = (pname, current_move, current_break)
            continue

        # Coffee token / break trigger
        m_coffee = re.match(r"^(.+?) moves the coffee token", ln, re.I)
        if m_coffee:
            get_p(m_coffee.group(1))["break_triggers"] += 1
            if "reaches the last space" in ln.lower():
                current_break_trigger = m_coffee.group(1)
            continue

        m_adv_break = re.match(r"^(.+?) advances break token of (\d+) space\(s\)", ln, re.I)
        if m_adv_break:
            pname = m_adv_break.group(1)
            p = get_p(pname)
            p["break_triggers"] += 1
            if "reaches the last space of the break track" in ln.lower():
                current_break_trigger = pname
            if p["_current_action"] == "Sponsors":
                add_action_detail(p, f"推休+{m_adv_break.group(2)}格")
            continue

        # Play sponsor (guard against non-sponsor 'plays ...' sentences)
        m_spon = re.match(r"^(.+?) plays (.+)$", ln)
        if (
            m_spon
            and "new conservation project" not in ln.lower()
            and "places it" not in ln
            and "will play" not in ln
        ):
            pname, card_name = m_spon.group(1), m_spon.group(2).strip()
            p = get_p(pname)
            cmeta = db.lookup(card_name)
            p["_card_evidence"].add(normalize_name(card_name))
            if cmeta and cmeta.get("category") == "animal":
                p["animals_played"].append(
                    {
                        "move": current_move,
                        "break": current_break,
                        "card": card_name,
                        "name_zh": cmeta["name_zh"],
                        "from_display": False,
                        "cost_paid": 0,
                        "base_price": cmeta.get("price"),
                        "size": cmeta.get("size"),
                        "rock": cmeta.get("rock", 0),
                        "water": cmeta.get("water", 0),
                        "special_enclosures": cmeta.get("special_enclosures", []),
                        "requirements": cmeta.get("requirements", []),
                        "effect": format_card_effect(cmeta),
                        "enclosure": "special/free",
                        "tags": cmeta.get("tags", []),
                        "abilities": cmeta.get("abilities", []),
                    }
                )
                _mult_map = {
                    "MULTIPLIER_ASSOCIATION": "Association",
                    "MULTIPLIER_BUILDING": "Build",
                    "MULTIPLIER_CARD": "Cards",
                    "MULTIPLIER_SPONSORS": "Sponsors",
                }
                for ab in cmeta.get("abilities", []):
                    if ab in _mult_map:
                        p["_pending_animal_mults"].append((current_move, _mult_map[ab]))
            elif cmeta is None or cmeta.get("category") == "sponsor":
                p["sponsors_played"].append(
                    {
                        "move": current_move,
                        "break": current_break,
                        "card_id": cmeta.get("id") if cmeta else None,
                        "card": card_name,
                        "name_zh": cmeta["name_zh"] if cmeta else card_name,
                        "strength": cmeta.get("strength") if cmeta else None,
                        "rock": cmeta.get("rock", 0) if cmeta else 0,
                        "water": cmeta.get("water", 0) if cmeta else 0,
                        "requirements": cmeta.get("requirements", []) if cmeta else [],
                        "effect": format_card_effect(cmeta) if cmeta else "-",
                        "tags": cmeta.get("tags", []) if cmeta else [],
                    }
                )
                add_action_detail(p, f"赞助: {cmeta['name_zh'] if cmeta else card_name}")
            continue

        # Pay money for buying sponsor card, display project, or Cards variant effect
        m_pay_spon = re.match(
            r"^(.+?) pays (\d+) money for (buying sponsor card|playing sponsor from reputation range|supporting conservation project from reputation range|Cards\d+ effect)$",
            ln,
        )
        if m_pay_spon:
            p = get_p(m_pay_spon.group(1))
            amt = int(m_pay_spon.group(2))
            reason = m_pay_spon.group(3)
            if "project" in reason:
                p["money_spent_by_category"]["project_display"] += amt
            elif reason.startswith("Cards"):
                p["money_spent_by_category"]["cards_variant"] += amt
            else:
                p["money_spent_by_category"]["sponsor_buy"] += amt
            p["_run_money"] -= amt
            continue

        # Animals 3 ability: pay 2 money to gain 1 appeal (BGA strips icons from log text)
        m_ani3 = re.match(r"^(.+?) pays to gain \(Animals3 ability\)$", ln)
        if m_ani3:
            p = get_p(m_ani3.group(1))
            p["_run_money"] -= 2
            p["money_spent_by_category"]["animals3_appeal"] += 2
            p["_run_appeal"] += 1
            p["appeal_sources"]["Animals3 ability"] += 1
            record_crossing_if_near(m_ani3.group(1), "+1 魅力 (Animals3 ability)")
            continue

        # Mark bonus money (Marine Worlds Mark ability)
        m_mark_money = re.match(r"^(.+?) gains (\d+) money for their mark on .+$", ln)
        if m_mark_money:
            p = get_p(m_mark_money.group(1))
            amt = int(m_mark_money.group(2))
            p["money_gained_by_source"]["mark"] += amt
            p["_run_money"] += amt
            continue

        # Cut Down empty standard enclosure (gains 2 * size money and removes enclosure)
        m_cutdown = re.match(
            r"^(.+?) removes a size-(\d+) empty standard enclosure and gains (\d+) money \(Cut Down effect\)$",
            ln,
            re.I,
        )
        if m_cutdown:
            p = get_p(m_cutdown.group(1))
            sz, amt = int(m_cutdown.group(2)), int(m_cutdown.group(3))
            p["money_gained_by_source"]["Cut Down"] += amt
            p["_run_money"] += amt
            p["enclosure_removals"].append({"move": current_move, "break": current_break, "size": sz})
            continue

        # Move animal into Large Bird Aviary / Reptile House freeing a standard enclosure
        m_move_enc = re.match(
            r"^(.+?) moves .+? into (?:the\s+)+(?:Large Bird Aviary|Reptile House) and frees? a size-(\d+) enclosure$",
            ln,
            re.I,
        )
        if m_move_enc:
            p = get_p(m_move_enc.group(1))
            p["enclosure_moves"].append({"move": current_move, "break": current_break, "freed_size": int(m_move_enc.group(2))})
            continue

        # Marine Worlds Trade effect (BGA strips resource icons; mark running Cash/X/Rep approximate)
        m_trade = re.match(r"^(.+?) trades .*?\(Trade effect\)$", ln)
        if m_trade:
            p = get_p(m_trade.group(1))
            p["_has_opaque_trade"] = True
            add_action_detail(p, "交易(Trade)")
            continue

        # X-token / Reputation cap notices
        m_xcap = re.match(r"^(.+?) cannot have more than 5 x-tokens$", ln, re.I)
        if m_xcap:
            get_p(m_xcap.group(1))["_run_x"] = 5
            continue

        m_repcap = re.match(r"^(.+?) cannot exceed 9 reputation$", ln, re.I)
        if m_repcap:
            get_p(m_repcap.group(1))["_run_rep"] = 9
            continue

        # Direct money transfer between players (e.g. Pilfering / Shark Attack / donation compensation)
        m_give = re.match(r"^(.+?) gives (\d+) money to (.+?)(?:\s+for .+)?$", ln)
        if m_give and m_give.group(1) in players and m_give.group(3).strip() in players:
            amt = int(m_give.group(2))
            players[m_give.group(1)]["_run_money"] -= amt
            players[m_give.group(3).strip()]["_run_money"] += amt
            continue

        # Snap card
        m_snap = re.match(r"^(.+?) snaps (.+?) from the display$", ln)
        if m_snap:
            pname, card_name = m_snap.group(1), m_snap.group(2).strip()
            cmeta = db.lookup(card_name)
            p = get_p(pname)
            p["snaps"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "card": card_name,
                    "name_zh": cmeta["name_zh"] if cmeta else card_name,
                    "category": cmeta["category"] if cmeta else "unknown",
                }
            )
            add_action_detail(p, f"抢牌: {cmeta['name_zh'] if cmeta else card_name}")
            last_display_actor = (pname, current_move, current_break)
            continue

        # Conservation project supported
        m_proj = re.match(r"^(.+?) supports a conservation project on the (.+?) slot\s*:\s*(.+)$", ln)
        if m_proj:
            pname, slot, proj_name = m_proj.group(1), m_proj.group(2).strip(), m_proj.group(3).strip()
            cmeta = db.lookup(proj_name)
            p = get_p(pname)
            p["projects_supported"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "slot": slot,
                    "project": proj_name,
                    "name_zh": cmeta["name_zh"] if cmeta else proj_name,
                    "source": "场上已有 (Board)",
                }
            )
            if p["_current_action"] == "Association":
                spend_assoc_worker(p, "proj")
            add_action_detail(p, f"项目: {cmeta['name_zh'] if cmeta else proj_name}({slot})")
            continue

        # Conservation project newly played from hand or bought from display
        m_proj_hand = re.match(r"^(.+?) plays a new conservation project(?:\s*:\s*(.+))?$", ln)
        if m_proj_hand:
            pname = m_proj_hand.group(1)
            proj_name = (m_proj_hand.group(2) or "").strip()
            p = get_p(pname)
            for pr in reversed(p["projects_supported"]):
                if 0 <= current_move - pr["move"] <= 3:
                    if not proj_name or normalize_name(pr["project"]) == normalize_name(proj_name):
                        pr["source"] = "手牌新打 (From Hand)"
                        break
            if p["_turn_has_chosen"] and p["action_log"]:
                details = p["action_log"][-1].setdefault("details", [])
                for idx in range(len(details) - 1, -1, -1):
                    if details[idx].startswith("项目:") and "[手牌]" not in details[idx] and "[展示区]" not in details[idx]:
                        details[idx] += "[手牌]"
                        break
            continue

        m_proj_disp = re.match(r"^(.+?) buys a new conservation project from display(?:\s*:\s*(.+))?$", ln)
        if m_proj_disp:
            pname = m_proj_disp.group(1)
            proj_name = (m_proj_disp.group(2) or "").strip()
            p = get_p(pname)
            for pr in reversed(p["projects_supported"]):
                if 0 <= current_move - pr["move"] <= 3:
                    if not proj_name or normalize_name(pr["project"]) == normalize_name(proj_name):
                        pr["source"] = "展示区直买 (From Display)"
                        break
            if p["_turn_has_chosen"] and p["action_log"]:
                details = p["action_log"][-1].setdefault("details", [])
                for idx in range(len(details) - 1, -1, -1):
                    if details[idx].startswith("项目:") and "[手牌]" not in details[idx] and "[展示区]" not in details[idx]:
                        details[idx] += "[展示区]"
                        break
            last_display_actor = (pname, current_move, current_break)
            continue

        # Free Partner Zoo / University bonus tokens (do not spend an Association worker)
        m_free_pz = re.match(r"^(.+?) gets 1 x Partner-Zoo\b", ln, re.I)
        if m_free_pz:
            get_p(m_free_pz.group(1))["_pending_free_pz_move"] = current_move
            continue

        m_free_uni = re.match(r"^(.+?) gets 1 x Fac\b", ln, re.I)
        if m_free_uni:
            get_p(m_free_uni.group(1))["_pending_free_uni_move"] = current_move
            continue

        # Extra Shift recalling Association worker(s) to notepad
        m_extra_shift = re.match(
            r"^(.+?) takes (\d+) worker\(s\) back from the (conservation project|university|partner zoo|reputation) zone to their notepad",
            ln,
            re.I,
        )
        if m_extra_shift:
            p = get_p(m_extra_shift.group(1))
            n_back = int(m_extra_shift.group(2))
            z_map = {"conservation project": "proj", "university": "uni", "partner zoo": "pz", "reputation": "rep"}
            zk = z_map[m_extra_shift.group(3).lower()]
            p["_workers_avail"] = min(p["_workers_total"], p["_workers_avail"] + n_back)
            p["_assoc_zones"][zk] = max(0, p["_assoc_zones"][zk] - n_back)
            add_action_detail(p, f"加班返工+{n_back}")
            continue

        # Association 2 extra worker sent to boost task strength
        m_assoc2_boost = re.match(r"^(.+?) uses Association2 effect to reduce the strength of the task", ln, re.I)
        if m_assoc2_boost:
            p = get_p(m_assoc2_boost.group(1))
            p["_workers_avail"] = max(0, p["_workers_avail"] - 1)
            add_action_detail(p, "多派1工提强")
            continue

        # Partner zoo / University / Worker
        m_pz = re.match(r"^(.+?) takes a new Partner zoo$", ln, re.I)
        if m_pz:
            p = get_p(m_pz.group(1))
            p["partner_zoos"] += 1
            fpz = p.get("_pending_free_pz_move")
            if fpz is not None and 0 <= current_move - fpz <= 3:
                p["_pending_free_pz_move"] = None
            elif p["_current_action"] == "Association":
                spend_assoc_worker(p, "pz")
            add_action_detail(p, "合作园")
            continue

        m_uni = re.match(r"^(.+?) takes a new university$", ln, re.I)
        if m_uni:
            p = get_p(m_uni.group(1))
            p["universities"] += 1
            funi = p.get("_pending_free_uni_move")
            if funi is not None and 0 <= current_move - funi <= 3:
                p["_pending_free_uni_move"] = None
            elif p["_current_action"] == "Association":
                spend_assoc_worker(p, "uni")
            add_action_detail(p, "大学")
            continue

        m_wrk = re.match(r"^(.+?) (?:gains a new Association worker|hires a new worker \(Association\d+ effect\))$", ln, re.I)
        if m_wrk:
            p = get_p(m_wrk.group(1))
            p["workers_gained"] += 1
            p["_workers_total"] += 1
            p["_workers_avail"] += 1
            if "hires a new worker" in ln.lower():
                add_action_detail(p, "雇新工人")
            continue

        # Take in reputation range from display
        m_take_disp = re.match(r"^(.+?) takes (.+?) in reputation range from the display$", ln)
        if m_take_disp:
            pname, card_name = m_take_disp.group(1), m_take_disp.group(2).strip()
            cmeta = db.lookup(card_name)
            p = get_p(pname)
            p["display_takes"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "card": card_name,
                    "name_zh": cmeta["name_zh"] if cmeta else card_name,
                }
            )
            add_action_detail(p, f"拿牌: {cmeta['name_zh'] if cmeta else card_name}")
            if p["_current_action"] == "Build" and p["_last_building_idx"] is not None:
                lbl = f"拿展示区牌: {cmeta['name_zh']} ({card_name})" if cmeta else f"拿展示区牌: {card_name}"
                p["buildings"][p["_last_building_idx"]]["bonuses"].append(lbl)
            last_display_actor = (pname, current_move, current_break)
            continue

        # Sell cards / Pouch cards / Venom / Extra action
        m_sell = re.match(r"^(.+?) sells (\d+) card\(s\) for (\d+) money$", ln)
        if m_sell:
            pname, cnt, amt = m_sell.group(1), int(m_sell.group(2)), int(m_sell.group(3))
            p = get_p(pname)
            p["money_gained_by_source"]["sell_cards"] += amt
            p["_run_money"] += amt
            if p["map"] is None and cnt == 1 and amt == 3:
                p["map"] = "Map 4a"
            if (
                p["_current_action"] == "Sponsors"
                and p["sponsors_played"]
                and 0 <= current_move - p["sponsors_played"][-1]["move"] <= 6
            ):
                p["sponsors_played"][-1].setdefault("extra_yields", []).append(f"卖牌 +{amt} 钱 (Money)")
            while pending_you_evidence and pending_you_evidence[0]["move"] < current_move:
                pending_you_evidence.pop(0)
            if pending_you_evidence and pending_you_evidence[0]["move"] == current_move:
                for c in pending_you_evidence.pop(0)["cards"]:
                    p["_card_evidence"].add(normalize_name(c))
            continue

        m_pouch = re.match(r"^(.+?) pouches (\d+) card\(s\) for (\d+) appeal$", ln)
        if m_pouch:
            pname, amt = m_pouch.group(1), int(m_pouch.group(3))
            p = get_p(pname)
            p["appeal_sources"]["pouch"] += amt
            p["_run_appeal"] += amt
            record_crossing_if_near(pname, f"+{amt} 魅力 (育儿袋 Pouch)")
            while pending_you_evidence and pending_you_evidence[0]["move"] < current_move:
                pending_you_evidence.pop(0)
            if pending_you_evidence and pending_you_evidence[0]["move"] == current_move:
                for c in pending_you_evidence.pop(0)["cards"]:
                    p["_card_evidence"].add(normalize_name(c))
            continue

        m_venom = re.match(r"^(.+?) pays (\d+) money for Venom$", ln, re.I)
        if m_venom:
            p = get_p(m_venom.group(1))
            amt = int(m_venom.group(2))
            p["money_spent_by_category"]["venom"] += amt
            p["_run_money"] -= amt
            continue

        m_extra = re.match(r"^(.+?) gets an extra action(?:\s*\((.+)\))?$", ln, re.I)
        if m_extra:
            get_p(m_extra.group(1))["extra_actions"] += 1
            continue

        # Donate (paid or free)
        m_don_free = re.match(r"^(.+?) donates for free to get (\d+) conservation$", ln)
        if m_don_free:
            pname, cp = m_don_free.group(1), int(m_don_free.group(2))
            p = get_p(pname)
            p["donations"].append({"move": current_move, "break": current_break, "cost": 0, "cp": cp})
            p["conservation_sources"]["donation"] += cp
            p["_run_cp"] += cp
            add_action_detail(p, "免费捐款")
            if p["_turn_has_chosen"] and p["action_log"]:
                p["action_log"][-1]["donated"] = True
            record_crossing_if_near(pname, f"+{cp} 保育 (免费捐款)")
            continue

        m_don = re.match(r"^(.+?) donates (\d+) money to get (\d+) conservation$", ln)
        if m_don:
            pname, cost, cp = m_don.group(1), int(m_don.group(2)), int(m_don.group(3))
            p = get_p(pname)
            p["donations"].append({"move": current_move, "break": current_break, "cost": cost, "cp": cp})
            p["money_spent_by_category"]["donations"] += cost
            p["_run_money"] -= cost
            p["conservation_sources"]["donation"] += cp
            p["_run_cp"] += cp
            add_action_detail(p, f"捐款(-{cost}$)")
            if p["_turn_has_chosen"] and p["action_log"]:
                p["action_log"][-1]["donated"] = True
            record_crossing_if_near(pname, f"+{cp} 保育 (捐款)")
            continue

        # Conference On Australia: enlarge a standard enclosure by +1 hex (handles BGA double "a a" typo)
        m_enlarge = re.match(r"^(.+?) increases? the size of (?:a\s+)+size-(\d+) enclosure$", ln, re.I)
        if m_enlarge:
            pname, sz = m_enlarge.group(1), int(m_enlarge.group(2))
            p = get_p(pname)
            p["enclosure_expansions"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "from_size": sz,
                    "to_size": sz + 1,
                    "occupied": False,
                }
            )
            p["_last_expansion_idx"] = len(p["enclosure_expansions"]) - 1
            p["buildings"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "what": f"扩建 {sz}→{sz + 1} 格围栏 (Enlarge Size-{sz}→{sz + 1})",
                    "cost": 0,
                    "source": "Conference On Australia",
                    "hexes": 1,
                    "is_expansion": True,
                    "bonuses": [],
                }
            )
            continue

        # Building (paid)
        m_bld = re.match(r"^(.+?) pays (\d+) for building (.+)$", ln)
        if m_bld:
            pname, cost, what = m_bld.group(1), int(m_bld.group(2)), m_bld.group(3).strip()
            p = get_p(pname)
            hexes = STANDARD_BUILDING_HEXES.get(what.lower())
            p["buildings"].append(
                {
                    "move": current_move,
                    "break": current_break,
                    "what": what,
                    "cost": cost,
                    "hexes": hexes,
                    "bonuses": [],
                }
            )
            p["_last_building_idx"] = len(p["buildings"]) - 1
            p["money_spent_by_category"]["build"] += cost
            p["_run_money"] -= cost
            if p["_current_action"] == "Build":
                short_lbl = format_enclosure_bilingual(what).split(" (")[0]
                add_action_detail(p, f"建:{short_lbl}")
            continue

        # Free building
        m_fbld = re.match(r"^(.+?) adds (.+?) (?:for free|\((.+)\))$", ln)
        if m_fbld:
            pname, what, src = m_fbld.group(1), m_fbld.group(2).strip(), (m_fbld.group(3) or "free").strip()
            p = get_p(pname)
            hexes = STANDARD_BUILDING_HEXES.get(what.lower())
            b_entry: dict[str, Any] = {
                "move": current_move,
                "break": current_break,
                "what": what,
                "cost": 0,
                "source": src,
                "hexes": hexes,
                "bonuses": [],
            }
            if "unique building" in what.lower():
                b_entry["is_unique_building"] = True
                resolved_sp: str | None = None
                if src.lower() != "free" and normalize_name(src) in UNIQUE_BUILDING_HEXES:
                    resolved_sp = src
                else:
                    claimed_moves = {b.get("sponsor_move") for b in p["buildings"] if b.get("sponsor_move") is not None}
                    for sp in reversed(p["sponsors_played"]):
                        if sp["move"] in claimed_moves:
                            continue
                        if 0 <= current_move - sp["move"] <= 15 and normalize_name(sp["card"]) in UNIQUE_BUILDING_HEXES:
                            resolved_sp = sp["card"]
                            b_entry["sponsor_move"] = sp["move"]
                            break
                if resolved_sp:
                    b_entry["sponsor_card"] = resolved_sp
                    cmeta = db.lookup(resolved_sp)
                    b_entry["sponsor_name_zh"] = cmeta["name_zh"] if cmeta else resolved_sp
                    b_entry["hexes"] = UNIQUE_BUILDING_HEXES.get(normalize_name(resolved_sp))
            elif what.lower() == "a size-5 enclosure" and src.lower() == "free":
                # BGA logs Marine Worlds 5-hex sponsors Excavation Site & Amazon House as
                # "adds a size-5 enclosure for free" (unlike WAZA Large Animal Program,
                # which genuinely places a real standard size-5 enclosure).
                claimed_moves = {b.get("sponsor_move") for b in p["buildings"] if b.get("sponsor_move") is not None}
                for sp in reversed(p["sponsors_played"]):
                    if sp["move"] in claimed_moves:
                        continue
                    if 0 <= current_move - sp["move"] <= 10 and normalize_name(sp["card"]) in (
                        "excavation site",
                        "amazon house",
                    ):
                        b_entry["sponsor_card"] = sp["card"]
                        b_entry["sponsor_move"] = sp["move"]
                        cmeta = db.lookup(sp["card"])
                        b_entry["sponsor_name_zh"] = cmeta["name_zh"] if cmeta else sp["card"]
                        b_entry["hexes"] = 5
                        b_entry["is_unique_building"] = True
                        break
            p["buildings"].append(b_entry)
            p["_last_building_idx"] = len(p["buildings"]) - 1
            if p["_current_action"] == "Build":
                short_lbl = format_enclosure_bilingual(what).split(" (")[0]
                add_action_detail(p, f"建:{short_lbl}")
            continue

        # X-token spent
        m_xspend = re.match(r"^(.+?) pays (\d+) xtokens? for increasing card strength$", ln)
        if m_xspend:
            p = get_p(m_xspend.group(1))
            amt = int(m_xspend.group(2))
            p["xtokens_spent"] += amt
            p["_run_x"] = max(0, p["_run_x"] - amt)
            p["_pending_x_spent"] += amt
            continue

        # Gains (money, xtoken, appeal, conservation, reputation)
        m_gain = re.match(r"^(.+?) gains (\d+) (money|xtokens?|appeal|conservation|reputation)(?:\s*\((.+)\))?$", ln)
        if m_gain:
            pname, amt, res, src = m_gain.group(1), int(m_gain.group(2)), m_gain.group(3), (m_gain.group(4) or "action").strip()
            p = get_p(pname)
            if p["map"] is None and "map 13 quarter bonus" in src.lower():
                p["map"] = "Map 13"
            if "filling the map" in src.lower():
                p["map_filled"] = True
                p["map_filled_move"] = current_move
                p["map_filled_break"] = current_break
            if (
                res == "appeal"
                and src.lower() == "conference on australia"
                and p["_last_expansion_idx"] is not None
            ):
                exp = p["enclosure_expansions"][p["_last_expansion_idx"]]
                if 0 <= current_move - exp["move"] <= 2:
                    exp["occupied"] = True
                    p["_last_expansion_idx"] = None
            if res == "money":
                p["money_gained_by_source"][src] += amt
                p["_run_money"] += amt
                if src.lower() == "break":
                    p["break_triggers"] += 1
                if in_break:
                    current_break_income[pname][f"{src}_money"] += amt
            elif res.startswith("xtoken"):
                p["xtokens_gained"] += amt
                p["xtokens_sources"][src] += amt
                p["_run_x"] = min(5, p["_run_x"] + amt)
                if in_break:
                    current_break_income[pname][f"{src}_xtoken"] += amt
            elif res == "appeal":
                p["appeal_sources"][src] += amt
                p["_run_appeal"] += amt
                record_crossing_if_near(pname, f"+{amt} 魅力 ({src})")
            elif res == "conservation":
                p["conservation_sources"][src] += amt
                p["_run_cp"] += amt
                p["_card_evidence"].add(normalize_name(src))
                record_crossing_if_near(pname, f"+{amt} 保育 ({src})")
                if in_break:
                    current_break_income[pname][f"{src}_cp"] += amt
            elif res == "reputation":
                p["reputation_sources"][src] += amt
                rep_cap = 15 if p["_cards_upgraded"] else 9
                p["_run_rep"] = min(rep_cap, p["_run_rep"] + amt)
                if src.lower() == "association board" and p["_current_action"] == "Association":
                    spend_assoc_worker(p, "rep")
                    add_action_detail(p, f"声望+{amt}")
            # Attach placement / map quarter / full-map bonuses to the most recent building in this turn
            if p["_last_building_idx"] is not None and not in_break and any(
                k in src.lower() for k in ("placement bonus", "quarter bonus", "map ", "filling the map")
            ):
                res_zh = {"money": "钱", "appeal": "魅力", "conservation": "保育", "reputation": "声望"}.get(
                    res, "X 标记" if res.startswith("xtoken") else res
                )
                p["buildings"][p["_last_building_idx"]]["bonuses"].append(f"+{amt} {res_zh} ({src})")
            continue

        # Final score line: "<player> has 66 and scores 51 for having 25. <player> scores 117."
        m_final = re.match(r"^(.+?) has (-?\d+) and scores (-?\d+) for having (\d+)\.\s*(.+?) scores (-?\d+)\.$", ln)
        if m_final:
            pname = m_final.group(1)
            p = get_p(pname)
            p["appeal_final"] = int(m_final.group(2))
            p["conservation_final"] = int(m_final.group(4))
            p["final_score"] = int(m_final.group(6))
            final_score_lines.append(ln)
            continue

    # Posterior evidence-based multiplayer initial hand & scoring card attribution
    player_names = list(players.keys())
    if len(player_names) >= 2 and len(initial_draw_pools) == len(player_names):
        # Step A: pair each 4-card discard pool to the 8-card draw pool with highest overlap
        used_disc: set[int] = set()
        paired_hands: list[tuple[list[str], list[str], list[str]]] = []
        for pool in initial_draw_pools:
            pool_norm = {normalize_name(c) for c in pool}
            best_j = None
            best_ov = 0
            for j, dpool in enumerate(initial_discard_pools):
                if j in used_disc:
                    continue
                ov = sum(1 for c in dpool if normalize_name(c) in pool_norm)
                if ov > best_ov:
                    best_ov = ov
                    best_j = j
            if best_j is not None and best_ov >= 2:
                used_disc.add(best_j)
                disc = initial_discard_pools[best_j]
                disc_norm = {normalize_name(c) for c in disc}
                kept = [c for c in pool if normalize_name(c) not in disc_norm]
                paired_hands.append((pool, disc, kept))
            else:
                paired_hands.append((pool, [], []))

        # Step B: find 1-to-1 player assignment maximizing evidence overlap (handles POV != 1st player)
        best_perm = tuple(range(len(player_names)))
        best_score = -1
        for perm in itertools.permutations(range(len(player_names))):
            score = 0
            for p_idx, h_idx in enumerate(perm):
                ev = players[player_names[p_idx]]["_card_evidence"]
                drawn, _, kept = paired_hands[h_idx]
                score += 3 * sum(1 for c in kept if normalize_name(c) in ev)
                score += sum(1 for c in drawn if normalize_name(c) in ev)
            if score > best_score:
                best_score = score
                best_perm = perm

        if best_score > 0:
            for p_idx, h_idx in enumerate(best_perm):
                p = players[player_names[p_idx]]
                drawn, disc, kept = paired_hands[h_idx]
                p["initial_hand_drawn"] = drawn
                p["initial_hand_discarded"] = disc
                p["initial_hand_kept"] = kept

    if len(player_names) >= 2 and len(initial_scoring_pools) == len(player_names):
        best_sperm = tuple(range(len(player_names)))
        best_sscore = -1
        for perm in itertools.permutations(range(len(player_names))):
            score = 0
            for p_idx, s_idx in enumerate(perm):
                p = players[player_names[p_idx]]
                ev = p["_card_evidence"] | {normalize_name(c) for c in p["scoring_cards_discarded"]}
                score += sum(1 for c in initial_scoring_pools[s_idx] if normalize_name(c) in ev)
            if score > best_sscore:
                best_sscore = score
                best_sperm = perm
        if best_sscore > 0:
            for p_idx, s_idx in enumerate(best_sperm):
                p = players[player_names[p_idx]]
                # Replace initial 2 scoring cards while preserving any later adapt/resistance draws
                later_draws = p["scoring_cards_drawn"][2:]
                p["scoring_cards_drawn"] = list(initial_scoring_pools[s_idx]) + later_draws

    if observed_tournament_map:
        for ps in players.values():
            if ps["map"] is None:
                ps["map"] = observed_tournament_map

    # Convert Counters / defaultdicts for JSON serialization
    result_players: dict[str, Any] = {}
    for pname, p in players.items():
        avg_strength = {
            ac: round(p["action_strength_sum"][ac] / cnt, 2)
            for ac, cnt in p["action_counts"].items()
            if cnt > 0
        }
        map_info = db.lookup_map(p["map"]) if p["map"] else None
        ignore_sources = detect_ignore_condition_sources(map_info, p["sponsors_played"])
        kept_scoring = [c for c in p["scoring_cards_drawn"] if c not in p["scoring_cards_discarded"]]
        already_detailed = {
            normalize_name(c)
            for c in (
                list(p["initial_hand_drawn"])
                + list(p["scoring_cards_drawn"])
                + [a["card"] for a in p["animals_played"]]
                + [s["card"] for s in p["sponsors_played"]]
            )
        }
        other_names: list[str] = []
        seen_other: set[str] = set()
        raw_other_candidates: list[str] = (
            [s["card"] for s in p["snaps"]]
            + [d["card"] for d in p["display_takes"]]
            + [c for bd in p["break_discards"] for c in bd.get("cards", [])]
            + [c for me in p["map_effects"] for c in me.get("cards", [])]
        )
        for cname in raw_other_candidates:
            nk = normalize_name(cname)
            if nk and nk not in already_detailed and nk not in seen_other:
                seen_other.add(nk)
                other_names.append(cname)
        for idx, sp in enumerate(p["sponsors_played"]):
            base_yield = compute_card_realized_yield(p, sp["card"])
            parts = [] if base_yield == "-" else [base_yield]
            for ey in sp.get("extra_yields", []):
                if ey not in parts:
                    parts.append(ey)
            next_sp_move = (
                p["sponsors_played"][idx + 1]["move"]
                if idx + 1 < len(p["sponsors_played"])
                else sp["move"] + 6
            )
            upper_mv = min(sp["move"] + 5, next_sp_move - 1)
            for b in p["buildings"]:
                if (
                    sp["move"] <= b["move"] <= upper_mv
                    and b.get("cost") == 0
                    and b.get("bonuses")
                    and (b.get("source") in ("free", None) or "unique" in (b.get("building") or "").lower())
                ):
                    for bn in b["bonuses"]:
                        lbl = f"放置: {bn}"
                        if lbl not in parts:
                            parts.append(lbl)
            sp["realized_yield"] = " / ".join(parts) if parts else "-"
        other_mentioned_cards = [db.format_card(c, with_meta=True) for c in other_names]

        # Compute map coverage & remaining buildable hexes + empty 1-5 hex standard enclosures
        map_id = map_info["id"].lower() if map_info else None
        map_total_hexes = MAP_BUILDABLE_HEXES.get(map_id) if map_id else None
        starting_covered = MAP_STARTING_COVERED.get(map_id, 0) if map_id else 0
        built_hexes = sum(b["hexes"] for b in p["buildings"] if b.get("hexes") is not None) - sum(
            rm["size"] for rm in p["enclosure_removals"]
        )
        unknown_hex_buildings = sum(1 for b in p["buildings"] if b.get("hexes") is None)
        total_covered = starting_covered + built_hexes
        has_build_4 = bool(p["action_cards_setup"] and re.search(r"\bBuild\s*4\b", p["action_cards_setup"], re.I))
        has_div_researcher = any(s["scope"] == "terrain" for s in ignore_sources)
        can_cover_terrain = has_build_4 or has_div_researcher
        if p["map_filled"]:
            remaining_hexes: int | None = 0
        elif map_total_hexes is not None and unknown_hex_buildings == 0:
            diff_hex = map_total_hexes - total_covered
            remaining_hexes = max(0, diff_hex) if can_cover_terrain else diff_hex
        else:
            remaining_hexes = None
        is_lower_bound = bool(can_cover_terrain and not p["map_filled"] and remaining_hexes is not None)
        map_coverage = {
            "map_id": map_id,
            "total_buildable_hexes": map_total_hexes,
            "starting_covered_hexes": starting_covered,
            "built_hexes": built_hexes,
            "total_covered_hexes": total_covered,
            "unknown_hex_buildings": unknown_hex_buildings,
            "remaining_hexes": remaining_hexes,
            "is_lower_bound": is_lower_bound,
            "can_cover_terrain": can_cover_terrain,
            "map_filled": p["map_filled"],
            "map_filled_break": p["map_filled_break"],
            "map_filled_move": p["map_filled_move"],
        }

        std_built: Counter[int] = Counter(MAP_STARTING_STD_ENCLOSURES.get(map_id, {}) if map_id else {})
        std_occ: Counter[int] = Counter()
        for b in p["buildings"]:
            if b.get("is_expansion") or b.get("is_unique_building"):
                continue
            m_std = re.match(r"^a size-(\d+) enclosure$", (b.get("what") or "").strip(), re.I)
            if m_std:
                std_built[int(m_std.group(1))] += 1
        for exp in p["enclosure_expansions"]:
            std_built[exp["from_size"]] -= 1
            std_built[exp["to_size"]] += 1
            if exp.get("occupied"):
                std_occ[exp["from_size"]] -= 1
                std_occ[exp["to_size"]] += 1
        for rm in p["enclosure_removals"]:
            std_built[rm["size"]] = max(0, std_built[rm["size"]] - 1)
        for an in p["animals_played"]:
            m_std = re.match(r"^a size-(\d+) enclosure$", (an.get("enclosure") or "").strip(), re.I)
            if m_std:
                std_occ[int(m_std.group(1))] += 1
        for rel in p["animals_released"]:
            m_std = re.match(r"^a size-(\d+) enclosure$", (rel.get("freed_enclosure") or "").strip(), re.I)
            if m_std:
                sz = int(m_std.group(1))
                std_occ[sz] = max(0, std_occ[sz] - 1)
        for mv_e in p["enclosure_moves"]:
            sz = mv_e["freed_size"]
            std_occ[sz] = max(0, std_occ[sz] - 1)
        empty_std_enclosures = {
            str(sz): std_built[sz] - std_occ[sz]
            for sz in sorted(std_built)
            if std_built[sz] > std_occ[sz]
        }

        result_players[pname] = {
            "name": pname,
            "map": p["map"],
            "map_zh": map_info["name_zh"] if map_info else None,
            "map_desc_zh": map_info.get("desc_zh", []) if map_info else [],
            "map_unlocks": MAP_UNLOCK_PROFILES.get(map_id) if map_id else None,
            "starting_appeal": p["starting_appeal"],
            "workers_total": p["_workers_total"],
            "association_timeline": p["association_timeline"],
            "has_opaque_trade": p["_has_opaque_trade"],
            "ignore_condition_sources": ignore_sources,
            "action_cards_setup": p["action_cards_setup"],
            "final_score": p["final_score"],
            "appeal_final": p["appeal_final"],
            "conservation_final": p["conservation_final"],
            "score_per_action": round(p["final_score"] / p["total_actions"], 2) if p["final_score"] is not None and p["total_actions"] else None,
            "total_actions": p["total_actions"],
            "x_actions": p["x_actions"],
            "multiplier_uses": p["multiplier_uses"],
            "extra_actions": p["extra_actions"],
            "actions_by_break": {str(k): v for k, v in sorted(p["actions_by_break"].items())},
            "action_counts": dict(p["action_counts"]),
            "action_avg_strength": avg_strength,
            "upgrades": p["upgrades"],
            "initial_hand_drawn": [db.format_card(c, with_meta=True) for c in p["initial_hand_drawn"]],
            "initial_hand_kept": [db.format_card(c, with_meta=True) for c in p["initial_hand_kept"]],
            "initial_hand_discarded": [db.format_card(c, with_meta=True) for c in p["initial_hand_discarded"]],
            "scoring_cards_kept": [db.format_card(c, with_meta=True) for c in kept_scoring],
            "scoring_cards_discarded": [db.format_card(c, with_meta=True) for c in p["scoring_cards_discarded"]],
            "animals_played": p["animals_played"],
            "animals_released": p["animals_released"],
            "sponsors_played": p["sponsors_played"],
            "projects_supported": p["projects_supported"],
            "partner_zoos": p["partner_zoos"],
            "universities": p["universities"],
            "workers_gained": p["workers_gained"],
            "donations": p["donations"],
            "donations_total_cost": sum(d["cost"] for d in p["donations"]),
            "donations_total_cp": sum(d["cp"] for d in p["donations"]),
            "buildings": p["buildings"],
            "enclosure_expansions": p["enclosure_expansions"],
            "map_coverage": map_coverage,
            "empty_standard_enclosures": empty_std_enclosures,
            "snaps": p["snaps"],
            "display_takes": p["display_takes"],
            "break_discards": p["break_discards"],
            "break_triggers": p["break_triggers"],
            "cards_blind_draws": p["cards_blind_draws"],
            "clever_uses": p["clever_uses"],
            "boost_uses": p["boost_uses"],
            "low_strength_actions": p["low_strength_actions"],
            "map_effects": p["map_effects"],
            "xtokens_gained": p["xtokens_gained"],
            "xtokens_spent": p["xtokens_spent"],
            "xtokens_sources": dict(p["xtokens_sources"]),
            "appeal_sources": dict(p["appeal_sources"]),
            "conservation_sources": dict(p["conservation_sources"]),
            "reputation_sources": dict(p["reputation_sources"]),
            "money_gained_by_source": dict(p["money_gained_by_source"]),
            "money_spent_by_category": dict(p["money_spent_by_category"]),
            "break_incomes": p["break_incomes"],
            "break_snapshots": p["break_snapshots"],
            "crossing_events": p["crossing_events"],
            "other_mentioned_cards": other_mentioned_cards,
            "opponent_feeds": [],
            "action_log": p["action_log"],
        }

    # Compute deterministic Opponent-Feed events (discard-feed & display-reveal-feed) in multiplayer games
    if len(players) >= 2:
        for pname, p in players.items():
            feeds: list[dict[str, Any]] = []
            seen_feeds: set[tuple[str, str, str, int]] = set()
            my_discards: list[tuple[str, int, int, str]] = (
                [(c, 1, initial_discard_move or 0, "起手弃牌 (Initial)") for c in p["initial_hand_discarded"]]
                + [(c, bd["break"], bd["move"], "休息弃牌 (Break)") for bd in p["break_discards"] for c in bd.get("cards", [])]
                + [(c, me["break"], me["move"], me["effect"]) for me in p["map_effects"] for c in me.get("cards", [])]
            )
            for cname, db_brk, db_mv, d_src in my_discards:
                ck = normalize_name(cname)
                if not ck:
                    continue
                for opp, op in players.items():
                    if opp == pname:
                        continue
                    for kind_list, key_card in (
                        (op["animals_played"], "card"),
                        (op["sponsors_played"], "card"),
                        (op["projects_supported"], "project"),
                    ):
                        for ev in kind_list:
                            if ev["move"] > db_mv and normalize_name(ev[key_card]) == ck:
                                sig = ("discard_feed", ck, opp, ev["move"])
                                if sig in seen_feeds:
                                    continue
                                seen_feeds.add(sig)
                                feeds.append(
                                    {
                                        "type": "discard_feed",
                                        "card": cname,
                                        "card_label": db.format_card(cname),
                                        "my_break": db_brk,
                                        "my_move": db_mv,
                                        "my_source": d_src,
                                        "opponent": opp,
                                        "opp_break": ev["break"],
                                        "opp_move": ev["move"],
                                        "opp_yield": compute_card_realized_yield(op, ev[key_card]),
                                    }
                                )
            for de in display_events:
                if de.get("caused_by") != pname:
                    continue
                for rc in de["cards"]:
                    rk = normalize_name(rc)
                    if not rk:
                        continue
                    for opp, op in players.items():
                        if opp == pname:
                            continue
                        opp_acts: list[tuple[int, int, str]] = []
                        for ev in op["snaps"]:
                            if normalize_name(ev["card"]) == rk:
                                opp_acts.append((ev["break"], ev["move"], "抢牌 (Snap)"))
                        for ev in op["display_takes"]:
                            if normalize_name(ev["card"]) == rk:
                                opp_acts.append((ev["break"], ev["move"], "展示区拿牌 (Take)"))
                        for ev in op["animals_played"]:
                            if ev.get("from_display") and normalize_name(ev["card"]) == rk:
                                opp_acts.append((ev["break"], ev["move"], "展示区直买 (Buy)"))
                        for ev in op["sponsors_played"]:
                            if ev.get("from_display") and normalize_name(ev["card"]) == rk:
                                opp_acts.append((ev["break"], ev["move"], "展示区直买赞助 (Buy)"))
                        for ob, om, olbl in opp_acts:
                            if de["move"] < om <= de["move"] + 15:
                                sig = ("display_feed", rk, opp, om)
                                if sig in seen_feeds:
                                    continue
                                seen_feeds.add(sig)
                                feeds.append(
                                    {
                                        "type": "display_feed",
                                        "card": rc,
                                        "card_label": db.format_card(rc),
                                        "my_break": de["break"],
                                        "my_move": de["move"],
                                        "opponent": opp,
                                        "opp_break": ob,
                                        "opp_move": om,
                                        "opp_action": olbl,
                                        "opp_yield": compute_card_realized_yield(op, rc),
                                    }
                                )
            result_players[pname]["opponent_feeds"] = feeds

    # Compute player ranks by final_score descending
    ranked = sorted(
        [(pn, pd["final_score"]) for pn, pd in result_players.items() if pd["final_score"] is not None],
        key=lambda x: x[1],
        reverse=True,
    )
    for idx, (pn, _) in enumerate(ranked, start=1):
        result_players[pn]["rank"] = idx
    for pd in result_players.values():
        pd.setdefault("rank", None)

    parsed_result: dict[str, Any] = {
        "source_file": source_file,
        "table_id": table_id,
        "mode": "solo" if (is_solo or len(players) == 1) else f"{len(players)}P",
        "pov_player": pov_player or (next(iter(players)) if len(players) == 1 else None),
        "total_breaks": len(breaks_timeline),
        "breaks_timeline": breaks_timeline,
        "players": result_players,
        "winner": ranked[0][0] if ranked else None,
        "final_score_lines": final_score_lines,
        "winner_line": final_score_lines[0] if final_score_lines else None,
    }
    if parsed_result["pov_player"]:
        gap = compute_loss_gap(parsed_result, parsed_result["pov_player"])
        if gap:
            parsed_result["loss_gap"] = gap
    return parsed_result


def compute_loss_gap(parsed: dict[str, Any], target_player: str) -> dict[str, Any] | None:
    """Compute delta metrics (target - winner) when target lost a multiplayer game."""
    players = parsed.get("players", {})
    winner_name = parsed.get("winner")
    if len(players) < 2 or not winner_name or target_player not in players or winner_name not in players:
        return None
    if target_player == winner_name:
        return None
    me = players[target_player]
    win = players[winner_name]
    if me.get("rank") == 1 or me.get("final_score") is None or win.get("final_score") is None:
        return None

    def diff(a: int | None, b: int | None) -> int | None:
        if a is None or b is None:
            return None
        return a - b

    me_first_upg = me["upgrades"][0]["break"] if me.get("upgrades") else None
    win_first_upg = win["upgrades"][0]["break"] if win.get("upgrades") else None
    me_brk_money = sum(b.get("total_money", 0) for b in me.get("break_incomes", []))
    win_brk_money = sum(b.get("total_money", 0) for b in win.get("break_incomes", []))

    return {
        "player": target_player,
        "winner": winner_name,
        "player_rank": me.get("rank"),
        "score_diff": diff(me.get("final_score"), win.get("final_score")),
        "appeal_diff": diff(me.get("appeal_final"), win.get("appeal_final")),
        "conservation_diff": diff(me.get("conservation_final"), win.get("conservation_final")),
        "actions_diff": diff(me.get("total_actions"), win.get("total_actions")),
        "x_actions_diff": diff(me.get("x_actions", 0), win.get("x_actions", 0)),
        "first_upgrade_break_player": me_first_upg,
        "first_upgrade_break_winner": win_first_upg,
        "first_upgrade_break_diff": diff(me_first_upg, win_first_upg),
        "total_upgrades_diff": diff(len(me.get("upgrades", [])), len(win.get("upgrades", []))),
        "animals_count_diff": diff(len(me.get("animals_played", [])), len(win.get("animals_played", []))),
        "sponsors_count_diff": diff(len(me.get("sponsors_played", [])), len(win.get("sponsors_played", []))),
        "projects_count_diff": diff(len(me.get("projects_supported", [])), len(win.get("projects_supported", []))),
        "donations_cp_diff": diff(me.get("donations_total_cp", 0), win.get("donations_total_cp", 0)),
        "partner_zoos_diff": diff(me.get("partner_zoos", 0), win.get("partner_zoos", 0)),
        "universities_diff": diff(me.get("universities", 0), win.get("universities", 0)),
        "total_break_money_diff": diff(me_brk_money, win_brk_money),
        "xtokens_gained_diff": diff(me.get("xtokens_gained", 0), win.get("xtokens_gained", 0)),
        "xtokens_spent_diff": diff(me.get("xtokens_spent", 0), win.get("xtokens_spent", 0)),
    }


def _fmt_diff(val: int | None) -> str:
    if val is None:
        return "N/A"
    return f"+{val}" if val > 0 else str(val)


def render_markdown(parsed: dict[str, Any], target_player: str | None = None) -> str:
    out: list[str] = []
    tid = parsed.get("table_id") or "Unknown"
    out.append(f"# BGA《方舟动物园》对局结构化解析报告 (#{tid})")
    out.append("")
    out.append(f"- **来源文件**：`{parsed['source_file']}`")
    out.append(f"- **模式**：{parsed['mode']} | **总休息次数（Breaks）**：{parsed['total_breaks']}")
    if parsed.get("final_score_lines"):
        for fsl in parsed["final_score_lines"]:
            out.append(f"- **终局结算**：`{fsl}`")
    out.append("")

    pnames = list(parsed["players"].keys())
    if target_player and target_player in parsed["players"]:
        pnames = [target_player]

    for pname in pnames:
        p = parsed["players"][pname]
        gap = compute_loss_gap(parsed, pname)
        if gap:
            win = parsed["players"][gap["winner"]]
            out.append(f"### 输局差距诊断（你：`{pname}` 第 {gap['player_rank']} 名 vs 本局冠军：`{gap['winner']}`）")
            out.append("| 指标 | 你 | 冠军 | 差值（你 - 冠军） |")
            out.append("| :--- | :---: | :---: | :---: |")
            rows = [
                ("总分 (Score)", p.get("final_score"), win.get("final_score"), gap["score_diff"]),
                ("魅力 (Appeal)", p.get("appeal_final"), win.get("appeal_final"), gap["appeal_diff"]),
                ("保育 (Conservation)", p.get("conservation_final"), win.get("conservation_final"), gap["conservation_diff"]),
                ("总行动数 (Actions)", p.get("total_actions"), win.get("total_actions"), gap["actions_diff"]),
                ("其中 X 行动 (X-Actions)", p.get("x_actions", 0), win.get("x_actions", 0), gap["x_actions_diff"]),
                ("首次升级 (First Upgrade Break)", gap["first_upgrade_break_player"], gap["first_upgrade_break_winner"], gap["first_upgrade_break_diff"]),
                ("升级卡总数 (Upgrades)", len(p.get("upgrades", [])), len(win.get("upgrades", [])), gap["total_upgrades_diff"]),
                ("打出动物数 (Animals)", len(p.get("animals_played", [])), len(win.get("animals_played", [])), gap["animals_count_diff"]),
                ("打出赞助数 (Sponsors)", len(p.get("sponsors_played", [])), len(win.get("sponsors_played", [])), gap["sponsors_count_diff"]),
                ("支持保育项目 (Projects)", len(p.get("projects_supported", [])), len(win.get("projects_supported", [])), gap["projects_count_diff"]),
                ("捐款保育 (Donation CP)", p.get("donations_total_cp", 0), win.get("donations_total_cp", 0), gap["donations_cp_diff"]),
                ("合作动物园 (Partner Zoos)", p.get("partner_zoos", 0), win.get("partner_zoos", 0), gap["partner_zoos_diff"]),
                ("大学 (Universities)", p.get("universities", 0), win.get("universities", 0), gap["universities_diff"]),
                ("休息累计现金 (Break Income)", sum(b.get("total_money", 0) for b in p.get("break_incomes", [])), sum(b.get("total_money", 0) for b in win.get("break_incomes", [])), gap["total_break_money_diff"]),
                ("X 标记获得 (X-Tokens Gained)", p.get("xtokens_gained", 0), win.get("xtokens_gained", 0), gap["xtokens_gained_diff"]),
                ("X 标记消耗 (X-Tokens Spent)", p.get("xtokens_spent", 0), win.get("xtokens_spent", 0), gap["xtokens_spent_diff"]),
            ]
            for label, mv, wv, dv in rows:
                out.append(f"| {label} | {mv if mv is not None else 'N/A'} | {wv if wv is not None else 'N/A'} | {_fmt_diff(dv)} |")
            out.append("")
        out.append(f"## 玩家：`{pname}`")
        map_disp = f"{p['map']} ({p['map_zh']})" if p.get("map_zh") else (p.get("map") or "未知 (Unknown)")
        out.append(f"- **地图 (Map)**：{map_disp}")
        if p.get("map_desc_zh"):
            out.append(f"- **地图效果 (Map Effect)**：{p['map_desc_zh'][0]}")
        if p.get("map_unlocks"):
            out.append(f"- **地图解锁结构 (Map Unlocks)**：{p['map_unlocks']}")
        if p.get("ignore_condition_sources"):
            ign_str = "；".join(f"**{s['name']}**（{s['rule']}）" for s in p["ignore_condition_sources"])
            out.append(f"- **⚡ 忽略前置条件能力 (Requirement-Ignoring)**：{ign_str}")
        if p.get("action_cards_setup"):
            out.append(f"- **初始行动卡配置 (Opening Action Cards)**：{p['action_cards_setup']}")
        out.append(
            f"- **最终得分 (Final Score)**：**{_fmt_num(p['final_score'])}**"
            f"（魅力 (Appeal) {_fmt_num(p['appeal_final'])} / 保育 (Conservation) {_fmt_num(p['conservation_final'])}）"
            f" | **总行动数 (Actions)**：{p['total_actions']}（含 X 行动 (X-Action) {p.get('x_actions', 0)} 次 / 乘数 (Multiplier) {p.get('multiplier_uses', 0)} 次）"
            f" | **单动均分 (Score/Action)**：{_fmt_num(p['score_per_action'])}"
        )
        out.append(
            f"- **协会发育 (Association)**：合作动物园 (Partner Zoo) {p['partner_zoos']} | 大学 (University) {p['universities']} | 新增工人 (Worker) {p['workers_gained']} "
            f"| 捐款 (Donation) {len(p['donations'])} 次（共花 {p['donations_total_cost']} 钱换 {p['donations_total_cp']} 保育 (Conservation)）"
        )
        out.append(
            f"- **X 标记经济 (X-Tokens)**：获得 {p['xtokens_gained']} / 消耗 {p['xtokens_spent']}（来源：{p['xtokens_sources']}）"
        )
        out.append("")

        # Upgrades
        out.append("### 1. 行动卡 (Action Cards) 升级顺序与行动分布")
        if p["upgrades"]:
            upg_str = " → ".join(f"**{format_action_card_bilingual(u['card'])} II** (B{u['break']} M{u['move']})" for u in p["upgrades"])
        else:
            upg_str = "无升级记录"
        out.append(f"- **升级顺序 (Upgrade Order)**：{upg_str}")
        out.append(f"- **各阶段行动数（休息 Break 1 → 终局）**：{p['actions_by_break']}")
        if p.get("association_timeline"):
            at_parts = []
            for ev in p["association_timeline"]:
                det = "+".join(ev.get("details") or []) or "-"
                if ev.get("kind") == "Association" and ev.get("level") == "II" and not ev.get("donated"):
                    det += "(未捐)"
                wb, wa, wt = ev["workers_before"], ev["workers_after"], ev["workers_total"]
                w_str = f"工{wb}/{wt}" if ev.get("kind") == "X-Action" else f"工{wb}→{wa}/{wt}"
                at_parts.append(f"B{ev['break']} M{ev['move']} {det}({w_str})")
            out.append(f"- **协会行动与工人明细 (Association & Worker Timeline)**：{' | '.join(at_parts)}")
        out.append("")
        out.append("| 行动卡 (Action Card) | 使用次数 | 平均强度 |")
        out.append("| :--- | :---: | :---: |")
        for ac in ("Animals", "Association", "Build", "Cards", "Sponsors"):
            cnt = p["action_counts"].get(ac, 0)
            avg = p["action_avg_strength"].get(ac, 0)
            out.append(f"| {format_action_card_bilingual(ac)} | {cnt} | {avg} |")
        out.append("")

        # Initial hand
        if p["initial_hand_drawn"]:
            out.append("### 2. 起手选牌（8 留 4）与终局计分卡")
            out.append("- **保留的 4 张**：")
            for c in p["initial_hand_kept"]:
                out.append(f"  - {c}")
            out.append("- **弃掉的 4 张**：")
            for c in p["initial_hand_discarded"]:
                out.append(f"  - {c}")
            if p["scoring_cards_kept"] or p["scoring_cards_discarded"]:
                out.append(f"- **最终保留终局计分卡**：{', '.join(p['scoring_cards_kept']) or '无'}")
                out.append(f"- **弃掉的终局计分卡**：{', '.join(p['scoring_cards_discarded']) or '无'}")
            out.append("")

        # Economy per break
        if p["break_incomes"] or p.get("break_snapshots"):
            out.append("### 3. 每次休息（Break）经济产出")
            if p["break_incomes"]:
                out.append("| Break | Move | 触发者 (Triggered By) | 总现金收入 | 收入明细 |")
                out.append("| :---: | :---: | :---: | :---: | :--- |")
                for bi in p["break_incomes"]:
                    detail = ", ".join(f"{k}:{v}" for k, v in bi["income"].items())
                    trig = bi.get("triggered_by") or "-"
                    out.append(f"| Break {bi['break']} | M{bi['move']} | {trig} | {bi['total_money']} | {detail} |")
                out.append("")
            if p.get("break_snapshots"):
                out.append("**阶段资源与撞线轨迹表 (Break Resource & Crossing Snapshots)**")
                if p.get("has_opaque_trade"):
                    out.append("> 注：本局触发过 `交易 (Trade)`，BGA 日志省略了交易资源图标，`~` 表示该节点之后的现金/声望/X 标记为近似值。")
                out.append("| 节点 | Move | 现金 休息前→后 (Money) | 声望 (Rep) | X 标记 | 工人 (Workers) | 魅力 (Appeal) | 保育 (CP) | 实时总分 (Score) |")
                out.append("| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
                for bs in p["break_snapshots"]:
                    pre_m = bs.get("pre_break_money", bs["money"])
                    pfx = "~" if bs.get("approx_res") else ""
                    wt = bs.get("workers_total", 1)
                    out.append(
                        f"| Break {bs['break']} | M{bs['move']} | {pfx}{pre_m} → {pfx}{bs['money']} | {pfx}{bs['rep']} | {pfx}{bs['x']} | "
                        f"{wt} | {bs['appeal']} | {bs['cp']} | {bs['score']} |"
                    )
                if p.get("final_score") is not None:
                    out.append(
                        f"| 终局 (Final) | End | - | - | - | {p.get('workers_total', 1)} | "
                        f"{_fmt_num(p['appeal_final'])} | {_fmt_num(p['conservation_final'])} | {_fmt_num(p['final_score'])} |"
                    )
                out.append("")
            if p.get("crossing_events"):
                out.append("**终局撞线验算轨迹 (Endgame Crossing Math, 撞线线 = 100)**")
                for ce in p["crossing_events"][-12:]:
                    flag = " 🏁撞线" if ce["crossed"] else ""
                    out.append(
                        f"- B{ce['break']} M{ce['move']}: {ce['event']} → 魅力 {ce['appeal']} / 保育 {ce['cp']} / 总分 {ce['score']}{flag}"
                    )
                out.append("")

        # Sponsors played
        out.append("### 4. 打出的赞助商卡 (Sponsors)")
        if p["sponsors_played"]:
            out.append("| 阶段 | Move | 卡牌 | 强度 | 前置条件 | 最终效果 | 实得收益 (Realized Yield) | 标签 |")
            out.append("| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :--- |")
            for sp in p["sponsors_played"]:
                tags = ", ".join(format_tag_bilingual(t) for t in sp["tags"]) if sp["tags"] else "-"
                req_parts = [format_tag_bilingual(r) for r in sp.get("requirements", [])]
                if sp.get("rock"):
                    req_parts.append(f"岩石 (Rock) ×{sp['rock']}")
                if sp.get("water"):
                    req_parts.append(f"水域 (Water) ×{sp['water']}")
                reqs = ", ".join(req_parts) if req_parts else "无 (None)"
                eff = (sp.get("effect") or "-").replace("|", "/")
                ry = (sp.get("realized_yield") or "-").replace("|", "/")
                flag = ""
                cid = str(sp.get("card_id") or "")
                if cid == "219":
                    flag = " ⚡忽略岩水"
                elif cid == "263":
                    flag = " ⚡大型动物忽略1条件"
                out.append(f"| B{sp['break']} | M{sp['move']} | {sp['name_zh']} ({sp['card']}){flag} | {_fmt_num(sp['strength'])} | {reqs} | {eff} | {ry} | {tags} |")
        else:
            out.append("- 无")
        out.append("")

        # Animals played
        out.append("### 5. 打出的动物卡 (Animals)")
        if p["animals_played"]:
            has_terrain_ign = any(s["scope"] == "terrain" for s in p.get("ignore_condition_sources", []))
            has_non_terrain_ign = any(s["scope"] == "animal_non_terrain" for s in p.get("ignore_condition_sources", []))
            has_large_ign = any(s["scope"] == "large_animal" for s in p.get("ignore_condition_sources", []))

            out.append("| 阶段 | Move | 动物 | 实付/原价 | 占格/围栏 | 前置条件 | 最终效果 | 来源 | 标签 |")
            out.append("| :---: | :---: | :--- | :---: | :--- | :--- | :--- | :---: | :--- |")
            for an in p["animals_played"]:
                src = "展示区直买 (Display)" if an["from_display"] else "手牌 (Hand)"
                tags = ", ".join(format_tag_bilingual(t) for t in an["tags"]) if an["tags"] else "-"
                sz_str = f"栏 {_fmt_num(an.get('size'))}"
                if an.get("special_enclosures"):
                    sz_str += f" ({', '.join(format_special_enclosure_bilingual(s) for s in an['special_enclosures'])})"
                sz_str += f" → {format_enclosure_bilingual(an['enclosure'])}"

                req_parts = [format_tag_bilingual(r) for r in an.get("requirements", [])]
                if an.get("rock"):
                    req_parts.append(f"岩石 (Rock) ×{an['rock']}")
                if an.get("water"):
                    req_parts.append(f"水域 (Water) ×{an['water']}")
                reqs = ", ".join(req_parts) if req_parts else "无 (None)"

                notes: list[str] = []
                if has_terrain_ign and (an.get("rock") or an.get("water")):
                    notes.append("⚡免岩水")
                if an.get("requirements") and (has_non_terrain_ign or (has_large_ign and (an.get("size") or 0) >= 4)):
                    notes.append("⚡可忽略1前置")
                note_str = (" [" + ",".join(notes) + "]") if notes else ""

                eff = (an.get("effect") or "-").replace("|", "/")
                out.append(
                    f"| B{an['break']} | M{an['move']} | {an['name_zh']} ({an['card']}) | "
                    f"{_fmt_num(an['cost_paid'])} / {_fmt_num(an['base_price'])} | {sz_str} | {reqs}{note_str} | {eff} | {src} | {tags} |"
                )
        else:
            out.append("- 无")
        out.append("")

        # Conservation & Projects
        out.append("### 6. 保育项目 (Conservation Projects) 与分数来源拆解")
        if p["projects_supported"]:
            for pr in p["projects_supported"]:
                src_lbl = pr.get("source", "场上已有 (Board)")
                out.append(
                    f"- B{pr['break']} M{pr['move']}: 支持 **{pr['name_zh']} ({pr['project']})**（{pr['slot']} 槽位｜{src_lbl}）"
                )
        if p["animals_released"]:
            rel_parts = []
            for r in p["animals_released"]:
                freed_s = f", 腾出 {format_enclosure_bilingual(r['freed_enclosure'])}" if r.get("freed_enclosure") else ""
                rel_parts.append(
                    f"{r['name_zh']} ({r['card']}, B{r['break']} M{r['move']}, -{r.get('appeal_lost', 0)} 魅力{freed_s})"
                )
            out.append(f"- **放生记录 (Releases)**：{', '.join(rel_parts)}")
        out.append(f"- **保育 (Conservation) 来源**：{p['conservation_sources']}")
        out.append(f"- **魅力 (Appeal) 来源**：{p['appeal_sources']}")
        out.append(f"- **声望 (Reputation) 来源**：{p['reputation_sources']}")
        out.append(f"- **现金支出分布 (Spending)**：{p['money_spent_by_category']}")
        spon_acts = p["action_counts"].get("Sponsors", 0)
        spon_conv = f"{len(p['sponsors_played'])}/{spon_acts} ({round(len(p['sponsors_played'])/spon_acts, 2)})" if spon_acts else "0/0"
        total_brk_disc = sum(d.get("count", len(d.get("cards", []))) for d in p.get("break_discards", []))
        out.append(
            f"- **牌效与轮转指标 (Card Access & Rotation)**：赞助转化率 {spon_conv} | "
            f"抢牌 (Snap) {len(p['snaps'])} 次 / 展示区拿牌 {len(p['display_takes'])} 次 / 盲抽牌库 {p.get('cards_blind_draws', 0)} 张 | "
            f"休息弃牌 (Break Discards) {total_brk_disc} 张 | "
            f"机智 (Clever) {p.get('clever_uses', 0)} / 强化 (Boost) {p.get('boost_uses', 0)} / 低强行动 (Str≤2) {p.get('low_strength_actions', 0)} 次"
        )
        if p["snaps"]:
            snap_str = ", ".join(f"{s['name_zh']} ({s['card']}, B{s['break']})" for s in p["snaps"])
            out.append(f"- **抢牌 (Snap) 记录**：{snap_str}")
        if p.get("break_discards"):
            bd_parts = []
            for d in p["break_discards"]:
                cstr = f" [{', '.join(d['cards'])}]" if d.get("cards") else ""
                bd_parts.append(f"B{d['break']} M{d['move']} 弃{d.get('count', len(d.get('cards', [])))}张{cstr}")
            out.append(f"- **休息弃牌明细 (Break Discards)**：{'; '.join(bd_parts)}")
        if p.get("opponent_feeds"):
            out.append("- **资敌追踪 (Opponent-Feed Events)**：")
            for fe in p["opponent_feeds"]:
                if fe["type"] == "discard_feed":
                    out.append(
                        f"  - 弃牌资敌 (Discard → Opponent)：B{fe['my_break']} M{fe['my_move']} {fe['my_source']}弃 **{fe['card_label']}**"
                        f" → 对手 `{fe['opponent']}` B{fe['opp_break']} M{fe['opp_move']} 打出（直接产出：{fe['opp_yield']}）"
                    )
                else:
                    out.append(
                        f"  - 翻牌资敌 (Display Reveal → Opponent)：B{fe['my_break']} M{fe['my_move']} 翻出 **{fe['card_label']}**"
                        f" → 对手 `{fe['opponent']}` B{fe['opp_break']} M{fe['opp_move']} {fe['opp_action']}（直接产出：{fe['opp_yield']}）"
                    )
        out.append("")

        # Buildings & Placement / Map Bonuses
        if p["buildings"] or p.get("map_coverage"):
            out.append("### 7. 建造与地图/放置奖励明细 (Buildings & Placement/Map Bonuses)")
            mc = p.get("map_coverage") or {}
            total_b = mc.get("total_buildable_hexes")
            covered = mc.get("total_covered_hexes", 0)
            rem = mc.get("remaining_hexes")
            if mc.get("map_filled"):
                tot_s = f" / 可建 {total_b} 格" if total_b is not None else ""
                out.append(
                    f"- **地图覆盖与剩余格子 (Map Coverage & Remaining Spaces)**：✅ 已铺满地图 "
                    f"(B{mc.get('map_filled_break')} M{mc.get('map_filled_move')}, +7 魅力)｜已建 {covered} 格{tot_s}，剩余 0 格"
                )
            elif total_b is not None and rem is not None:
                pct = round(min(100.0, covered / total_b * 100), 1)
                start_note = f"（含开局预设 {mc['starting_covered_hexes']} 格）" if mc.get("starting_covered_hexes") else ""
                if mc.get("is_lower_bound"):
                    rem_s = f"≥ {rem} 格（含 山水建 (Build 4)/综合研究员 (Diversity Researcher) 覆盖岩水，为下界）"
                else:
                    rem_s = f"{rem} 格"
                out.append(
                    f"- **地图覆盖与剩余格子 (Map Coverage & Remaining Spaces)**："
                    f"已建 {covered} 格{start_note} / 可建 {total_b} 格（覆盖率 {pct}%，剩余 {rem_s}）"
                )
            elif mc.get("unknown_hex_buildings"):
                out.append(
                    f"- **地图覆盖与剩余格子 (Map Coverage & Remaining Spaces)**："
                    f"已知已建 {covered} 格（另有 {mc['unknown_hex_buildings']} 栋特殊建筑未识别格数，无法精确算剩余）"
                )
            else:
                out.append(
                    f"- **地图覆盖与剩余格子 (Map Coverage & Remaining Spaces)**："
                    f"已建 {covered} 格（地图可建总格数未知）"
                )

            empty_std = p.get("empty_standard_enclosures") or {}
            if empty_std:
                total_empty_hex = sum(int(k) * v for k, v in empty_std.items())
                parts_e = ", ".join(f"{k} 格围栏 ×{v}" for k, v in empty_std.items())
                out.append(
                    f"- **终局空置标准围栏 (Empty Standard Enclosures, 仅统计 1–5 格标准围栏)**："
                    f"{parts_e}（共空 {total_empty_hex} 格）"
                )
            else:
                out.append(
                    "- **终局空置标准围栏 (Empty Standard Enclosures, 仅统计 1–5 格标准围栏)**：无空置标准围栏"
                )

            if p["buildings"]:
                out.append("")
                out.append("| 阶段 | Move | 建筑 (Building) | 格数 | 费用 | 触发的放置奖励 / 地图特效 (Placement & Map Bonuses) |")
                out.append("| :---: | :---: | :--- | :---: | :---: | :--- |")
                for b in p["buildings"]:
                    if b.get("is_expansion"):
                        bname = b["what"]
                    elif b.get("sponsor_card"):
                        sp_zh = b.get("sponsor_name_zh") or b["sponsor_card"]
                        bname = f"特殊建筑 (Unique Building): {sp_zh} ({b['sponsor_card']})"
                    else:
                        bname = format_enclosure_bilingual(b["what"])
                    hex_s = str(b["hexes"]) if b.get("hexes") is not None else "?"
                    cost_s = f"{b['cost']}" if b.get("cost", 0) > 0 else f"免费 ({b.get('source', 'free')})"
                    bonuses_s = "；".join(b.get("bonuses") or []) or "-"
                    out.append(f"| B{b['break']} | M{b['move']} | {bname} | {hex_s} | {cost_s} | {bonuses_s} |")
            out.append("")

        if p.get("other_mentioned_cards"):
            out.append("### 8. 本局其他提及卡牌元数据速查 (Other Mentioned Cards)")
            for card_line in p["other_mentioned_cards"]:
                out.append(f"- {card_line}")
            out.append("")

        # Section 9: Last 2 Breaks Action Timeline (purely factual)
        alog = p.get("action_log") or []
        if alog:
            max_brk = max(a.get("break", 1) for a in alog)
            recent = [a for a in alog if a.get("break", 1) >= max_brk - 1]
            out.append("### 9. 终局前 2 阶段逐动事实流水 (Last 2 Breaks Action Timeline)")
            if p.get("has_opaque_trade"):
                out.append("> 注：带 `~` 的动后现金/X 标记位于 `交易 (Trade)` 之后，因 BGA 日志省略交易资源图标而为近似值。")
            out.append("| 阶段 | Move | 行动卡 (Action) | 强度 (耗X) | 动后现金 | 动后X | 工人 (前→后/总) | 动后分 (魅/保) | 动作摘要 (Summary) |")
            out.append("| :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |")
            for a in recent:
                ac = a.get("action", "")
                if ac == "X-Action":
                    ac_lbl = f"X 行动 ({format_action_card_bilingual(a.get('card') or '')})"
                    str_lbl = "-"
                else:
                    lvl = a.get("level") or ""
                    rep_tag = " [乘数第2动]" if a.get("multiplier_repeat") else ""
                    ac_lbl = f"{format_action_card_bilingual(ac)} {lvl}{rep_tag}".strip()
                    xs = a.get("x_spent", 0)
                    str_lbl = f"{a.get('strength', 0)} (X×{xs})" if xs else str(a.get("strength", 0))
                details = list(a.get("details") or [])
                if ac == "Association" and a.get("level") == "II" and not a.get("donated"):
                    details.append("未捐款")
                summary_s = "；".join(details) if details else "-"
                pfx = "~" if a.get("approx_res") else ""
                m_after = f"{pfx}{_fmt_num(a.get('money_after'))}" if a.get("money_after") is not None else "?"
                x_after = f"{pfx}{_fmt_num(a.get('x_after'))}" if a.get("x_after") is not None else "?"
                wb = a.get("workers_avail_before")
                wa = a.get("workers_avail_after")
                wt = a.get("workers_total_after")
                w_lbl = f"{wb}→{wa}/{wt}" if wb is not None and wa is not None and wt is not None else "-"
                sc_after = _fmt_num(a.get("score_after"))
                ap_after = _fmt_num(a.get("appeal_after"))
                cp_after = _fmt_num(a.get("cp_after"))
                out.append(
                    f"| B{a['break']} | M{a['move']} | {ac_lbl} | {str_lbl} | {m_after} | {x_after} | {w_lbl} | "
                    f"{sc_after} ({ap_after}/{cp_after}) | {summary_s} |"
                )
            out.append("")

    return "\n".join(out)


def render_batch_summary(games: list[dict[str, Any]], target_player: str | None = None) -> str:
    valid_games = [g for g in games if g.get("players")]
    empty_games = [g for g in games if not g.get("players")]

    out: list[str] = []
    out.append(f"# BGA《方舟动物园》多局汇总分析（有效解析 {len(valid_games)} 局 / 共 {len(games)} 文件）")
    if empty_games:
        bad_labels = [
            f"#{g['table_id']}" if g.get("table_id") else Path(g.get("source_file", "?")).name
            for g in empty_games
        ]
        out.append("")
        out.append(
            f"> ⚠️ 已自动跳过 **{len(empty_games)}** 份空壳/残缺日志（建议用新版归档书签自动重下修复）："
            f"{', '.join(bad_labels)}"
        )
    out.append("")
    out.append("| Table ID | 模式 | 玩家 | 地图 | 得分 | 魅力/保育 | 总行动 | 休息数 | 升级顺序 |")
    out.append("| :--- | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |")

    scores = []
    wins = 0
    losses = 0
    loss_gaps: list[dict[str, Any]] = []
    map_records: dict[str, list[int]] = defaultdict(list)  # map -> [1 for win, 0 for loss]
    action_totals = Counter()
    upgrade_first = Counter()
    sponsor_freq = Counter()
    animal_freq = Counter()

    for g in games:
        if not g.get("players"):
            continue
        if target_player and target_player in g["players"]:
            pnames = [target_player]
        elif g.get("pov_player") and g["pov_player"] in g["players"]:
            pnames = [g["pov_player"]]
        else:
            pnames = [next(iter(g["players"]))]
        for pname in pnames:
            if not pname or pname not in g["players"]:
                continue
            p = g["players"][pname]
            if p["final_score"] is not None:
                scores.append(p["final_score"])
            is_win = None
            if g["mode"] == "solo" and p["final_score"] is not None:
                is_win = p["final_score"] >= 100
            elif p.get("rank") is not None:
                is_win = p["rank"] == 1
            if is_win is True:
                wins += 1
            elif is_win is False:
                losses += 1
            if p.get("map") and is_win is not None:
                map_records[p["map"]].append(1 if is_win else 0)
            gap = compute_loss_gap(g, pname)
            if gap:
                loss_gaps.append(gap)
            for ac, cnt in p["action_counts"].items():
                action_totals[ac] += cnt
            if p["upgrades"]:
                upgrade_first[p["upgrades"][0]["card"]] += 1
            for sp in p["sponsors_played"]:
                sp_label = f"{sp['name_zh']} ({sp['card']})" if sp["name_zh"] != sp["card"] else sp["card"]
                sponsor_freq[sp_label] += 1
            for an in p["animals_played"]:
                an_label = f"{an['name_zh']} ({an['card']})" if an["name_zh"] != an["card"] else an["card"]
                animal_freq[an_label] += 1
            upgs = " → ".join(format_action_card_bilingual(u["card"]) for u in p["upgrades"])
            out.append(
                f"| #{g.get('table_id') or '?'} | {g['mode']} | {pname} | {p.get('map') or '?'} | "
                f"{_fmt_num(p['final_score'])} | {_fmt_num(p['appeal_final'])}/{_fmt_num(p['conservation_final'])} | "
                f"{p['total_actions']} | {g['total_breaks']} | {upgs} |"
            )

    out.append("")
    if wins or losses:
        out.append(f"- **战绩统计**：{wins} 胜 / {losses} 负")
    if scores:
        out.append(f"- **平均得分**：{round(sum(scores)/len(scores), 1)}（最高 {max(scores)} / 最低 {min(scores)}）")
    if upgrade_first:
        upg_first_bi = {format_action_card_bilingual(k): v for k, v in upgrade_first.items()}
        out.append(f"- **首升行动卡偏好**：{upg_first_bi}")
    if action_totals:
        act_totals_bi = {format_action_card_bilingual(k): v for k, v in action_totals.items()}
        out.append(f"- **累计行动分布**：{act_totals_bi}")
    if sponsor_freq:
        out.append(f"- **高频赞助卡 Top 10**：{sponsor_freq.most_common(10)}")
    if animal_freq:
        out.append(f"- **高频动物卡 Top 10**：{animal_freq.most_common(10)}")

    if loss_gaps:
        def avg_key(key: str) -> str:
            vals = [g[key] for g in loss_gaps if g.get(key) is not None]
            if not vals:
                return "N/A"
            v = round(sum(vals) / len(vals), 1)
            return f"+{v}" if v > 0 else str(v)

        out.append("")
        out.append(f"## 输局共性诊断（基于 {len(loss_gaps)} 场多人输局 vs 本局冠军）")
        out.append(f"- **场均总分差距**：{avg_key('score_diff')}（魅力 {avg_key('appeal_diff')} / 保育 {avg_key('conservation_diff')}）")
        out.append(f"- **场均引擎与数量差距**：动物 {avg_key('animals_count_diff')} / 赞助 {avg_key('sponsors_count_diff')} / 保育项目 {avg_key('projects_count_diff')} / 捐款保育 {avg_key('donations_cp_diff')}")
        out.append(f"- **场均节奏与经济差距**：行动数 {avg_key('actions_diff')} / 首次升级 Break {avg_key('first_upgrade_break_diff')} / 休息现金收入 {avg_key('total_break_money_diff')}")
        weak_maps = sorted(
            [(m, sum(r), len(r), round(sum(r) / len(r) * 100, 1)) for m, r in map_records.items() if sum(r) < len(r)],
            key=lambda x: (x[3], -x[2]),
        )
        if weak_maps:
            wm_str = ", ".join(f"{m} ({w}/{t}, {pct}%)" for m, w, t, pct in weak_maps[:5])
            out.append(f"- **低胜率地图**：{wm_str}")
    return "\n".join(out)


def sync_from_downloads(dest_dir: Path, downloads_dir: Path | None = None) -> list[Path]:
    """Move arknova_*.txt files from browser Downloads folder into dest_dir."""
    src_dir = downloads_dir or (Path.home() / "Downloads")
    if not src_dir.exists():
        return []
    dest_dir.mkdir(parents=True, exist_ok=True)
    moved: list[Path] = []
    for f in sorted(src_dir.glob("arknova_*.txt")):
        target = dest_dir / f.name
        if target.exists():
            # Overwrite only if newly downloaded file is larger/newer
            if f.stat().st_mtime > target.stat().st_mtime:
                shutil.move(str(f), str(target))
                moved.append(target)
            else:
                f.unlink(missing_ok=True)
        else:
            shutil.move(str(f), str(target))
            moved.append(target)
    return moved


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse BGA Ark Nova replay text logs.")
    parser.add_argument("input_path", nargs="?", help="Path to a .txt log file, directory of .txt files, or '-' for stdin")
    parser.add_argument("--player", help="Filter output to a specific player name")
    parser.add_argument("--format", choices=["md", "json"], default="md", help="Output format")
    parser.add_argument("--db", help="Path to cards_db.json")
    parser.add_argument("--out", help="Optional output file path")
    parser.add_argument(
        "--lookup",
        help="Comma-separated card names to look up in cards_db.json with full bilingual metadata",
    )
    parser.add_argument(
        "--sync-downloads",
        action="store_true",
        help="Auto-move arknova_*.txt from ~/Downloads into input_path (when input_path is a directory) before parsing",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    db_path = Path(args.db) if args.db else (script_dir.parent / "data" / "cards_db.json")
    if not db_path.exists():
        print(f"ERROR: cards_db.json not found at {db_path}. Run build_cards_db.py first.", file=sys.stderr)
        sys.exit(1)

    db = CardDB(db_path)

    if args.lookup:
        sys.stdout.reconfigure(encoding="utf-8")
        for cname in split_card_list(args.lookup):
            print(db.format_card(cname, with_meta=True))
        if not args.input_path:
            return
    elif not args.input_path:
        parser.error("Provide input_path or --lookup.")

    if args.input_path == "-":
        text = sys.stdin.read()
        parsed_list = [parse_single_log(text, db, "<stdin>")]
    else:
        p = Path(args.input_path)
        if args.sync_downloads and (p.is_dir() or not p.exists()):
            moved = sync_from_downloads(p)
            if moved:
                print(f"[sync] Moved {len(moved)} file(s) from Downloads into {p}: {[m.name for m in moved]}", file=sys.stderr)
        if p.is_dir():
            files = sorted(p.glob("*.txt"))
            if not files:
                print(f"ERROR: No .txt files found in {p}", file=sys.stderr)
                sys.exit(1)
            parsed_list = [parse_single_log(f.read_text(encoding="utf-8-sig", errors="replace"), db, str(f)) for f in files]
        else:
            parsed_list = [parse_single_log(p.read_text(encoding="utf-8-sig", errors="replace"), db, str(p))]

    if args.format == "json":
        if args.player:
            for g in parsed_list:
                gap = compute_loss_gap(g, args.player)
                if gap:
                    g["loss_gap"] = gap
        payload = parsed_list[0] if len(parsed_list) == 1 else {"games": parsed_list}
        output = json.dumps(payload, ensure_ascii=False, indent=2)
    else:
        if len(parsed_list) == 1:
            output = render_markdown(parsed_list[0], target_player=args.player)
        else:
            valid_games = [g for g in parsed_list if g.get("players")]
            parts = [render_batch_summary(parsed_list, target_player=args.player)]
            for g in valid_games:
                parts.append("\n---\n" + render_markdown(g, target_player=args.player))
            output = "\n".join(parts)

    if args.out:
        Path(args.out).write_text(output, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(output)


if __name__ == "__main__":
    main()
