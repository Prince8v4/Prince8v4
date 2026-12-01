"""Render the profile's stats card and calendar from public GitHub data."""

import json
import os
import re
from datetime import date, timedelta
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

USER = "Prince8v4"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
LEVEL_COLORS = ("#14283B", "#1A5267", "#1C758A", "#26A4BA", "#51E6F2")


def fetch(url, *, api=False):
    headers = {"User-Agent": f"{USER}-profile-activity"}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if token := os.environ.get("GH_TOKEN"):
            headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=25) as response:
        return response.read().decode("utf-8")


def public_repository_stats():
    count = stars = 0
    page = 1
    while True:
        repos = json.loads(fetch(
            f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&page={page}",
            api=True,
        ))
        for repo in repos:
            if not repo["fork"]:
                count += 1
                stars += repo["stargazers_count"]
        if len(repos) < 100:
            return count, stars
        page += 1


def public_calendar():
    page = fetch(f"https://github.com/users/{USER}/contributions")
    counts = {
        key: 0 if count == "No" else int(count.replace(",", ""))
        for key, count in re.findall(
            r'<tool-tip\b[^>]*\bfor="(contribution-day-component-[^"]+)"[^>]*>'
            r'\s*(No|[\d,]+) contributions?\b', page
        )
    }
    days = []
    for attrs in re.findall(r'<td\b([^>]*\bdata-date="[^"]+"[^>]*)>', page):
        cell = dict(re.findall(r'\b([\w-]+)="([^"]*)"', attrs))
        key = cell.get("id", "")
        if key.startswith("contribution-day-component-"):
            days.append((date.fromisoformat(cell["data-date"]), counts[key], int(cell["data-level"])))
    days.sort()
    if not 360 <= len(days) <= 371 or any(
        day != days[0][0] + timedelta(days=index) or not 0 <= level <= 4
        for index, (day, _, level) in enumerate(days)
    ):
        raise ValueError("GitHub did not return a complete public contribution calendar")
    return days


def label(x, y, value, *, size=21, color="#A9C2D7", bold=False):
    weight = 700 if bold else 400
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'font-weight="{weight}">{escape(str(value))}</text>')


def rect(x, y, width, height, color):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}"/>'


def card(height, title, subtitle, description, elements):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 {height}" '
        f'width="1280" height="{height}" role="img" aria-labelledby="title description">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="description">{escape(description)}</desc>',
        f'<rect x="1" y="1" width="1278" height="{height - 2}" fill="#071322" stroke="#25445E" stroke-width="2"/>',
        rect(38, 34, 4, 39, "#8CECF7"),
        '<g font-family="Segoe UI, DejaVu Sans, Arial, sans-serif">',
        label(54, 66, title, size=34, color="#F4FAFF", bold=True),
        label(54, 102, subtitle),
        *elements,
        "</g>",
        "</svg>",
        "",
    ])


def date_label(day):
    return f"{day:%b} {day.day}, {day.year}"


def stats_card(days, repo_count, stars):
    metrics = (
        ("Original public repos", repo_count),
        ("Stars on original repos", stars),
        ("Contributions in the past year", sum(count for _, count, _ in days)),
        ("Active days in the past year", sum(count > 0 for _, count, _ in days)),
    )
    elements = []
    for index, (caption, number) in enumerate(metrics):
        x = 38 + 304 * index
        elements.extend((
            rect(x, 129, 290, 92, "#0B2032"),
            label(x + 15, 177, number, size=42, color="#8CECF7", bold=True),
            label(x + 15, 205, caption, size=19),
        ))
    description = ". ".join(f"{caption}: {number}" for caption, number in metrics)
    return card(255, "GitHub stats", f"Public profile snapshot | {date_label(days[-1][0])}", description, elements)


def heatmap(days):
    first, last = days[0][0], days[-1][0]
    first_sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    elements = [label(46, y, day, size=19) for day, y in (("Mon", 184), ("Wed", 226), ("Fri", 268))]
    for day, _, level in days:
        week, weekday = divmod((day - first_sunday).days, 7)
        x = 99 + 21 * week
        elements.append(rect(x, 144 + 21 * weekday, 17, 17, LEVEL_COLORS[level]))
        if day.day == 1 and (last - day).days >= 14:
            elements.append(label(x, 136, day.strftime("%b"), size=19))
    elements.append(label(1022, 327, "Less", size=19))
    elements.extend(rect(1072 + 21 * index, 311, 17, 17, color) for index, color in enumerate(LEVEL_COLORS))
    elements.append(label(1181, 327, "More", size=19))
    date_range = f"{date_label(first)} to {date_label(last)}"
    return card(345, "Contribution activity", date_range,
                f"Daily public contributions from {date_range}. Brighter cyan indicates more contributions.", elements)


def main():
    days = public_calendar()
    repo_count, stars = public_repository_stats()
    (ASSETS / "github-stats.svg").write_text(stats_card(days, repo_count, stars), encoding="utf-8", newline="\n")
    (ASSETS / "contribution-activity.svg").write_text(heatmap(days), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
