"""Notes manager tool: save, list, search and delete notes in a local JSON file."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

REDIS_KEY = "devpulse:notes"


def _default_path() -> Path:
    if os.getenv("DEVPULSE_NOTES_PATH"):
        return Path(os.environ["DEVPULSE_NOTES_PATH"])
    # Serverless platforms (Vercel) only allow writes under /tmp.
    if os.getenv("VERCEL"):
        return Path("/tmp/devpulse-notes.json")
    return Path("data/notes.json")


def _redis_config() -> tuple[str, str] | None:
    """Upstash Redis REST credentials, if configured (Vercel's Upstash integration
    sets KV_REST_API_URL / KV_REST_API_TOKEN automatically)."""
    url = os.getenv("UPSTASH_REDIS_REST_URL") or os.getenv("KV_REST_API_URL")
    token = os.getenv("UPSTASH_REDIS_REST_TOKEN") or os.getenv("KV_REST_API_TOKEN")
    return (url.rstrip("/"), token) if url and token else None


class NotesStore:
    """Stores all notes as one JSON list: in Upstash Redis when configured
    (persistent on serverless hosts), otherwise in a local JSON file."""

    def __init__(self, path: str | Path | None = None, redis: tuple[str, str] | None = None):
        explicit = path is not None or redis is not None
        self.path = Path(path) if path else _default_path()
        self.redis = redis if explicit else _redis_config()

    @property
    def backend(self) -> str:
        return "redis" if self.redis else "file"

    def _redis(self, *command: str):
        url, token = self.redis
        resp = requests.post(
            url, json=list(command), headers={"Authorization": f"Bearer {token}"}, timeout=10
        )
        resp.raise_for_status()
        return resp.json().get("result")

    # --- storage ---------------------------------------------------------
    def _load(self) -> list[dict]:
        if self.redis:
            raw = self._redis("GET", REDIS_KEY)
            try:
                data = json.loads(raw) if raw else []
            except json.JSONDecodeError:
                data = []
            return data if isinstance(data, list) else []
        if not self.path.exists():
            return []
        try:
            with self.path.open(encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save(self, notes: list[dict]) -> None:
        if self.redis:
            self._redis("SET", REDIS_KEY, json.dumps(notes, ensure_ascii=False))
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temp file and rename, so a crash never leaves a half-written file.
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(notes, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    # --- operations ------------------------------------------------------
    def save(self, title: str, content: str, tags: list[str] | None = None) -> dict:
        if not (title or "").strip() or not (content or "").strip():
            return {"error": "Both 'title' and 'content' are required to save a note."}
        note = {
            "id": uuid.uuid4().hex[:8],
            "title": title.strip(),
            "content": content.strip(),
            "tags": [t.strip().lower() for t in (tags or []) if t.strip()],
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        notes = self._load()
        notes.append(note)
        self._save(notes)
        return {"status": "saved", "note": note}

    def list(self, limit: int = 20) -> dict:
        notes = self._load()
        recent = list(reversed(notes))[: max(1, limit)]
        return {
            "count": len(notes),
            "notes": [
                {k: n[k] for k in ("id", "title", "tags", "created_at")} for n in recent
            ],
        }

    def search(self, query: str) -> dict:
        q = (query or "").strip().lower()
        if not q:
            return {"error": "A 'query' is required to search notes."}
        matches = [
            n
            for n in self._load()
            if q in n["title"].lower() or q in n["content"].lower() or q in n["tags"]
        ]
        return {"query": query, "count": len(matches), "notes": matches}

    def delete(self, note_id: str) -> dict:
        notes = self._load()
        remaining = [n for n in notes if n["id"] != note_id]
        if len(remaining) == len(notes):
            return {"error": f"No note with id '{note_id}'."}
        self._save(remaining)
        return {"status": "deleted", "id": note_id}


_store: NotesStore | None = None


def _get_store() -> NotesStore:
    # Created lazily so .env / platform variables are loaded first.
    global _store
    if _store is None:
        _store = NotesStore()
    return _store


def manage_notes(
    action: str,
    title: str | None = None,
    content: str | None = None,
    tags: list[str] | None = None,
    query: str | None = None,
    note_id: str | None = None,
    store: NotesStore | None = None,
) -> dict:
    store = store or _get_store()
    action = (action or "").lower()
    if action == "save":
        return store.save(title or "", content or "", tags)
    if action == "list":
        return store.list()
    if action == "search":
        return store.search(query or "")
    if action == "delete":
        if not note_id:
            return {"error": "'note_id' is required to delete a note. List or search first."}
        return store.delete(note_id)
    return {"error": f"Unknown action '{action}'. Use save, list, search or delete."}


SCHEMA = {
    "type": "function",
    "function": {
        "name": "notes_manager",
        "description": (
            "Manage the user's personal notes. Actions: 'save' (needs title and content, "
            "optional tags), 'list' (most recent first), 'search' (needs query; matches "
            "title, content or tag) and 'delete' (needs note_id from list/search)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["save", "list", "search", "delete"]},
                "title": {"type": "string", "description": "Note title (for save)"},
                "content": {"type": "string", "description": "Note body (for save)"},
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional tags (for save)",
                },
                "query": {"type": "string", "description": "Search text (for search)"},
                "note_id": {"type": "string", "description": "Note id (for delete)"},
            },
            "required": ["action"],
        },
    },
}

run = manage_notes
