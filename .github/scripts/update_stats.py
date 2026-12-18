#!/usr/bin/env python3
"""Generate self-hosted public GitHub telemetry SVG for Madboy11 (zero 3rd-party services).

Reads ONLY public profile data and public non-fork repositories — never leaks private repos.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import urllib.request
from pathlib import Path
from typing import Any

USER = os.environ.get("PROFILE_USER", "Madboy11")
OUT_PATH = Path(__file__).resolve().parents[2] / "assets" / "github-stats.svg"
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

LANG_COLORS = {
    "Python": "#EA622C",
    "TypeScript": "#6CD09E",
    "JavaScript": "#E6A23C",
    "HTML": "#EFEAE4",
    "CSS": "#9E948C",
    "Shell": "#5E9B88",
    "C": "#84A9C0",
    "C#": "#7B9E6B",
    "GDScript": "#D97757",
    "Kotlin": "#C985B8",
}
FALLBACK_COLORS = ["#EA622C", "#EFEAE4", "#6CD09E", "#E6A23C", "#9E948C", "#6F6760"]


def gh_get(url: str) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Madboy11-Profile-Stats/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def gh_graphql_contributions() -> int | None:
    if not TOKEN:
        return None
    query = {
        "query": (
            f'query {{ user(login: "{USER}") {{ '
            "contributionsCollection { contributionCalendar { totalContributions } } "
            "} }"
        )
    }
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "Madboy11-Profile-Stats/1.0",
    }
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(query).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return int(data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"])
    except Exception:
        return None


def main() -> None:
    user_info = gh_get(f"https://api.github.com/users/{USER}")
    repos_raw = gh_get(f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&sort=updated")
    public_repos = [
        r for r in repos_raw
        if not r.get("private") and not r.get("fork")
    ]

    public_count = int(user_info.get("public_repos", len(public_repos)))
    followers = int(user_info.get("followers", 0))
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in public_repos)
    created_year = int(str(user_info.get("created_at", "2024"))[:4])
    years_active = max(1, dt.datetime.now(dt.timezone.utc).year - created_year)

    contribs = gh_graphql_contributions()
    fourth_label = "CONTRIBS (1Y)" if contribs is not None else "ACTIVE YEARS"
    fourth_value = f"{contribs:,}" if contribs is not None else f"{years_active}+"

    lang_bytes: dict[str, int] = {}
    for repo in public_repos:
        lang_url = repo.get("languages_url")
        if not lang_url:
            continue
        try:
            langs = gh_get(lang_url)
        except Exception:
            continue
        for name, count in langs.items():
            lang_bytes[name] = lang_bytes.get(name, 0) + int(count)

    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]

    # Stacked proportional bar
    bar_x, bar_y, bar_w, bar_h = 44, 198, 1112, 16
    cur_x = float(bar_x)
    bar_rects: list[str] = []
    legend_items: list[str] = []

    for idx, (lang, count) in enumerate(top_langs):
        pct = (count / total_bytes) * 100.0
        seg_w = (count / total_bytes) * bar_w
        if idx == len(top_langs) - 1:
            seg_w = max(0.0, (bar_x + bar_w) - cur_x)
        color = LANG_COLORS.get(lang, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])
        bar_rects.append(
            f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{max(seg_w, 2.0):.1f}" height="{bar_h}" fill="{color}"/>'
        )
        cur_x += seg_w

        col_x = 44 + (idx % 3) * 370
        row_y = 242 + (idx // 3) * 28
        legend_items.append(
            f'<circle cx="{col_x + 5}" cy="{row_y - 4}" r="5" fill="{color}"/>'
            f'<text x="{col_x + 18}" y="{row_y}" class="mono" font-size="13" fill="#EFEAE4">'
            f'{html.escape(lang)} <tspan fill="#8C837B">{pct:.1f}%</tspan></text>'
        )

    if not bar_rects:
        bar_rects.append(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="#2B2623"/>')

    updated = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 300" width="1200" height="300" role="img" aria-label="Live GitHub telemetry for {html.escape(USER)}">
  <defs>
    <clipPath id="statsClip"><rect width="1200" height="300" rx="16"/></clipPath>
    <clipPath id="barClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="8"/></clipPath>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, "JetBrains Mono", Menlo, Consolas, monospace; }}
      .sans {{ font-family: Inter, ui-sans-serif, system-ui, -apple-system, sans-serif; }}
      .pulse {{ fill: #6CD09E; }}
      @media (prefers-reduced-motion: no-preference) {{
        .pulse {{ animation: p 2.6s ease-in-out infinite; }}
      }}
      @keyframes p {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.45; }} }}
    </style>
  </defs>
  <g clip-path="url(#statsClip)">
    <rect width="1200" height="300" fill="#121010"/>
    <line x1="0" y1="56" x2="1200" y2="56" stroke="#24201E" stroke-width="1"/>
    <line x1="44" y1="164" x2="1156" y2="164" stroke="#24201E" stroke-width="1"/>

    <!-- Header -->
    <circle class="pulse" cx="50" cy="30" r="4.5"/>
    <text x="64" y="34" class="mono" font-size="12" fill="#EFEAE4" letter-spacing="1.5">LIVE PUBLIC TELEMETRY · @{html.escape(USER.upper())}</text>
    <text x="1156" y="34" text-anchor="end" class="mono" font-size="11" fill="#8C837B">SYNCED {html.escape(updated)} · SELF-HOSTED SVG</text>

    <!-- 4 KPI Columns -->
    <g>
      <text x="44" y="114" class="sans" font-size="44" font-weight="700" fill="#EFEAE4">{public_count}</text>
      <text x="44" y="138" class="mono" font-size="11" fill="#8C837B" letter-spacing="1.6">PUBLIC REPOS</text>

      <line x1="310" y1="78" x2="310" y2="144" stroke="#24201E" stroke-width="1"/>
      <text x="342" y="114" class="sans" font-size="44" font-weight="700" fill="#EA622C">{total_stars}</text>
      <text x="342" y="138" class="mono" font-size="11" fill="#8C837B" letter-spacing="1.6">PUBLIC STARS</text>

      <line x1="600" y1="78" x2="600" y2="144" stroke="#24201E" stroke-width="1"/>
      <text x="632" y="114" class="sans" font-size="44" font-weight="700" fill="#EFEAE4">{followers}</text>
      <text x="632" y="138" class="mono" font-size="11" fill="#8C837B" letter-spacing="1.6">FOLLOWERS</text>

      <line x1="890" y1="78" x2="890" y2="144" stroke="#24201E" stroke-width="1"/>
      <text x="922" y="114" class="sans" font-size="44" font-weight="700" fill="#6CD09E">{html.escape(fourth_value)}</text>
      <text x="922" y="138" class="mono" font-size="11" fill="#8C837B" letter-spacing="1.6">{html.escape(fourth_label)}</text>
    </g>

    <!-- Language Mix -->
    <text x="44" y="186" class="mono" font-size="11" fill="#8C837B" letter-spacing="1.6">PUBLIC LANGUAGE MIX (NON-FORK REPOS)</text>
    <g clip-path="url(#barClip)">
      {"".join(bar_rects)}
    </g>
    {"".join(legend_items)}

    <rect x="0.5" y="0.5" width="1199" height="299" rx="15.5" fill="none" stroke="#26211F" stroke-width="1"/>
  </g>
</svg>
"""
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({public_count} public repos, {total_stars} stars, {followers} followers, {fourth_label}={fourth_value})")


if __name__ == "__main__":
    main()
