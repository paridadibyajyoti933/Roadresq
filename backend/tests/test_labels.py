"""Label tidy (docs/labels.md): one prototype notice with "dial 112" per screen; camera and [DEMO] labels stay.

No browser test runner in this repo, so screen checks read the source: every screen is rendered as `{page}` inside
the one App shell, and the shell holds the only notice and the only footer. Checked in Chrome as well (STATUS.md).
"""
from __future__ import annotations

import re
from pathlib import Path

from app.services import alerts

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "frontend" / "src"
NOTICE = "Prototype. Data is simulated. In an emergency, dial 112."
SCREENS = {"login": "Login", "operator": "Dashboard", "camera": "Cameras", "admin": "Admin", "crew": "Responder",
           "hospital desk": "Hospital", "SOS": "PublicSOS", "Help": "Help"}


def _app() -> str:
    return (SRC / "App.tsx").read_text(encoding="utf-8")


def _ui_files() -> dict[str, str]:
    return {str(p.relative_to(SRC)): p.read_text(encoding="utf-8") for p in SRC.rglob("*.tsx")}


def test_every_screen_renders_inside_the_shell_with_one_notice_and_one_footer():
    app = _app()
    routing, shell = app.split("let page;")[1].split("return (", 1)
    for screen, comp in SCREENS.items():
        assert re.search(rf"<{comp}[\s/>]", routing), f"{screen} screen is not routed through the App shell"
    assert shell.count("{page}") == 1
    assert shell.count(NOTICE) == 1 and shell.count("<footer") == 1
    footer = shell.split("<footer", 1)[1].split("</footer>", 1)[0]
    assert NOTICE in footer and "{page}" not in footer  # shown once, outside every screen's own content


def test_no_screen_repeats_the_notice_or_the_old_banner():
    for name, text in _ui_files().items():
        assert "SIMULATED DEMO / SYNTHETIC DATA" not in text, name
        assert 'className="banner"' not in text, name
        if name != "App.tsx":  # other footers (camera clip credits) must not repeat the 112 line
            assert all("112" not in f for f in re.findall(r"<footer.*?</footer>", text, re.S)), name
        assert NOTICE not in text or name == "App.tsx", name
        assert "Simulated demo." not in text, name
    assert ".banner" not in (SRC / "styles" / "app.css").read_text(encoding="utf-8")


def test_notice_is_one_line_and_passes_aa_in_both_themes():
    css = (SRC / "styles" / "app.css").read_text(encoding="utf-8")
    assert re.search(r"footer \.notice \{[^}]*white-space: nowrap", css)
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from contrast_table import table
    rows = {r[0]: r for r in table()[0]}
    assert min(rows["Prototype notice (footer)"][1:3]) >= 4.5


def test_landing_page_has_footer_line_and_no_banner():
    html = (ROOT / "frontend" / "public" / "welcome.html").read_text(encoding="utf-8")
    assert 'class="banner"' not in html
    footer = html.split("<footer>", 1)[1].split("</footer>", 1)[0]
    assert html.count("Prototype with simulated data. In a real emergency, dial 112.") == 1
    assert "Prototype with simulated data. In a real emergency, dial 112." in footer
    assert "Example case, simulated data" in html


def test_camera_view_keeps_its_permanent_label(client, op):
    for c in client.get("/api/cameras", headers=op).json():
        assert c["label"] == "SIMULATED FEED, recorded clip"
    cams = (SRC / "pages" / "Cameras.tsx").read_text(encoding="utf-8")
    assert '<span className="feed-label">{c.label}</span>' in cams  # drawn on every feed tile, no condition


def test_outbound_messages_start_with_demo():
    assert alerts.PREFIX == "[DEMO]"
    for i in (1, 42, 9999):
        assert alerts.text_for(i).startswith("[DEMO] ")
