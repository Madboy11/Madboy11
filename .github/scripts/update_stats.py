#!/usr/bin/env python3
"""Generate self-hosted public GitHub telemetry & clickable Top Repo SVG cards for Madboy11.

Reads ONLY public profile data and public non-fork repositories — never leaks private repos.
Also updates the <!-- TOP-REPOS:START/END --> and <!-- ALL-REPOS:START/END --> blocks in README.md.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import textwrap
import urllib.request
from pathlib import Path
from typing import Any

USER = os.environ.get("PROFILE_USER", "Madboy11")
ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
README_PATH = ROOT / "README.md"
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
        "User-Agent": "Madboy11-Profile-Stats/1.1",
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
        "User-Agent": "Madboy11-Profile-Stats/1.1",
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


def fmt_relative(iso_str: str, now: dt.datetime) -> tuple[str, int]:
    try:
        ts = dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    except Exception:
        return ("—", 9999)
    days = max(0, (now - ts).days)
    if days == 0:
        return ("TODAY", 0)
    if days == 1:
        return ("1D AGO", 1)
    if days < 30:
        return (f"{days}D AGO", days)
    if days < 365:
        return (f"{days // 30}MO AGO", days)
    return (f"{days // 365}Y AGO", days)


def render_repo_card(repo: dict[str, Any], rank: int, now: dt.datetime) -> str:
    name = str(repo.get("name") or "")
    lang = str(repo.get("language") or "Code")
    color = LANG_COLORS.get(lang, "#EA622C")
    stars = int(repo.get("stargazers_count", 0))
    forks = int(repo.get("forks_count", 0))
    has_demo = bool(str(repo.get("homepage") or "").strip())
    raw_desc = " ".join(str(repo.get("description") or "").split())
    if not raw_desc:
        raw_desc = f"Public {lang} repository by {USER}."
    lines = textwrap.wrap(raw_desc, width=54)[:2]
    if len(lines) == 2 and len(raw_desc) > len(" ".join(lines)):
        lines[1] = lines[1][:51].rstrip(" .,-") + "..."

    rel_label, days_old = fmt_relative(str(repo.get("pushed_at") or ""), now)
    is_active = days_old <= 30
    accent = "#EA622C" if rank == 1 else ("#6CD09E" if is_active else "#3A3330")
    status_label = "ACTIVE" if is_active else f"SYNC {rel_label}"
    status_color = "#6CD09E" if is_active else "#8C837B"

    desc_svg = ""
    for i, line in enumerate(lines):
        desc_svg += f'<text x="24" y="{86 + i * 20}" class="sans" font-size="13.5" fill="#B8AEA6">{html.escape(line)}</text>'

    demo_badge = ""
    if has_demo:
        demo_badge = (
            '<rect x="446" y="20" width="88" height="22" rx="11" fill="#1F1816" stroke="#EA622C" stroke-width="0.9"/>'
            '<text x="490" y="35" text-anchor="middle" class="mono" font-size="10" fill="#EA622C" letter-spacing="0.8">LIVE DEMO</text>'
        )

    delay = f"{(rank - 1) * 0.45:.2f}s"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 172" width="560" height="172" role="img" aria-label="{html.escape(name)} repository card">
  <defs>
    <clipPath id="rc{rank}"><rect width="560" height="172" rx="14"/></clipPath>
    <linearGradient id="bg{rank}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#141110"/>
      <stop offset="100%" stop-color="#0E0C0C"/>
    </linearGradient>
    <linearGradient id="gl{rank}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{accent}" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </linearGradient>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, "JetBrains Mono", Menlo, Consolas, monospace; }}
      .sans {{ font-family: Inter, ui-sans-serif, system-ui, -apple-system, sans-serif; }}
      .dot {{ fill: {status_color}; }}
      .beam {{ opacity: 0.7; }}
      @media (prefers-reduced-motion: no-preference) {{
        .dot {{ animation: blink{rank} 2.6s ease-in-out infinite; animation-delay: {delay}; }}
        .beam {{ animation: glide{rank} 6s ease-in-out infinite; animation-delay: {delay}; }}
      }}
      @keyframes blink{rank} {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.4; }} }}
      @keyframes glide{rank} {{
        0% {{ transform: translateX(-200px); opacity: 0; }}
        25% {{ opacity: 0.85; }}
        75% {{ opacity: 0.85; }}
        100% {{ transform: translateX(580px); opacity: 0; }}
      }}
    </style>
  </defs>
  <g clip-path="url(#rc{rank})">
    <rect width="560" height="172" fill="url(#bg{rank})"/>
    <!-- Left accent edge & top sweeping gleam -->
    <rect x="0" y="20" width="3" height="132" fill="{accent}"/>
    <rect class="beam" x="0" y="0" width="180" height="2" fill="url(#gl{rank})"/>

    <!-- Header -->
    <text x="24" y="34" class="mono" font-size="10.5" fill="#8C837B" letter-spacing="1.4">0{rank} · REPOSITORY</text>
    {demo_badge}

    <!-- Repo title -->
    <text x="24" y="61" class="sans" font-size="21" font-weight="600" fill="#EFEAE4">{html.escape(name[:30])}</text>

    <!-- Description (2 lines max) -->
    {desc_svg}

    <!-- Divider -->
    <line x1="24" y1="126" x2="536" y2="126" stroke="#24201E" stroke-width="1"/>

    <!-- Footer stats -->
    <circle cx="30" cy="148" r="4.5" fill="{color}"/>
    <text x="42" y="152" class="mono" font-size="11.5" fill="#EFEAE4">{html.escape(lang)}</text>

    <text x="186" y="152" class="mono" font-size="11.5" fill="#B8AEA6">{stars}</text>
    <g transform="translate(169,141)" fill="#EA622C">
      <path d="M6 .8l1.55 3.14 3.46.5-2.5 2.44.59 3.45L6 8.7 2.9 10.33l.59-3.45-2.5-2.44 3.46-.5z"/>
    </g>
    <text x="242" y="152" class="mono" font-size="11.5" fill="#8C837B">{forks}</text>
    <g transform="translate(226,141)" fill="none" stroke="#8C837B" stroke-width="1.2" stroke-linecap="round">
      <circle cx="3" cy="2.5" r="1.4"/>
      <circle cx="9" cy="2.5" r="1.4"/>
      <circle cx="6" cy="9.5" r="1.4"/>
      <path d="M3 3.9v1.5c0 1.4 3 1.4 3 2.7M9 3.9v1.5c0 1.4-3 1.4-3 2.7"/>
    </g>

    <circle class="dot" cx="{536 - len(status_label) * 7.2 - 14:.1f}" cy="148" r="3.5"/>
    <text x="536" y="152" text-anchor="end" class="mono" font-size="10.5" fill="{status_color}" letter-spacing="1.0">{html.escape(status_label)}</text>

    <!-- Outer frame -->
    <rect x="0.5" y="0.5" width="559" height="171" rx="13.5" fill="none" stroke="#292421" stroke-width="1"/>
  </g>
</svg>
"""


def update_readme_block(text: str, tag: str, content: str) -> str:
    start = f"<!-- {tag}:START -->"
    end = f"<!-- {tag}:END -->"
    pattern = re.compile(rf"{re.escape(start)}[\s\S]*?{re.escape(end)}")
    replacement = f"{start}\n{content}\n{end}"
    if pattern.search(text):
        return pattern.sub(lambda _: replacement, text, count=1)
    return text


def main() -> None:
    now = dt.datetime.now(dt.timezone.utc)
    user_info = gh_get(f"https://api.github.com/users/{USER}")
    repos_raw = gh_get(f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&sort=updated")
    public_repos = [r for r in repos_raw if not r.get("private") and not r.get("fork")]

    public_count = int(user_info.get("public_repos", len(public_repos)))
    followers = int(user_info.get("followers", 0))
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in public_repos)
    created_year = int(str(user_info.get("created_at", "2024"))[:4])
    years_active = max(1, now.year - created_year)

    contribs = gh_graphql_contributions()
    fourth_label = "CONTRIBS (1Y)" if contribs is not None else "ACTIVE YEARS"
    fourth_value = f"{contribs:,}" if contribs is not None else f"{years_active}+"

    # Language mix (public non-fork repos only)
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

    updated = now.strftime("%Y-%m-%d %H:%M UTC")
    stats_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 300" width="1200" height="300" role="img" aria-label="Live GitHub telemetry for {html.escape(USER)}">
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
    <circle class="pulse" cx="50" cy="30" r="4.5"/>
    <text x="64" y="34" class="mono" font-size="12" fill="#EFEAE4" letter-spacing="1.5">LIVE PUBLIC TELEMETRY · @{html.escape(USER.upper())}</text>
    <text x="1156" y="34" text-anchor="end" class="mono" font-size="11" fill="#8C837B">SYNCED {html.escape(updated)} · SELF-HOSTED SVG</text>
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
    <text x="44" y="186" class="mono" font-size="11" fill="#8C837B" letter-spacing="1.6">PUBLIC LANGUAGE MIX (NON-FORK REPOS)</text>
    <g clip-path="url(#barClip)">{"".join(bar_rects)}</g>
    {"".join(legend_items)}
    <rect x="0.5" y="0.5" width="1199" height="299" rx="15.5" fill="none" stroke="#26211F" stroke-width="1"/>
  </g>
</svg>
"""
    ASSETS.mkdir(parents=True, exist_ok=True)
    (ASSETS / "github-stats.svg").write_text(stats_svg, encoding="utf-8")

    # Select top 4 public non-empty showcase repos (exclude profile repo itself)
    candidates = [
        r for r in public_repos
        if str(r.get("name") or "").lower() != USER.lower()
        and (r.get("language") or str(r.get("description") or "").strip())
    ]
    candidates.sort(
        key=lambda r: (
            int(r.get("stargazers_count", 0)),
            1 if fmt_relative(str(r.get("pushed_at") or ""), now)[1] <= 30 else 0,
            1 if str(r.get("homepage") or "").strip() else 0,
            str(r.get("pushed_at") or ""),
        ),
        reverse=True,
    )
    top_4 = candidates[:4]

    for idx, repo in enumerate(top_4, 1):
        (ASSETS / f"repo-{idx}.svg").write_text(render_repo_card(repo, idx, now), encoding="utf-8")

    # Build clickable 2x2 bento grid + expandable table inside README.md
    if README_PATH.is_file() and top_4:
        cells = [
            f'    <td width="50%"><a href="{html.escape(str(r["html_url"]), quote=True)}">'
            f'<img src="assets/repo-{i}.svg" alt="{html.escape(str(r["name"]), quote=True)} repository card" width="100%" />'
            f"</a></td>"
            for i, r in enumerate(top_4, 1)
        ]
        rows = []
        for start in range(0, len(cells), 2):
            pair = cells[start : start + 2]
            if len(pair) == 1:
                pair.append('    <td width="50%"></td>')
            rows.append("  <tr>\n" + "\n".join(pair) + "\n  </tr>")
        grid_md = "<table>\n" + "\n".join(rows) + "\n</table>"

        all_rows = [
            "| Repository | Stack | Stars | Updated | Demo |",
            "|---|---|---:|---|---|",
        ]
        for r in candidates:
            nm = str(r["name"])
            url = str(r["html_url"])
            lg = str(r.get("language") or "—")
            st = int(r.get("stargazers_count", 0))
            rel, _ = fmt_relative(str(r.get("pushed_at") or ""), now)
            hp = str(r.get("homepage") or "").strip()
            demo = f"[Live]({hp})" if hp else "—"
            all_rows.append(f"| [`{nm}`]({url}) | `{lg}` | {st} | {rel.title()} | {demo} |")

        readme_text = README_PATH.read_text(encoding="utf-8")
        readme_text = update_readme_block(readme_text, "TOP-REPOS", grid_md)
        readme_text = update_readme_block(readme_text, "ALL-REPOS", "\n".join(all_rows))
        README_PATH.write_text(readme_text, encoding="utf-8")

    print(
        f"Updated stats & {len(top_4)} repo cards "
        f"(public={public_count}, stars={total_stars}, followers={followers}, {fourth_label}={fourth_value})"
    )


if __name__ == "__main__":
    main()
