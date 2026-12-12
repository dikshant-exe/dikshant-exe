#!/usr/bin/env python3
"""Build a contribution-calendar SVG with a decorative snake orbit.

The calendar levels are read from GitHub's public contribution-calendar page.
The snake follows a separate track around the outside of the grid, so it never
covers or changes any contribution square.
"""

from __future__ import annotations

from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import html
import sys

USERNAME = "dikshant-exe"
SOURCE_URL = f"https://github.com/users/{USERNAME}/contributions"
OUTPUT = Path("snake-loop.svg")

COLORS = {
    0: "#161b22",
    1: "#0e4429",
    2: "#006d32",
    3: "#26a641",
    4: "#39d353",
}


class ContributionParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.days: dict[date, int] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() not in {"td", "rect"}:
            return
        values = dict(attrs)
        raw_date = values.get("data-date")
        raw_level = values.get("data-level")
        if not raw_date or raw_level is None:
            return
        try:
            parsed_date = date.fromisoformat(raw_date)
            level = int(raw_level)
        except (TypeError, ValueError):
            return
        if 0 <= level <= 4:
            self.days[parsed_date] = level


def fetch_days() -> list[tuple[date, int]]:
    request = Request(
        SOURCE_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; contribution-calendar-image/1.0)",
            "Accept": "text/html",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            page = response.read().decode("utf-8", errors="replace")
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not fetch the public contribution calendar: {exc}") from exc

    parser = ContributionParser()
    parser.feed(page)
    if len(parser.days) < 300:
        raise RuntimeError(
            f"Expected at least 300 contribution days, but parsed {len(parser.days)}. "
            "GitHub may have changed the calendar markup or limited the request."
        )
    return sorted(parser.days.items())


def build_svg(days: list[tuple[date, int]]) -> str:
    first_day = days[0][0]
    last_day = days[-1][0]
    # GitHub calendars start each column on Sunday.
    first_sunday = first_day - timedelta(days=(first_day.weekday() + 1) % 7)

    cell = 10
    step_x = 13
    step_y = 13
    left = 38
    grid_top = 70

    positions: list[tuple[date, int, int, int]] = []
    for day, level in days:
        week = (day - first_sunday).days // 7
        weekday_sunday_first = (day.weekday() + 1) % 7
        positions.append((day, week, weekday_sunday_first, level))

    columns = max(pos[1] for pos in positions) + 1
    width = left * 2 + (columns - 1) * step_x + cell
    height = 207
    grid_right = left + (columns - 1) * step_x + cell
    grid_bottom = grid_top + 6 * step_y + cell

    rects: list[str] = []
    month_labels: list[str] = []
    seen_months: set[tuple[int, int]] = set()
    for day, week, weekday, level in positions:
        x = left + week * step_x
        y = grid_top + weekday * step_y
        rects.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" '
            f'rx="2" fill="{COLORS[level]}" stroke="#0d1117" stroke-width=".5">'
            f'<title>{day.isoformat()}: contribution level {level}</title></rect>'
        )
        month_key = (day.year, day.month)
        if month_key not in seen_months and (day.day <= 7 or day == first_day):
            seen_months.add(month_key)
            month_labels.append(
                f'<text x="{x}" y="59" fill="#8b949e" font-size="9" '
                f'font-family="Arial, sans-serif">{html.escape(day.strftime("%b"))}</text>'
            )

    total = sum(level for _, level in days)
    title = f"{first_day.strftime('%b %d, %Y')} – {last_day.strftime('%b %d, %Y')}"
    track_left, track_right = 15, width - 15
    track_top, track_bottom = 12, height - 12
    route = (
        f"M {track_left + 20} {track_top} "
        f"H {track_right - 20} Q {track_right} {track_top} {track_right} {track_top + 20} "
        f"V {track_bottom - 20} Q {track_right} {track_bottom} {track_right - 20} {track_bottom} "
        f"H {track_left + 20} Q {track_left} {track_bottom} {track_left} {track_bottom - 20} "
        f"V {track_top + 20} Q {track_left} {track_top} {track_left + 20} {track_top} Z"
    )

    snake_parts: list[str] = []
    segment_count = 16
    for index in range(segment_count - 1, 0, -1):
        delay = index * 0.24
        radius = max(4.5, 7.2 - index * 0.10)
        opacity = max(0.42, 1.0 - index * 0.035)
        snake_parts.append(
            f'<circle r="{radius:.1f}" fill="#00e5a8" opacity="{opacity:.2f}" filter="url(#glow)">'
            f'<animateMotion dur="18s" begin="-{delay:.2f}s" repeatCount="indefinite" '
            f'rotate="auto"><mpath href="#snake-route" xlink:href="#snake-route"/></animateMotion>'
            f'</circle>'
        )

    # Bright head follows the same outside track; its eyes rotate with its direction.
    head = (
        '<g filter="url(#glow)">'
        '<circle r="9" fill="#8dffdb" stroke="#00e5a8" stroke-width="2">'
        '<animateMotion dur="18s" repeatCount="indefinite" rotate="auto">'
        '<mpath href="#snake-route" xlink:href="#snake-route"/></animateMotion>'
        '</circle>'
        '<g>'
        '<circle cx="3.2" cy="-3" r="1.5" fill="#09251d"/>'
        '<circle cx="3.2" cy="3" r="1.5" fill="#09251d"/>'
        '<animateMotion dur="18s" repeatCount="indefinite" rotate="auto">'
        '<mpath href="#snake-route" xlink:href="#snake-route"/></animateMotion>'
        '</g></g>'
    )

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     xmlns:xlink="http://www.w3.org/1999/xlink"
     width="100%" height="{height}" viewBox="0 0 {width} {height}"
     role="img" aria-labelledby="title desc">
  <title id="title">GitHub contribution calendar with a looping snake</title>
  <desc id="desc">Real public contribution levels for {USERNAME}. Every calendar square stays visible while a small animated snake continuously circles around the outside edge.</desc>
  <defs>
    <filter id="glow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="3" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <path id="snake-route" d="{route}"/>
  </defs>
  <rect width="{width}" height="{height}" rx="14" fill="#0d1117"/>
  <text x="{left}" y="34" fill="#e6edf3" font-size="14" font-weight="700"
        font-family="Arial, sans-serif">Dikshant's contributions</text>
  <text x="{width - left}" y="34" text-anchor="end" fill="#8b949e" font-size="9"
        font-family="Arial, sans-serif">{html.escape(title)}</text>

  <rect x="{track_left}" y="{track_top}" width="{track_right-track_left}"
        height="{track_bottom-track_top}" rx="20" fill="none"
        stroke="#00e5a8" stroke-opacity=".15" stroke-width="1"
        stroke-dasharray="3 8"/>

  <g font-family="Arial, sans-serif" font-size="8" fill="#8b949e">
    <text x="7" y="{grid_top + step_y + 8}">Mon</text>
    <text x="7" y="{grid_top + 3*step_y + 8}">Wed</text>
    <text x="7" y="{grid_top + 5*step_y + 8}">Fri</text>
    {''.join(month_labels)}
  </g>

  <g>{''.join(rects)}</g>

  <!-- Snake orbits outside the calendar. It never touches or replaces the squares. -->
  <g>{''.join(snake_parts)}{head}</g>
  <text x="{width / 2:.1f}" y="{height - 3}" text-anchor="middle"
        fill="#00e5a8" opacity=".7" font-size="8" letter-spacing="2"
        font-family="Arial, sans-serif">SNAKE MODE · CONTRIBUTIONS STAY VISIBLE</text>
</svg>
'''


def main() -> None:
    days = fetch_days()
    OUTPUT.write_text(build_svg(days), encoding="utf-8")
    print(f"Generated {OUTPUT} using {len(days)} days ({days[0][0]} to {days[-1][0]}).")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
