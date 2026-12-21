#!/usr/bin/env python3
"""
Fetch and compile Ark Nova card & map data from Ender-Wiggin2019/Next-Ark-Nova-Cards
into a clean local JSON database (data/cards_db.json) with English & zh-CN names.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

REPO_RAW_BASE = "https://raw.githubusercontent.com/Ender-Wiggin2019/Next-Ark-Nova-Cards/main/"
SOURCE_FILES = [
    "src/data/Animals.ts",
    "src/data/Sponsors.ts",
    "src/data/Projects.ts",
    "src/data/EndGames.ts",
    "src/data/MapBoards.ts",
    "src/data/AlternativeMapBoards.ts",
    "public/locales/en/common.json",
    "public/locales/zh-CN/common.json",
]


def normalize_name(name: str) -> str:
    """Normalize a card name for case-insensitive / punctuation-tolerant lookup."""
    s = name.strip().lower()
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("-", " ")
    s = re.sub(r"[^a-z0-9' ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def strip_ts_comments(text: str) -> str:
    """Remove // and /* */ comments while preserving string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str: str | None = None
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_str = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def extract_top_level_objects(ts_text: str, export_var: str) -> list[str]:
    """Extract top-level {...} object literals from an exported TS array."""
    clean = strip_ts_comments(ts_text)
    m = re.search(rf"export\s+const\s+{re.escape(export_var)}\b[^=]*=\s*\[", clean)
    if not m:
        return []
    i = m.end()
    n = len(clean)
    objs: list[str] = []
    depth = 0
    start = -1
    in_str: str | None = None
    while i < n:
        ch = clean[i]
        if in_str:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_str = ch
            i += 1
            continue
        if ch == "]" and depth == 0:
            break
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start != -1:
                objs.append(clean[start : i + 1])
                start = -1
        i += 1
    return objs


def extract_str(obj: str, key: str) -> str | None:
    m = re.search(rf"\b{key}\s*:\s*(['\"])((?:\\.|(?!\1).)*)\1", obj)
    if not m:
        return None
    return m.group(2).replace("\\'", "'").replace('\\"', '"')


def extract_num(obj: str, key: str) -> int | None:
    m = re.search(rf"\b{key}\s*:\s*(-?\d+)\b", obj)
    return int(m.group(1)) if m else None


def extract_bool(obj: str, key: str) -> bool | None:
    m = re.search(rf"\b{key}\s*:\s*(true|false)\b", obj)
    if not m:
        return None
    return m.group(1) == "true"


def extract_enum_val(obj: str, key: str) -> str | None:
    m = re.search(rf"\b{key}\s*:\s*[A-Za-z_]\w*\.([A-Za-z0-9_]+)", obj)
    return m.group(1) if m else None


def extract_array_enums(obj: str, key: str) -> list[str]:
    m = re.search(rf"\b{key}\s*:\s*\[([^\]]*)\]", obj, re.S)
    if not m:
        return []
    return re.findall(r"[A-Za-z_]\w*\.([A-Za-z0-9_]+)", m.group(1))


def extract_abilities(obj: str, key: str) -> list[str]:
    m = re.search(rf"\b{key}\s*:\s*\[([^\]]*)\]", obj, re.S)
    if not m:
        return []
    found = re.findall(r"new\s+Ability\(\s*KeyWord\.([A-Za-z0-9_]+)(?:\s*,\s*([^)]+))?\)", m.group(1))
    res = []
    for kw, arg in found:
        arg = (arg or "").strip()
        res.append(f"{kw}({arg})" if arg else kw)
    return res


def extract_special_enclosures(obj: str) -> list[str]:
    m = re.search(r"\bspecialEnclosures\s*:\s*\[([^\]]*)\]", obj, re.S)
    if not m:
        return []
    found = re.findall(
        r"new\s+SpecialEnclosure\(\s*SpecialEnclosureType\.([A-Za-z0-9_]+)\s*,\s*(\d+)\s*\)",
        m.group(1),
    )
    return [f"{t}({sz})" for t, sz in found]


def resolve_i18n(locale: dict[str, Any], key: str | None) -> str | None:
    if not key:
        return None
    if key in locale and isinstance(locale[key], str):
        return locale[key]
    parts = key.split(".")
    cur: Any = locale
    for p in parts:
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            return None
    return cur if isinstance(cur, str) else None


def fetch_or_read(rel_path: str, cache_dir: Path | None) -> str:
    if cache_dir is not None:
        cached = cache_dir / rel_path.replace("/", "__")
        if cached.exists():
            return cached.read_text(encoding="utf-8")
    url = REPO_RAW_BASE + rel_path
    req = urllib.request.Request(url, headers={"User-Agent": "bga-ark-nova-review/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        text = resp.read().decode("utf-8")
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / rel_path.replace("/", "__")).write_text(text, encoding="utf-8")
    return text


def build_database(out_path: Path, cache_dir: Path | None = None) -> dict[str, Any]:
    raw = {p: fetch_or_read(p, cache_dir) for p in SOURCE_FILES}
    en_loc = json.loads(raw["public/locales/en/common.json"])
    zh_loc = json.loads(raw["public/locales/zh-CN/common.json"])

    # Case-insensitive fallback lookup into locales
    zh_ci = {normalize_name(k): v for k, v in zh_loc.items() if isinstance(v, str)}
    en_ci = {normalize_name(k): v for k, v in en_loc.items() if isinstance(v, str)}

    def lookup_zh(name: str) -> str:
        return resolve_i18n(zh_loc, name) or zh_ci.get(normalize_name(name)) or name

    def lookup_en(name: str) -> str:
        return resolve_i18n(en_loc, name) or en_ci.get(normalize_name(name)) or name

    cards: list[dict[str, Any]] = []

    # 1. Animals
    for obj in extract_top_level_objects(raw["src/data/Animals.ts"], "AnimalsData"):
        name = extract_str(obj, "name")
        cid = extract_str(obj, "id")
        if not name or not cid:
            continue
        cards.append(
            {
                "id": cid,
                "category": "animal",
                "name_en": lookup_en(name),
                "name_raw": name,
                "name_zh": lookup_zh(name),
                "price": extract_num(obj, "price") or 0,
                "size": extract_num(obj, "size") or 0,
                "rock": extract_num(obj, "rock") or 0,
                "water": extract_num(obj, "water") or 0,
                "appeal": extract_num(obj, "appeal") or 0,
                "conservation": extract_num(obj, "conservationPoint") or 0,
                "reputation": extract_num(obj, "reputation") or 0,
                "tags": extract_array_enums(obj, "tags"),
                "requirements": extract_array_enums(obj, "requirements"),
                "abilities": extract_abilities(obj, "abilities"),
                "reef_effects": extract_abilities(obj, "reefDwellerEffect"),
                "special_enclosures": extract_special_enclosures(obj),
                "wave": bool(extract_bool(obj, "wave")),
                "source": extract_enum_val(obj, "source") or "BASE",
            }
        )

    # 2. Sponsors
    for obj in extract_top_level_objects(raw["src/data/Sponsors.ts"], "SponsorsData"):
        name = extract_str(obj, "name")
        cid = extract_str(obj, "id")
        if not name or not cid:
            continue
        effect_descs = re.findall(r"effectDesc\s*:\s*['\"]([^'\"]+)['\"]", obj)
        effects_zh = [resolve_i18n(zh_loc, k) for k in effect_descs if resolve_i18n(zh_loc, k)]
        effects_en = [resolve_i18n(en_loc, k) for k in effect_descs if resolve_i18n(en_loc, k)]
        cards.append(
            {
                "id": cid,
                "category": "sponsor",
                "name_en": lookup_en(name),
                "name_raw": name,
                "name_zh": lookup_zh(name),
                "strength": extract_num(obj, "strength") or 0,
                "rock": extract_num(obj, "rock") or 0,
                "water": extract_num(obj, "water") or 0,
                "appeal": extract_num(obj, "appeal") or 0,
                "conservation": extract_num(obj, "conservationPoint") or 0,
                "reputation": extract_num(obj, "reputation") or 0,
                "tags": extract_array_enums(obj, "tags"),
                "requirements": extract_array_enums(obj, "requirements"),
                "effects_en": effects_en,
                "effects_zh": effects_zh,
                "source": extract_enum_val(obj, "source") or "BASE",
            }
        )

    # 3. Conservation Projects
    for obj in extract_top_level_objects(raw["src/data/Projects.ts"], "ProjectsData"):
        name = extract_str(obj, "name")
        cid = extract_str(obj, "id")
        if not name or not cid:
            continue
        cards.append(
            {
                "id": cid,
                "category": "project",
                "name_en": lookup_en(name),
                "name_raw": name,
                "name_zh": lookup_zh(name),
                "project_type": extract_enum_val(obj, "type") or "BASE",
                "tag": extract_enum_val(obj, "tag"),
                "source": extract_enum_val(obj, "source") or "BASE",
            }
        )

    # 4. EndGame Scoring Cards
    for obj in extract_top_level_objects(raw["src/data/EndGames.ts"], "EndGameData"):
        name = extract_str(obj, "name")
        cid = extract_str(obj, "id")
        if not name or not cid:
            continue
        desc_key = extract_str(obj, "effectDesc")
        cards.append(
            {
                "id": cid,
                "category": "endgame",
                "name_en": lookup_en(name),
                "name_raw": name,
                "name_zh": lookup_zh(name),
                "desc_en": resolve_i18n(en_loc, desc_key) or "",
                "desc_zh": resolve_i18n(zh_loc, desc_key) or "",
                "source": extract_enum_val(obj, "source") or "BASE",
            }
        )

    # 5. Maps
    maps: dict[str, dict[str, Any]] = {}
    for file_key, var_name in [
        ("src/data/MapBoards.ts", "MapBoards"),
        ("src/data/AlternativeMapBoards.ts", "AlternativeMapBoards"),
    ]:
        for obj in extract_top_level_objects(raw[file_key], var_name):
            mid = extract_str(obj, "id")
            name_key = extract_str(obj, "name")
            if not mid:
                continue
            desc_keys = re.findall(r"['\"](maps\.[^'\"]+)['\"]", obj)
            desc_keys = [k for k in desc_keys if k != name_key]
            maps[mid.lower()] = {
                "id": mid,
                "name_en": resolve_i18n(en_loc, name_key) or mid,
                "name_zh": resolve_i18n(zh_loc, name_key) or mid,
                "desc_en": [resolve_i18n(en_loc, k) or k for k in desc_keys],
                "desc_zh": [resolve_i18n(zh_loc, k) or k for k in desc_keys],
                "source": extract_enum_val(obj, "cardSource") or "BASE",
            }

    # Build lookup index
    by_norm_name: dict[str, int] = {}
    for idx, card in enumerate(cards):
        for cand in (card["name_raw"], card["name_en"]):
            n = normalize_name(cand)
            if n and n not in by_norm_name:
                by_norm_name[n] = idx

    # Add helpful aliases (e.g. BGA short project names like "Americas" -> "AMERICAS" or "BREEDING PROGRAM")
    db = {
        "source_repo": "Ender-Wiggin2019/Next-Ark-Nova-Cards",
        "counts": {
            "total_cards": len(cards),
            "animals": sum(1 for c in cards if c["category"] == "animal"),
            "sponsors": sum(1 for c in cards if c["category"] == "sponsor"),
            "projects": sum(1 for c in cards if c["category"] == "project"),
            "endgames": sum(1 for c in cards if c["category"] == "endgame"),
            "maps": len(maps),
        },
        "cards": cards,
        "maps": maps,
        "name_index": by_norm_name,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    return db


def main() -> None:
    script_dir = Path(__file__).resolve().parent
    default_out = script_dir.parent / "data" / "cards_db.json"
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_out
    cache_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    db = build_database(out_path, cache_dir)
    print(f"Built {out_path}")
    print(json.dumps(db["counts"], indent=2))


if __name__ == "__main__":
    main()
