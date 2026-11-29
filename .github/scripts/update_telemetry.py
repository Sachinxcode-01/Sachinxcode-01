#!/usr/bin/env python3
"""
Auto-update the GitHub telemetry bash block in README.md with live
streak, total repository stars, and annual contribution counts.
Uses only Python standard library.
"""

from datetime import datetime
import json
import os
import re
import sys
import urllib.request


USER = os.environ.get("GITHUB_USER", "Sachinxcode-01")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = os.environ.get("README_PATH", "README.md")


def fetch_text(url: str, accept: str = "text/html") -> str:
    headers = {
        "User-Agent": "readme-telemetry-updater",
        "Accept": accept,
    }
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8")


def fetch_repo_stats(user: str) -> tuple[int, int]:
    """Return (total_stars, repo_count) across all public repositories."""
    total_stars = 0
    repo_count = 0
    page = 1
    while True:
        url = f"https://api.github.com/users/{user}/repos?per_page=100&page={page}"
        repos = json.loads(fetch_text(url, accept="application/vnd.github+json"))
        if not repos:
            break
        repo_count += len(repos)
        total_stars += sum(r.get("stargazers_count", 0) for r in repos)
        if len(repos) < 100:
            break
        page += 1
    return total_stars, repo_count


def fetch_contribution_stats(user: str) -> tuple[int, int, str]:
    """Return (current_streak_days, annual_contributions, streak_start_str)."""
    html = fetch_text(f"https://github.com/users/{user}/contributions")

    tooltips: dict[str, str] = {}
    for m in re.finditer(r'for="([^"]+)"[^>]*>([^<]+)</tool-tip>', html):
        tooltips[m.group(1)] = m.group(2)

    day_data: list[tuple[str, int]] = []
    for m in re.finditer(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="([^"]+)"', html):
        date_str, comp_id = m.group(1), m.group(2)
        tip = tooltips.get(comp_id, "")
        cnt_match = re.search(r"(\d+)\s+contribution", tip)
        count = int(cnt_match.group(1)) if cnt_match else 0
        day_data.append((date_str, count))

    if not day_data:
        raise RuntimeError("Could not parse contribution calendar from GitHub HTML")

    day_data.sort()
    annual_contribs = sum(c for _, c in day_data)

    # Walk backwards from today; if today has 0 commits so far, anchor at yesterday
    idx = len(day_data) - 1
    if idx > 0 and day_data[idx][1] == 0 and day_data[idx - 1][1] > 0:
        idx -= 1

    streak_days = 0
    streak_start = None
    while idx >= 0 and day_data[idx][1] > 0:
        streak_days += 1
        streak_start = day_data[idx][0]
        idx -= 1

    if streak_start:
        dt = datetime.strptime(streak_start, "%Y-%m-%d")
        start_fmt = dt.strftime("%b %d, %Y").replace(" 0", " ")
    else:
        start_fmt = "Present"

    return streak_days, annual_contribs, start_fmt


def update_readme(
    readme_path: str,
    streak_days: int,
    start_fmt: str,
    total_stars: int,
    repo_count: int,
    annual_contribs: int,
) -> bool:
    with open(readme_path, "r", encoding="utf-8") as f:
        original = f.read()

    updated = original
    updated = re.sub(
        r"• Active Daily Streak\s+::.*",
        f"• Active Daily Streak        :: {streak_days} Days Continuous Shipping ({start_fmt} – Present)",
        updated,
        count=1,
    )
    updated = re.sub(
        r"• Total Stars Achieved\s+::.*",
        f"• Total Stars Achieved       :: {total_stars:,} Stars Earned Across {repo_count} Repositories",
        updated,
        count=1,
    )
    updated = re.sub(
        r"• Annual Contribution Count\s+::.*",
        f"• Annual Contribution Count  :: {annual_contribs:,} Verified GitHub Contributions (Last 12 Months)",
        updated,
        count=1,
    )

    if updated == original:
        print("README.md telemetry is already up to date.")
        return False

    with open(readme_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(updated)
    print("Updated README.md telemetry successfully.")
    return True


def main() -> int:
    total_stars, repo_count = fetch_repo_stats(USER)
    streak_days, annual_contribs, start_fmt = fetch_contribution_stats(USER)
    print(
        f"Stats for {USER}: streak={streak_days}d (since {start_fmt}), "
        f"stars={total_stars} across {repo_count} repos, annual_contribs={annual_contribs}"
    )
    update_readme(
        README_PATH,
        streak_days,
        start_fmt,
        total_stars,
        repo_count,
        annual_contribs,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
