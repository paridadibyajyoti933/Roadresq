"""Backup and restore: the restored record is identical, and any change to a backup is found."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

from app.db import engine
from tests.conftest import new_incident

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import backup as b  # noqa: E402


@pytest.fixture()
def saved(client, op, tmp_path):
    for _ in range(3):
        new_incident(client, op)
    media = tmp_path / "media"
    media.mkdir()
    (media / "photo.jpg").write_bytes(b"\xff\xd8\xff test")
    doc = b.backup(Path(engine.url.database), media, tmp_path / "copy")
    assert doc["events"] >= 3 and doc["rows"]["incidents"] == 3 and list(doc["media"]) == ["photo.jpg"]
    return tmp_path


def test_restore_gives_the_same_record_and_overwrites_nothing(saved):
    b.restore(saved / "copy", saved / "new")
    assert b.problems(saved / "new") == []
    with pytest.raises(SystemExit, match="not empty"):
        b.restore(saved / "copy", saved / "new")


@pytest.mark.parametrize("change", [
    "UPDATE incident_events SET note='edited' WHERE id=2", "DELETE FROM incident_events WHERE id=1", "UPDATE incidents SET lat=lat"])
def test_a_changed_record_is_found(saved, change):
    con = sqlite3.connect(saved / "copy" / b.DB)
    con.execute("DROP TRIGGER incident_events_no_update")
    con.execute("DROP TRIGGER incident_events_no_delete")
    con.execute(change)
    con.commit()
    con.close()
    bad = b.problems(saved / "copy")
    assert any("guard missing" in x for x in bad)
    assert any("chain_sha256" in x for x in bad) == ("incident_events" in change)
    with pytest.raises(SystemExit, match="nothing restored"):
        b.restore(saved / "copy", saved / "new")
