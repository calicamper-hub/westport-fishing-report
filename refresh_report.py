#!/usr/bin/env python3
"""Refresh the Westport fishing report.

Pulls live NOAA tide predictions (public CO-OPS API, no key needed), then
sends the current index.html plus that tide data to the Claude API with web
search enabled, asking it to rewrite the report's content (species, spots,
tides, sources) while leaving the page's design/CSS/script untouched.

Requires:
    ANTHROPIC_API_KEY  - your Anthropic API key (set as a secret in CI)
    SITE_URL           - the public URL this page will be hosted at, used in
                         the page's Share/Text buttons (optional; defaults
                         to a placeholder if unset)
"""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import date, timedelta

import anthropic

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
REPORT_PATH = os.path.join(REPO_ROOT, "index.html")

# NOAA CO-OPS stations covering the spots referenced in the report.
STATIONS = {
    "Saugatuck River (Westport)": "8468191",
    "South Norwalk": "8468448",
    "Southport (near Penfield Reef)": "8467726",
}

SITE_URL = os.environ.get("SITE_URL", "__SITE_URL__")


def fetch_tide_predictions(station_id: str, days: int = 8) -> str:
    """Fetch high/low tide predictions for the next `days` days from NOAA's
    public CO-OPS API (no API key required) and return a compact text table."""
    begin = date.today()
    end = begin + timedelta(days=days)
    params = {
        "product": "predictions",
        "application": "westport-fishing-report",
        "begin_date": begin.strftime("%Y%m%d"),
        "end_date": end.strftime("%Y%m%d"),
        "datum": "MLLW",
        "station": station_id,
        "time_zone": "lst_ldt",
        "units": "english",
        "interval": "hilo",
        "format": "json",
    }
    url = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=20) as resp:
        data = json.load(resp)

    predictions = data.get("predictions", [])
    lines = []
    for p in predictions:
        kind = "High" if p["type"] == "H" else "Low"
        lines.append(f"{p['t']}  {kind:>4}  {p['v']} ft")
    return "\n".join(lines) if lines else "(no predictions returned for this station)"


def build_tide_report() -> str:
    sections = []
    for name, station_id in STATIONS.items():
        try:
            table = fetch_tide_predictions(station_id)
        except Exception as exc:  # network hiccup, station outage, etc.
            table = f"(could not fetch NOAA data for station {station_id}: {exc})"
        sections.append(f"### {name} (NOAA station {station_id})\n{table}")
    return "\n\n".join(sections)


def main() -> None:
    with open(REPORT_PATH, "r", encoding="utf-8") as f:
        current_html = f.read()

    tide_report = build_tide_report()
    today = date.today().isoformat()

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env

    system_prompt = (
        "You maintain a single-file HTML fishing report for Westport, CT and "
        "the Western Long Island Sound. You are given the current page's full "
        "HTML and a table of REAL, freshly-fetched NOAA tide predictions for "
        "the next several days at three stations. Return the COMPLETE updated "
        "HTML file - same design system, same CSS, same structure, same share "
        "button script - with only the CONTENT refreshed:\n"
        "- masthead date/eyebrow and the conditions strip\n"
        "- the species report cards - use web_search to find this week's "
        "actual fishing conditions from sites like On The Water, "
        "ct-fishing.com, The Fisherman, and Fishbrain; do not invent catch "
        "reports\n"
        "- the local spots section\n"
        "- the Tides & Timing section - use ONLY the NOAA numbers provided "
        "below for any tide time or height you print; never invent one. "
        "Print the actual next few high/low times per station rather than "
        "only qualitative guidance, since real data is available.\n"
        "- the sources list, updated to whatever reports you actually used\n"
        "Do not change the CSS, the <script> block, or the overall layout. "
        "Keep the __SITE_URL__ placeholder in the script exactly as-is if you "
        "see it - it gets substituted after you respond. Output ONLY the raw "
        "HTML document, starting with <!doctype html> - no markdown code "
        "fences, no commentary before or after."
    )

    user_message = (
        f"Today's date: {today}\n\n"
        f"Fresh NOAA tide predictions (use these verbatim for any tide times you print):\n\n"
        f"{tide_report}\n\n"
        f"Current index.html to update:\n\n{current_html}"
    )

    with client.messages.stream(
        model="claude-opus-5",
        max_tokens=32000,
        tools=[{"type": "web_search_20260209", "name": "web_search"}],
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    ) as stream:
        response = stream.get_final_message()

    text_blocks = [b.text for b in response.content if b.type == "text"]
    new_html = "\n".join(text_blocks).strip()

    # Strip accidental markdown code fences if the model added them anyway.
    new_html = re.sub(r"^```(?:html)?\n", "", new_html)
    new_html = re.sub(r"\n```$", "", new_html)

    if not new_html or "<html" not in new_html.lower():
        raise RuntimeError("Model did not return a usable HTML document - aborting without overwriting index.html")

    # Make sure the configured site URL always ends up in the share links,
    # regardless of what the model did with the placeholder.
    new_html = new_html.replace("__SITE_URL__", SITE_URL)

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(new_html)

    print(f"Wrote updated report to {REPORT_PATH} ({len(new_html)} bytes)")


if __name__ == "__main__":
    main()
