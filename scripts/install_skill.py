#!/usr/bin/env python3
"""
Sync this repository into the user's global Antigravity skills directory:
  ~/.gemini/config/skills/bga-ark-nova-review
"""

from __future__ import annotations

import shutil
from pathlib import Path


def install_skill(repo_root: Path, dest_root: Path) -> list[str]:
    copied: list[str] = []
    mapping = [
        ("SKILL.md", "SKILL.md"),
        ("scripts/parse_bga_log.py", "scripts/parse_bga_log.py"),
        ("scripts/build_cards_db.py", "scripts/build_cards_db.py"),
        ("data/cards_db.json", "data/cards_db.json"),
        ("references/review-framework.md", "references/review-framework.md"),
        ("references/wanghouxiong-guide.md", "references/wanghouxiong-guide.md"),
        ("bookmarklets/install.html", "resources/install_bookmarklets.html"),
    ]
    for src_rel, dst_rel in mapping:
        src = repo_root / src_rel
        if not src.exists():
            raise FileNotFoundError(f"Missing source asset: {src}")
        dst = dest_root / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(f"{src_rel} -> {dst}")
    return copied


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    dest_root = Path.home() / ".gemini" / "config" / "skills" / "bga-ark-nova-review"
    copied = install_skill(repo_root, dest_root)
    print(f"[OK] Synced {len(copied)} files into {dest_root}")
    for line in copied:
        print("  ", line)


if __name__ == "__main__":
    main()
