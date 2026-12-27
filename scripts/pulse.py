#!/usr/bin/env python3
"""Render assets/pulse.svg — the live signal strip for the profile README.

Pulled on every run:
  * CTFtime API -> ACERGION final 2025 standing + current-season standing
  * GitHub API  -> latest shipped repo, original repo count, followers

Every source fails soft: if an API is unreachable the last known values render,
so the strip never breaks.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import urllib.request
from pathlib import Path

USERNAME = "uchihashahin01"
TEAM_ID = 175853
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "pulse.svg"

UA = "Mozilla/5.0 (compatible; pulse-svg/1.0; +https://github.com/uchihashahin01/uchihashahin01)"
MONO = "'Cascadia Code','JetBrains Mono','Fira Code',ui-monospace,SFMono-Regular,Menlo,Consolas,'Courier New',monospace"

AMBER = "#F5A524"
CYAN = "#58E6D9"
WHITE = "#e6edf3"
DIM = "#8b949e"
BG = "#0d1117"
LINE = "#1f2937"

# Last known good values — used only when a live fetch fails.
FALLBACK_FINAL_YEAR = "2025"
FALLBACK_FINAL = {"country_place": 1, "rating_place": 169}
FALLBACK_CURRENT = ("2026", {"country_place": 6, "rating_place": 224})
FALLBACK_REPOS = 23
FALLBACK_FOLLOWERS = 9
FALLBACK_LATEST = ("FlagTime", "2026-12-27T03:52:32Z")


# --------------------------------------------------------------------------- data
def fetch_json(url: str, headers: dict[str, str] | None = None, timeout: int = 25):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_ctftime():
    """(final_year, final_standing, current_year, current_standing)."""
    ratings: dict[str, dict[str, int]] = {}
    try:
        team = fetch_json(f"https://ctftime.org/api/v1/teams/{TEAM_ID}/")
        for year, r in team.get("rating", {}).items():
            if r.get("country_place") and r.get("rating_place"):
                ratings[str(year)] = {
                    "country_place": int(r["country_place"]),
                    "rating_place": int(r["rating_place"]),
                }
    except Exception as exc:  # noqa: BLE001 — fail soft by design
        print(f"[warn] ctftime: {exc}")

    final_standing = ratings.get(FALLBACK_FINAL_YEAR, FALLBACK_FINAL)
    if ratings:
        current_year = max(ratings)
        current_standing = ratings[current_year]
    else:
        current_year, current_standing = FALLBACK_CURRENT
    return FALLBACK_FINAL_YEAR, final_standing, current_year, current_standing


def get_github():
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        repos = fetch_json(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed&direction=desc",
            headers,
        )
        owned = [
            r for r in repos
            if not r.get("fork") and r["name"].lower() != USERNAME.lower()
        ]
        owned.sort(key=lambda r: r["pushed_at"], reverse=True)
        latest = (owned[0]["name"], owned[0]["pushed_at"]) if owned else FALLBACK_LATEST
        repos_count = len(owned) or FALLBACK_REPOS
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] github repos: {exc}")
        latest, repos_count = FALLBACK_LATEST, FALLBACK_REPOS

    followers = FALLBACK_FOLLOWERS
    try:
        user = fetch_json(f"https://api.github.com/users/{USERNAME}", headers)
        followers = int(user.get("followers", followers))
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] github user: {exc}")
    return repos_count, followers, latest


# --------------------------------------------------------------------------- formatting
def standing_line(s: dict[str, int]) -> str:
    return f"#{s['country_place']} BD · #{s['rating_place']} GLOBAL"


def ship_label(latest: tuple[str, str]) -> tuple[str, str]:
    name, pushed = latest
    when = dt.datetime.fromisoformat(pushed.replace("Z", "+00:00")).astimezone(dt.timezone.utc)
    return f"LAST SHIP · {when.strftime('%b %d').upper()}", name.upper()


def fit(value: str, max_chars: int = 20) -> tuple[str, float]:
    """Shrink, then truncate, so a value never overflows its 204px segment."""
    n = len(value)
    if n <= max_chars:
        return value, 14.0
    if n <= max_chars + 3:
        return value, 12.5
    return value[: max_chars - 1] + "…", 13.2


# --------------------------------------------------------------------------- svg
def render(segments: list[dict], aria: str) -> str:
    tag_w = 176
    seg_w = (1200 - tag_w) / 5

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 72" width="1200" height="72" role="img" aria-label="{html.escape(aria, quote=True)}">',
        "  <title>Live signal — ACERGION CTF standing, last ship, repos, sync time</title>",
        f'  <rect width="1200" height="72" fill="{BG}"/>',
        f'  <line x1="0" y1="0.5" x2="1200" y2="0.5" stroke="{LINE}"/>',
        f'  <line x1="0" y1="71.5" x2="1200" y2="71.5" stroke="{LINE}"/>',
        f'  <rect x="0" y="0" width="{tag_w}" height="72" fill="{AMBER}"/>',
        f'  <circle cx="24" cy="36" r="5" fill="{BG}">',
        '    <animate attributeName="opacity" values="1;0.25;1" dur="1.6s" repeatCount="indefinite"/>',
        "  </circle>",
        f'  <g font-family="{MONO}">',
        f'    <text x="38" y="40.5" font-size="13" font-weight="800" fill="{BG}" letter-spacing="1.2">LIVE SIGNAL</text>',
    ]

    for i, seg in enumerate(segments):
        if i > 0:
            x = tag_w + i * seg_w
            parts.append(f'    <line x1="{x:.1f}" y1="15" x2="{x:.1f}" y2="57" stroke="{LINE}" stroke-width="1"/>')
        x = tag_w + i * seg_w + 18
        label = html.escape(seg["label"])
        value = html.escape(seg["value"])
        parts.append(
            f'    <text x="{x:.1f}" y="29" font-size="10.5" letter-spacing="1.2" fill="{DIM}">{label}</text>'
        )
        parts.append(
            f'    <text x="{x:.1f}" y="52" font-size="{seg["size"]}" font-weight="700" fill="{seg["fill"]}">{value}</text>'
        )

    parts += ["  </g>", "</svg>", ""]
    return "\n".join(parts)


def main() -> None:
    final_year, final_standing, current_year, current_standing = get_ctftime()
    repos_count, followers, latest = get_github()
    ship_lbl, ship_name = ship_label(latest)

    now = dt.datetime.now(dt.timezone.utc)
    sync_lbl = now.strftime("%b %d · %H:%M UTC").upper()

    raw_segments = [
        {"label": f"CTF · {final_year} FINAL", "value": standing_line(final_standing), "fill": AMBER},
        {"label": f"CTF · {current_year} SEASON", "value": standing_line(current_standing), "fill": CYAN},
        {"label": ship_lbl, "value": ship_name, "fill": WHITE},
        {"label": f"REPOS · {followers} FOLLOWERS", "value": f"{repos_count} ORIGINALS", "fill": WHITE},
        {"label": "LAST SYNC", "value": sync_lbl, "fill": DIM},
    ]

    segments = []
    for seg in raw_segments:
        value, size = fit(seg["value"])
        segments.append({**seg, "value": value, "size": size})

    aria = "; ".join(f"{s['label']}: {s['value']}" for s in segments)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(segments, aria), encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)} | " + " | ".join(f"{s['label']} -> {s['value']}" for s in segments))


if __name__ == "__main__":
    main()
