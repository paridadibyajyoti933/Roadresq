"""WCAG AA contrast check of every text and chip colour pair, both themes (P11a).

Reads the CSS variables from frontend/src/styles (tokens.css = light, the [data-theme=dark] block = dark),
prints failures and writes the table into docs/design.md. Exit 1 if any pair is below 4.5:1.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLES = ROOT / "frontend" / "src" / "styles"
VAR = r"--([\w-]+):\s*(#[0-9a-fA-F]{6})"

# (what, foreground, background): a value is a CSS variable name or a literal hex colour.
PAIRS = [
    ("Body text", "ink", "bg"), ("Body text on cards", "ink", "surface"), ("Muted text", "ink-2", "surface"),
    ("Muted text on page", "ink-2", "bg"), ("Link, secondary button, decision (teal)", "accent", "surface"),
    ("Primary button text", "BUTTON_TEXT", "accent"), ("Error / late text (red)", "danger", "surface"),
    ("Late chip text", "LATE_TEXT", "danger"), ("OK text", "ok", "surface"), ("Warning flag chip", "warn-ink", "warn-bg"),
    ("P1 chip", "#ffffff", "p1-chip"), ("P2 chip", "#111111", "p2"), ("P3 chip", "#ffffff", "p3"),
    ("Priority not set chip", "pnone", "surface"), ("System text (grey)", "system", "surface"),
    ("State chip", "ink", "STATE_BG"), ("Prototype notice (footer)", "ink", "surface"),
    ("Camera feed label", "#ffd166", "#000000"), ("Camera replay time", "#ffffff", "#000000"),
]
LITERALS = {"light": {"BUTTON_TEXT": "#ffffff", "LATE_TEXT": "#ffffff", "STATE_BG": "#eef1f6"},
            "dark": {"BUTTON_TEXT": "#0a0c0f", "LATE_TEXT": "#3a0907", "STATE_BG": "#1b2128"}}


def themes() -> dict[str, dict[str, str]]:
    light = dict(re.findall(VAR, (STYLES / "tokens.css").read_text(encoding="utf-8")))
    block = (STYLES / "app.css").read_text(encoding="utf-8").split("[data-theme=dark] {")[1].split("}")[0]
    return {"light": light | LITERALS["light"], "dark": light | dict(re.findall(VAR, block)) | LITERALS["dark"]}


def ratio(a: str, b: str) -> float:
    def lum(h: str) -> float:
        r, g, bl = ((c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
                    for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)))
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def table() -> tuple[list[tuple], list[tuple]]:
    t = themes()
    col = lambda theme, v: v if v.startswith("#") else t[theme][v]  # noqa: E731
    rows = [(what, *(round(ratio(col(th, fg), col(th, bg)), 2) for th in ("light", "dark")), fg, bg) for what, fg, bg in PAIRS]
    return rows, [r for r in rows if min(r[1], r[2]) < 4.5]


def main() -> int:
    rows, fails = table()
    md = ["| Pair | Light | Dark | Foreground | Background |", "|---|---|---|---|---|"]
    md += [f"| {w} | {lt:.2f} | {dk:.2f} | `{fg}` | `{bg}` |" for w, lt, dk, fg, bg in rows]
    doc = ROOT / "docs" / "design.md"
    text = doc.read_text(encoding="utf-8")
    start, end = "<!-- contrast:start -->", "<!-- contrast:end -->"
    doc.write_text(text.split(start)[0] + start + "\n" + "\n".join(md) + "\n" + end + text.split(end)[1], encoding="utf-8")
    for f in fails:
        print("FAIL", f)
    print(f"{len(rows)} pairs, {len(fails)} below 4.5:1")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
