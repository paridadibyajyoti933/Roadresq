"""Download the open-licence demo clips listed in data/cameras/clips.json (needs internet; run by hand).

Uses the Wikimedia Commons API to find the 480p transcode of each file, then saves it as
data/cameras/clips/<id>.webm. The videos are .gitignored. Licences and credits: data/cameras/LICENSES.md.
Without the clips the app shows a generated placeholder labelled "SYNTHETIC PLACEHOLDER".
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAM = ROOT / "data" / "cameras"
UA = "RoadResQ-demo-clip-fetch/1.0 (educational prototype; run by hand)"  # Wikimedia asks for a descriptive agent
API = "https://commons.wikimedia.org/w/api.php"
WANT = "480p.vp9.webm"


def get(url: str) -> bytes:
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 4:
                raise
            time.sleep(5 * (attempt + 1))  # rate limited: back off
    raise RuntimeError("unreachable")


def main() -> int:
    out = CAM / "clips"
    out.mkdir(parents=True, exist_ok=True)
    for c in json.loads((CAM / "clips.json").read_text(encoding="utf-8"))["clips"]:
        dest = out / f"{c['id']}.webm"
        if dest.exists():
            print(f"{c['id']}: already present ({dest.stat().st_size / 1e6:.1f} MB)")
            continue
        q = urllib.parse.urlencode({"action": "query", "titles": f"File:{c['commons_file']}", "prop": "videoinfo",
                                    "viprop": "derivatives", "format": "json"})
        page = next(iter(json.loads(get(f"{API}?{q}"))["query"]["pages"].values()))
        src = next(d["src"] for d in page["videoinfo"][0]["derivatives"] if d.get("transcodekey") == WANT)
        data = get(src)
        tmp = dest.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(dest)
        (out / f"{c['id']}.placeholder.webp").unlink(missing_ok=True)
        print(f"{c['id']}: {len(data) / 1e6:.1f} MB, {c['licence']}, by {c['author']} ({c['source_url']})")
        time.sleep(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
