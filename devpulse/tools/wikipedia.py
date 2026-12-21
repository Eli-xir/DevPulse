"""Wikipedia tool: background knowledge on a concept, via the public Wikipedia API."""

from __future__ import annotations

from urllib.parse import quote

import requests

SEARCH_URL = "https://en.wikipedia.org/w/api.php"
SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
HEADERS = {"User-Agent": "DevPulse/1.0 (https://github.com/Eli-xir/DevPulse)"}
TIMEOUT = 20


def _best_title(query: str) -> str | None:
    resp = requests.get(
        SEARCH_URL,
        params={
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": 1,
            "format": "json",
        },
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    hits = resp.json().get("query", {}).get("search", [])
    return hits[0]["title"] if hits else None


def wikipedia_lookup(query: str) -> dict:
    if not (query or "").strip():
        return {"error": "A 'query' is required."}
    try:
        title = _best_title(query)
        if not title:
            return {"query": query, "error": "No Wikipedia article found."}
        resp = requests.get(
            SUMMARY_URL.format(title=quote(title.replace(" ", "_"), safe="")),
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        return {"query": query, "error": f"Wikipedia request failed: {exc}"}

    return {
        "query": query,
        "title": data.get("title", title),
        "description": data.get("description"),
        "summary": data.get("extract"),
        "url": data.get("content_urls", {}).get("desktop", {}).get("page"),
    }


SCHEMA = {
    "type": "function",
    "function": {
        "name": "wikipedia_lookup",
        "description": (
            "Look up background knowledge on a concept, technology or term on Wikipedia. "
            "Returns the article title, a summary and its URL."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The concept to look up, e.g. 'Retrieval-augmented generation'",
                }
            },
            "required": ["query"],
        },
    },
}

run = wikipedia_lookup
