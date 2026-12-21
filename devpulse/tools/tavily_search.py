"""Tavily web search tool: real-time results with source links."""

from __future__ import annotations

import os

import requests

TAVILY_URL = "https://api.tavily.com/search"
TIMEOUT = 30


def tavily_search(
    query: str,
    topic: str = "news",
    days: int = 7,
    max_results: int = 5,
) -> dict:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return {"error": "TAVILY_API_KEY is not set. Add it to your .env file."}
    if not (query or "").strip():
        return {"error": "A search 'query' is required."}

    payload = {
        "query": query,
        "topic": topic if topic in ("general", "news") else "general",
        "max_results": max(1, min(int(max_results), 10)),
        "include_answer": True,
    }
    if payload["topic"] == "news":
        payload["days"] = max(1, int(days))

    try:
        resp = requests.post(
            TAVILY_URL,
            json=payload,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        return {"error": f"Tavily request failed: {exc}"}

    results = [
        {
            "title": r.get("title"),
            "url": r.get("url"),
            "published_date": r.get("published_date"),
            "snippet": (r.get("content") or "")[:500],
        }
        for r in data.get("results", [])
    ]
    return {"query": query, "answer": data.get("answer"), "results": results}


SCHEMA = {
    "type": "function",
    "function": {
        "name": "tavily_search",
        "description": (
            "Search the web for real-time information and the latest news. Returns results "
            "with titles, URLs and snippets. Always cite the URLs you use."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to search for"},
                "topic": {
                    "type": "string",
                    "enum": ["news", "general"],
                    "description": "'news' for recent articles, 'general' for everything else",
                },
                "days": {
                    "type": "integer",
                    "description": "For news: how many days back to search (default 7)",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Number of results, 1-10 (default 5)",
                },
            },
            "required": ["query"],
        },
    },
}

run = tavily_search
