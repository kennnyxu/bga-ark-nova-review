#!/usr/bin/env python3
"""
Build bookmarklets/install.html from modular JS sources in bookmarklets/src/.

- Safely strips /* ... */ block comments while preserving string literals.
- Collapses newlines so javascript:... URIs remain valid across browsers.
- Validates both source JS and compiled single-line bookmarklet payloads with Node.js (if available).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path


def strip_block_comments_safe(code: str) -> str:
    """Strip /* ... */ comments while leaving string literals untouched."""
    out: list[str] = []
    i = 0
    n = len(code)
    in_str: str | None = None
    while i < n:
        ch = code[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(code[i + 1])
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
        if ch == "/" and i + 1 < n and code[i + 1] == "*":
            end = code.find("*/", i + 2)
            if end == -1:
                break
            out.append(" ")
            i = end + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def minify_for_bookmarklet(code: str) -> str:
    """Convert comment-free JS to a safe single-line string (preserving string contents)."""
    no_comments = strip_block_comments_safe(code)
    out: list[str] = []
    i = 0
    n = len(no_comments)
    in_str: str | None = None
    prev_ws = False
    while i < n:
        ch = no_comments[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(no_comments[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_str = ch
            prev_ws = False
            out.append(ch)
            i += 1
            continue
        if ch in (" ", "\t", "\r", "\n"):
            if not prev_ws:
                out.append(" ")
                prev_ws = True
            i += 1
            continue
        prev_ws = False
        out.append(ch)
        i += 1
    return "".join(out).strip()


def validate_js_with_node(label: str, code: str) -> None:
    node = shutil.which("node")
    if not node:
        print(f"[WARN] node not found; skipped syntax check for {label}")
        return
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        tf_path = Path(tf.name)
    try:
        res = subprocess.run([node, "--check", str(tf_path)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"JS syntax error in {label}:\n{res.stderr}")
    finally:
        tf_path.unlink(missing_ok=True)


def build_href(src_path: Path) -> str:
    raw = src_path.read_text(encoding="utf-8")
    validate_js_with_node(src_path.name, raw)
    single_line = minify_for_bookmarklet(raw)
    if re.search(r"[\r\n]", single_line):
        raise RuntimeError(f"Minified bookmarklet still contains newlines: {src_path.name}")
    validate_js_with_node(f"{src_path.name} (minified)", single_line)
    return "javascript:" + urllib.parse.quote(single_line, safe="!~*'()")


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    bm_dir = root / "bookmarklets"
    template_path = bm_dir / "template.html"
    out_path = bm_dir / "install.html"

    archive_href = build_href(bm_dir / "src" / "archive_losses.js")
    export_href = build_href(bm_dir / "src" / "export_single.js")

    template = template_path.read_text(encoding="utf-8")
    html = (
        template
        .replace("{{ARCHIVE_LOSSES_HREF}}", archive_href)
        .replace("{{EXPORT_SINGLE_HREF}}", export_href)
    )
    if "{{ARCHIVE_LOSSES_HREF}}" in html or "{{EXPORT_SINGLE_HREF}}" in html:
        print("ERROR: Unreplaced template placeholder detected.", file=sys.stderr)
        sys.exit(1)

    out_path.write_text(html, encoding="utf-8")
    print(f"[OK] Built {out_path}")
    print(f"     archive_losses URI length: {len(archive_href)} bytes")
    print(f"     export_single  URI length: {len(export_href)} bytes")


if __name__ == "__main__":
    main()
