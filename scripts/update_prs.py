#!/usr/bin/env python3
"""Auto-sync merged external PRs for guangyuli2026 into README.md.

Strictly fetches ONLY actually merged external PRs (never closed/unmerged PRs)
and displays clean Ecosystem / Organization names without sub-repo paths.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime

USERNAME = os.environ.get("GH_USERNAME", "guangyuli2026")
README_PATH = os.environ.get("README_PATH", "README.md")
START_MARKER = "<!-- MERGED_PRS_START -->"
END_MARKER = "<!-- MERGED_PRS_END -->"

# Clean display names for ecosystems (hides sub-repo paths)
ORG_DISPLAY_MAP = {
    "redis": "Redis",
    "valkey-io": "Valkey",
    "nats-io": "NATS",
    "falcosecurity": "Falco",
    "connectrpc": "ConnectRPC",
    "arize-ai": "Arize AI",
    "strands-agents": "Strands",
    "clickhouse": "ClickHouse",
    "langgenius": "Dify",
    "trpc-group": "tRPC",
    "a2aproject": "A2A",
    "cloudwego": "CloudWeGo",
    "golang": "Go",
    "kubernetes": "Kubernetes",
    "vllm-project": "vLLM",
    "pydantic": "Pydantic",
    "qdrant": "Qdrant",
    "modelcontextprotocol": "MCP",
}


def format_ecosystem(owner: str) -> str:
    key = owner.lower()
    if key in ORG_DISPLAY_MAP:
        return ORG_DISPLAY_MAP[key]
    cleaned = re.sub(r"[-_](io|org|project|group|ai|hq|labs)$", "", owner, flags=re.IGNORECASE)
    return cleaned.replace("-", " ").replace("_", " ").title()


def fetch_merged_prs(username: str, token: str | None) -> list[dict]:
    query = f"is:pr is:merged author:{username} -user:{username}"
    url = (
        "https://api.github.com/search/issues?"
        + urllib.parse.urlencode({"q": query, "sort": "updated", "order": "desc", "per_page": 100})
    )
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{username}-profile-sync",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    prs: list[dict] = []
    for item in data.get("items", []):
        pr_info = item.get("pull_request") or {}
        merged_at = pr_info.get("merged_at")
        # Double-check: strictly require merged_at so closed/unmerged PRs never appear
        if not merged_at:
            continue
        repo_url = item.get("repository_url", "")
        parts = repo_url.rstrip("/").split("/")
        owner = parts[-2] if len(parts) >= 2 else "Open Source"
        prs.append(
            {
                "ecosystem": format_ecosystem(owner),
                "title": item.get("title", f"PR #{item.get('number', '')}").strip(),
                "number": item.get("number"),
                "url": item.get("html_url", ""),
                "merged_at": merged_at,
            }
        )

    prs.sort(key=lambda x: x["merged_at"], reverse=True)
    return prs


def format_date(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return iso_str[:10]


def render_table(prs: list[dict]) -> str:
    if not prs:
        return "_No merged external PRs found yet._"

    rows = []
    for pr in prs:
        eco = html.escape(pr["ecosystem"])
        title = html.escape(pr["title"])
        if len(title) > 78:
            title = title[:75].rstrip() + "..."
        url = html.escape(pr["url"], quote=True)
        date_str = format_date(pr["merged_at"])
        rows.append(
            f"""    <tr>
      <td><strong>{eco}</strong></td>
      <td><a href="{url}">{title}</a></td>
      <td align="center"><img src="./assets/badge-merged.svg" alt="Merged" height="20" /></td>
      <td align="right"><code>{date_str}</code></td>
    </tr>"""
        )

    body = "\n".join(rows)
    return f"""<table width="100%">
  <thead>
    <tr>
      <th align="left" width="16%">Ecosystem</th>
      <th align="left" width="56%">Pull Request</th>
      <th align="center" width="14%">Status</th>
      <th align="right" width="14%">Merged</th>
    </tr>
  </thead>
  <tbody>
{body}
  </tbody>
</table>"""


def update_readme(readme_path: str, table_html: str, dry_run: bool = False) -> bool:
    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(
        rf"({re.escape(START_MARKER)})(.*?)({re.escape(END_MARKER)})",
        flags=re.DOTALL,
    )
    if not pattern.search(content):
        raise RuntimeError(f"Markers {START_MARKER} / {END_MARKER} not found in {readme_path}")

    new_content = pattern.sub(rf"\1\n{table_html}\n\3", content, count=1)
    if new_content == content:
        print("README.md is already up to date.")
        return False

    if dry_run:
        print(table_html)
        return True

    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"Updated {readme_path} successfully.")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Print rendered table without writing README.md")
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    prs = fetch_merged_prs(USERNAME, token)
    print(f"Fetched {len(prs)} merged external PRs for {USERNAME}.")
    table_html = render_table(prs)
    update_readme(README_PATH, table_html, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
