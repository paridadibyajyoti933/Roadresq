"""Back up, verify and restore the SQLite database and the citizen media.

  python scripts/backup.py backup  --to backups/2027-01-31        (works while the app runs)
  python scripts/backup.py verify  backups/2027-01-31
  python scripts/backup.py restore backups/2027-01-31 --to restored

The manifest holds a SHA-256 chain over the append-only record: each event's hash includes the one before, so a changed,
missing or reordered event changes the final value. Keep a copy of the manifest elsewhere: whoever can edit both can hide a change.
A backup contains the full case record and photos: protect it like the live system.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB, MANIFEST, MEDIA = "roadresq.db", "manifest.json", "uploads"


def chain(con: sqlite3.Connection, first: int | None = None) -> tuple[int, str]:
    """(events, final hash) of the record, or of its first events only."""
    n, h = 0, ""
    for row in con.execute("SELECT * FROM incident_events ORDER BY id LIMIT ?", (-1 if first is None else first,)):
        h = hashlib.sha256((h + json.dumps(row, ensure_ascii=False)).encode()).hexdigest()
        n += 1
    return n, h


def _media(folder: Path) -> dict[str, str]:
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.glob("*")) if f.is_file()} if folder.exists() else {}


def describe(db: Path, media: Path) -> dict:
    con = sqlite3.connect(db)
    try:
        tables = [t for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        n, h = chain(con)
        return {"events": n, "chain_sha256": h, "rows": {t: con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in tables},
                "media": _media(media)}
    finally:
        con.close()


def problems(folder: Path) -> list[str]:
    want = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    con = sqlite3.connect(folder / DB)
    try:
        out = [f"integrity check: {r[0]}" for r in con.execute("PRAGMA integrity_check") if r[0] != "ok"]
        out += [f"broken reference in {r[0]}" for r in con.execute("PRAGMA foreign_key_check")]
        guards = {n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        out += [f"append-only guard missing: {t}" for t in ("incident_events_no_update", "incident_events_no_delete") if t not in guards]
    finally:
        con.close()
    have = describe(folder / DB, folder / MEDIA)
    return out + [f"{k} differs from the manifest" for k in have if have[k] != want[k]]


def _new(folder: Path) -> Path:
    if folder.exists() and any(folder.iterdir()):
        raise SystemExit(f"{folder} is not empty: choose a new folder, nothing is overwritten")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def backup(db: Path, media: Path, to: Path) -> dict:
    if not db.exists():
        raise SystemExit(f"No database at {db}")
    _new(to)
    src, dst = sqlite3.connect(db), sqlite3.connect(to / DB)
    try:
        src.backup(dst)  # a consistent copy, also while the app writes
        dst.execute("PRAGMA journal_mode=DELETE")  # one file, no -wal beside it
    finally:
        src.close()
        dst.close()
    if media.exists():
        shutil.copytree(media, to / MEDIA)
    doc = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **describe(to / DB, to / MEDIA)}
    (to / MANIFEST).write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return doc


def restore(folder: Path, to: Path) -> None:
    if bad := problems(folder):
        raise SystemExit("Backup is damaged, nothing restored: " + "; ".join(bad))
    _new(to)
    shutil.copytree(folder, to, dirs_exist_ok=True)
    if bad := problems(to):
        raise SystemExit("Restored copy differs: " + "; ".join(bad))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    b, v, r = (sub.add_parser(x) for x in ("backup", "verify", "restore"))
    b.add_argument("--to", type=Path, required=True)
    for p in (v, r):
        p.add_argument("folder", type=Path)
    r.add_argument("--to", type=Path, required=True)
    a = ap.parse_args()
    if a.do == "backup":
        sys.path.insert(0, str(ROOT / "backend"))
        from app.config import settings
        if not settings.database_url.startswith("sqlite:///"):
            raise SystemExit("Only SQLite is supported; use the database's own tools")
        doc = backup(Path(settings.database_url.removeprefix("sqlite:///")), settings.media_dir, a.to)
        print(f"Backed up to {a.to}: {doc['events']} events, chain {doc['chain_sha256'][:16]}, {len(doc['media'])} media files")
    elif a.do == "verify":
        bad = problems(a.folder)
        print("DAMAGED: " + "; ".join(bad) if bad else "OK: integrity, references, append-only guards and hash chain")
        return 1 if bad else 0
    else:
        restore(a.folder, a.to)
        print(f"Restored and verified in {a.to}. Start the API with DATABASE_URL=sqlite:///{(a.to / DB).resolve().as_posix()} "
              f"and MEDIA_DIR={(a.to / MEDIA).resolve().as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
