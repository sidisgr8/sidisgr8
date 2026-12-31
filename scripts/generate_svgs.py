#!/usr/bin/env python3
"""Generate crisp, dark-mode GitHub profile SVGs matching the sidisgr8 cyan/emerald theme.

Zero external dependencies — uses only the Python standard library.
Usage:
    python scripts/generate_svgs.py                  # Uses GITHUB_TOKEN from environment
    python scripts/generate_svgs.py --input stats.json  # Uses a pre-fetched GraphQL JSON payload
"""

from __future__ import annotations

import argparse
import html
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "sidisgr8")
OUT_DIR = Path(__file__).resolve().parent.parent / "assets"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    contributionsCollection {
      contributionCalendar { totalContributions }
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
    }
    pullRequests(first: 1) { totalCount }
    issues(first: 1) { totalCount }
  }
}
"""

# Brighter display overrides for dark backgrounds where GitHub's native hex is too dim
COLOR_OVERRIDES = {
    "C": "#94a3b8",
    "Shell": "#4ade80",
    "Dockerfile": "#38bdf8",
    "CSS": "#a78bfa",
    "PowerShell": "#60a5fa",
    "Makefile": "#84cc16",
}

IGNORED_LANGUAGES = {"Mako", "Makefile"}


def fetch_graphql_data(token: str, login: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{login}-profile-readme",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_stats(raw: dict) -> dict:
    data = raw["data"]
    user = data.get("user") or data.get("viewer")
    repos = user["repositories"]
    nodes = repos["nodes"]

    total_stars = sum(r["stargazerCount"] for r in nodes)
    total_forks = sum(r["forkCount"] for r in nodes)
    contrib = user["contributionsCollection"]
    total_contribs = contrib["contributionCalendar"]["totalContributions"]
    commits = contrib["totalCommitContributions"]
    prs = user["pullRequests"]["totalCount"]
    followers = user["followers"]["totalCount"]

    lang_totals: dict[str, int] = {}
    lang_colors: dict[str, str] = {}
    for repo in nodes:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name in IGNORED_LANGUAGES:
                continue
            lang_totals[name] = lang_totals.get(name, 0) + edge["size"]
            raw_color = edge["node"]["color"] or "#22d3ee"
            lang_colors[name] = COLOR_OVERRIDES.get(name, raw_color)

    total_bytes = sum(lang_totals.values()) or 1
    sorted_langs = sorted(lang_totals.items(), key=lambda kv: kv[1], reverse=True)
    top_langs = [
        {"name": name, "size": size, "pct": (size / total_bytes) * 100.0, "color": lang_colors[name]}
        for name, size in sorted_langs[:6]
    ]
    other_bytes = sum(size for _, size in sorted_langs[6:])
    other_pct = (other_bytes / total_bytes) * 100.0

    return {
        "login": user["login"],
        "name": user["name"] or user["login"],
        "public_repos": repos["totalCount"],
        "total_stars": total_stars,
        "total_forks": total_forks,
        "total_contribs": total_contribs,
        "commits": commits,
        "prs": prs,
        "followers": followers,
        "top_langs": top_langs,
        "other_pct": other_pct,
        "updated_at": datetime.now(timezone.utc).strftime("%b %d, %Y"),
    }


def render_stats_svg(stats: dict) -> str:
    rows = [
        ("Contributions (1Y)", f"{stats['total_contribs']:,}", "M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"),
        ("Commits (1Y)", f"{stats['commits']:,}", "M12 8v8M8 12h8M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z"),
        ("Pull Requests", f"{stats['prs']:,}", "M18 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM13 6h3a2 2 0 0 1 2 2v7M6 9v12"),
        ("Public Repos (Owned)", f"{stats['public_repos']:,}", "M4 19.5A2.5 2.5 0 0 1 6.5 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"),
        ("Top Language", stats["top_langs"][0]["name"] if stats["top_langs"] else "—", "M16 18l6-6-6-6M8 6l-6 6 6 6"),
    ]

    row_svg = []
    for idx, (label, value, icon_path) in enumerate(rows):
        y = 72 + idx * 25
        accent = "#22d3ee" if idx % 2 == 0 else "#10b981"
        row_svg.append(
            f'<g transform="translate(26, {y})">'
            f'<svg x="0" y="-12" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="{accent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="{icon_path}"/>'
            f'</svg>'
            f'<text x="24" y="0" fill="#94a3b8" font-size="13" font-weight="500">{html.escape(label)}</text>'
            f'<text x="388" y="0" fill="#f0f6fc" font-size="13.5" font-weight="700" text-anchor="end">{html.escape(value)}</text>'
            f'</g>'
        )

    return f"""<svg width="440" height="220" viewBox="0 0 440 220" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub Stats for {html.escape(stats['login'])}">
  <defs>
    <linearGradient id="accent" x1="0" y1="0" x2="440" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#22d3ee"/>
      <stop offset="100%" stop-color="#10b981"/>
    </linearGradient>
    <radialGradient id="glow" cx="100%" cy="0%" r="80%">
      <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#0d1117" stop-opacity="0"/>
    </radialGradient>
    <style>
      text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="438.5" height="218.5" rx="12" fill="#0d1117" stroke="#21262d" stroke-width="1.5"/>
  <rect x="1" y="1" width="438" height="218" rx="12" fill="url(#glow)"/>
  <rect x="26" y="1" width="90" height="2.5" rx="1.25" fill="url(#accent)"/>

  <text x="26" y="34" fill="#f0f6fc" font-size="15.5" font-weight="700" letter-spacing="-0.2">GitHub Activity</text>
  <text x="414" y="34" fill="#64748b" font-size="11" font-weight="500" text-anchor="end">@{html.escape(stats['login'])}</text>
  <line x1="26" y1="46" x2="414" y2="46" stroke="#21262d" stroke-width="1"/>

  {"".join(row_svg)}

  <text x="26" y="203" fill="#475569" font-size="10">Updated {html.escape(stats['updated_at'])} · Auto-synced via GitHub Actions</text>
</svg>
"""


def render_languages_svg(stats: dict) -> str:
    bar_x = 26
    bar_y = 64
    bar_w = 388
    bar_h = 10

    segments = []
    cursor = bar_x
    for lang in stats["top_langs"]:
        w = max(2.0, (lang["pct"] / 100.0) * bar_w)
        segments.append(
            f'<rect x="{cursor:.2f}" y="{bar_y}" width="{w:.2f}" height="{bar_h}" fill="{lang["color"]}"/>'
        )
        cursor += w
    if stats["other_pct"] > 0.2 and cursor < bar_x + bar_w:
        w = (bar_x + bar_w) - cursor
        segments.append(
            f'<rect x="{cursor:.2f}" y="{bar_y}" width="{w:.2f}" height="{bar_h}" fill="#334155"/>'
        )

    items_svg = []
    for idx, lang in enumerate(stats["top_langs"]):
        col = idx % 2
        row = idx // 2
        x = 26 + col * 204
        y = 104 + row * 32
        pct_str = f"{lang['pct']:.1f}%"
        items_svg.append(
            f'<g transform="translate({x}, {y})">'
            f'<circle cx="5" cy="-4.5" r="4.5" fill="{lang["color"]}"/>'
            f'<text x="17" y="0" fill="#e2e8f0" font-size="12.5" font-weight="600">{html.escape(lang["name"])}</text>'
            f'<text x="184" y="0" fill="#94a3b8" font-size="12" font-weight="500" text-anchor="end">{pct_str}</text>'
            f'</g>'
        )

    return f"""<svg width="440" height="220" viewBox="0 0 440 220" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Top Languages for {html.escape(stats['login'])}">
  <defs>
    <linearGradient id="accent" x1="0" y1="0" x2="440" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#22d3ee"/>
      <stop offset="100%" stop-color="#10b981"/>
    </linearGradient>
    <radialGradient id="glow" cx="0%" cy="0%" r="80%">
      <stop offset="0%" stop-color="#10b981" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#0d1117" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="bar-clip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/>
    </clipPath>
    <style>
      text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="438.5" height="218.5" rx="12" fill="#0d1117" stroke="#21262d" stroke-width="1.5"/>
  <rect x="1" y="1" width="438" height="218" rx="12" fill="url(#glow)"/>
  <rect x="26" y="1" width="90" height="2.5" rx="1.25" fill="url(#accent)"/>

  <text x="26" y="34" fill="#f0f6fc" font-size="15.5" font-weight="700" letter-spacing="-0.2">Most Used Languages</text>
  <text x="414" y="34" fill="#64748b" font-size="11" font-weight="500" text-anchor="end">by codebase size</text>
  <line x1="26" y1="46" x2="414" y2="46" stroke="#21262d" stroke-width="1"/>

  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="#161b22"/>
  <g clip-path="url(#bar-clip)">
    {"".join(segments)}
  </g>

  {"".join(items_svg)}

  <text x="26" y="203" fill="#475569" font-size="10">Across {stats['public_repos']} public owned repositories</text>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, help="Optional path to pre-fetched GraphQL JSON payload")
    args = parser.parse_args()

    if args.input:
        raw = json.loads(args.input.read_text(encoding="utf-8-sig"))
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is required when --input is not provided.")
        raw = fetch_graphql_data(token, USERNAME)

    stats = parse_stats(raw)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "stats.svg").write_text(render_stats_svg(stats), encoding="utf-8")
    (OUT_DIR / "languages.svg").write_text(render_languages_svg(stats), encoding="utf-8")
    print(f"Generated stats.svg and languages.svg for {stats['login']} ({stats['total_contribs']} contribs, top: {[l['name'] for l in stats['top_langs']]})")


if __name__ == "__main__":
    main()
