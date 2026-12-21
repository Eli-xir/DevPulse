from datetime import datetime, timezone

from devpulse.tools.datetime_tool import get_datetime
from devpulse.tools.notes import NotesStore, manage_notes


def test_datetime_in_karachi():
    fixed = datetime(2026, 12, 21, 13, 0, tzinfo=timezone.utc)
    r = get_datetime("Pakistan", now=fixed)
    assert r["timezone"] == "Asia/Karachi"
    assert r["date"] == "2026-12-21"
    assert r["time"] == "18:00:00"
    assert r["weekday"] == "Monday"
    assert r["day_of_month"] == 21 and r["days_in_month"] == 31


def test_datetime_leap_february():
    r = get_datetime("UTC", now=datetime(2028, 2, 10, tzinfo=timezone.utc))
    assert r["days_in_month"] == 29


def test_datetime_unknown_zone():
    assert "error" in get_datetime("Mars/Olympus_Mons")


def test_notes_lifecycle(tmp_path):
    store = NotesStore(tmp_path / "notes.json")
    saved = manage_notes("save", title="AI news", content="Agents everywhere", tags=["AI"], store=store)
    note_id = saved["note"]["id"]

    assert manage_notes("list", store=store)["count"] == 1
    assert manage_notes("search", query="agents", store=store)["count"] == 1
    assert manage_notes("search", query="ai", store=store)["count"] == 1  # tag match
    assert manage_notes("search", query="blockchain", store=store)["count"] == 0

    assert manage_notes("delete", note_id=note_id, store=store)["status"] == "deleted"
    assert manage_notes("list", store=store)["count"] == 0
    assert "error" in manage_notes("delete", note_id=note_id, store=store)


def test_notes_validation(tmp_path):
    store = NotesStore(tmp_path / "notes.json")
    assert "error" in manage_notes("save", title="", content="x", store=store)
    assert "error" in manage_notes("delete", store=store)
    assert "error" in manage_notes("explode", store=store)
