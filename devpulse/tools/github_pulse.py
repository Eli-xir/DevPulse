"""GitHub Pulse (custom tool): repo stats, latest release and trending repos.

This is DevPulse's domain-specific tool. Developers care about which projects
are gaining traction and how healthy a repo is, so this wraps the public
GitHub REST API into three actions:

- ``repo_stats``      stars, forks, open issues, language, last push, licence
- ``latest_release``  newest release tag, date and notes
- ``trending``        repos created recently, sorted by stars (optionally by topic/language)

Works without a token (60 requests/hour). Set GITHUB_TOKEN for 5,000/hour.
"""

from __future__ import annotations

import os
import re
from datetime import date, timedelta

import requests

API = "https://api.github.com"
TIMEOUT = 20
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def _headers() -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "DevPulse/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _get(path: str, params: dict | None = None) -> dict | list:
    resp = requests.get(f"{API}{path}", params=params, headers=_headers(), timeout=TIMEOUT)
    if resp.status_code == 404:
        raise LookupError("Not found on GitHub.")
    if resp.status_code == 403 and resp.headers.get("X-RateLimit-Remaining") == "0":
        raise RuntimeError("GitHub rate limit reached. Set GITHUB_TOKEN to raise it.")
    resp.raise_for_status()
    return resp.json()


def _normalise_repo(repo: str | None) -> str | None:
    if not repo:
        return None
    repo = repo.strip().removeprefix("https://").removeprefix("github.com/").strip("/")
    repo = repo.removesuffix(".git")
    return repo if _REPO_RE.match(repo) else None


def repo_stats(repo: str) -> dict:
    data = _get(f"/repos/{repo}")
    return {
        "repo": data["full_name"],
        "description": data.get("description"),
        "url": data["html_url"],
        "stars": data["stargazers_count"],
        "forks": data["forks_count"],
        "open_issues": data["open_issues_count"],
        "watchers": data["subscribers_count"] if "subscribers_count" in data else None,
        "language": data.get("language"),
        "topics": data.get("topics", []),
        "license": (data.get("license") or {}).get("spdx_id"),
        "created_at": data.get("created_at"),
        "last_push": data.get("pushed_at"),
        "archived": data.get("archived", False),
    }


def latest_release(repo: str) -> dict:
    data = _get(f"/repos/{repo}/releases/latest")
    return {
        "repo": repo,
        "tag": data.get("tag_name"),
        "name": data.get("name"),
        "published_at": data.get("published_at"),
        "url": data.get("html_url"),
        "notes": (data.get("body") or "")[:1500],
    }


def trending(
    topic: str | None = None,
    language: str | None = None,
    days: int = 7,
    limit: int = 5,
    today: date | None = None,
) -> dict:
    since = (today or date.today()) - timedelta(days=max(1, int(days)))
    q = [f"created:>={since.isoformat()}"]
    if topic:
        q.append(f"topic:{topic.strip().lower().replace(' ', '-')}")
    if language:
        q.append(f"language:{language.strip()}")
    query = " ".join(q)

    data = _get(
        "/search/repositories",
        params={"q": query, "sort": "stars", "order": "desc", "per_page": max(1, min(limit, 10))},
    )
    return {
        "query": query,
        "since": since.isoformat(),
        "repos": [
            {
                "repo": r["full_name"],
                "description": r.get("description"),
                "stars": r["stargazers_count"],
                "language": r.get("language"),
                "url": r["html_url"],
            }
            for r in data.get("items", [])
        ],
    }


def github_pulse(
    action: str,
    repo: str | None = None,
    topic: str | None = None,
    language: str | None = None,
    days: int = 7,
    limit: int = 5,
) -> dict:
    action = (action or "").lower()
    try:
        if action in ("repo_stats", "latest_release"):
            clean = _normalise_repo(repo)
            if not clean:
                return {"error": "Give 'repo' as 'owner/name', e.g. 'langchain-ai/langchain'."}
            return repo_stats(clean) if action == "repo_stats" else latest_release(clean)
        if action == "trending":
            return trending(topic=topic, language=language, days=days, limit=limit)
        return {"error": f"Unknown action '{action}'. Use repo_stats, latest_release or trending."}
    except LookupError as exc:
        return {"error": str(exc)}
    except (requests.RequestException, RuntimeError) as exc:
        return {"error": f"GitHub request failed: {exc}"}


SCHEMA = {
    "type": "function",
    "function": {
        "name": "github_pulse",
        "description": (
            "DevPulse's developer tool for GitHub. Actions: 'repo_stats' (stars, forks, issues, "
            "language, last push for 'owner/name'), 'latest_release' (newest release of a repo), "
            "and 'trending' (new repos gaining the most stars in the last N days, optionally "
            "filtered by topic and/or language). Use it to show what's hot in the developer "
            "ecosystem alongside news."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["repo_stats", "latest_release", "trending"],
                },
                "repo": {"type": "string", "description": "'owner/name', for repo actions"},
                "topic": {
                    "type": "string",
                    "description": "GitHub topic for trending, e.g. 'llm', 'ai-agents', 'react'",
                },
                "language": {
                    "type": "string",
                    "description": "Language filter for trending, e.g. 'Python'",
                },
                "days": {"type": "integer", "description": "Trending window in days (default 7)"},
                "limit": {"type": "integer", "description": "Max repos to return, 1-10"},
            },
            "required": ["action"],
        },
    },
}

run = github_pulse
