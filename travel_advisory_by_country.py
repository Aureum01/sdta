"""
state_department/travel_advisory_by_country.py

Endpoint : GET https://cadataapi.state.gov/api/TravelAdvisories/{id}
Returns  : JSON — array with a single advisory object
Source   : US State Department Consular Affairs Data API

Fetches the current travel advisory for a specific country using the
State Department's internal 2-letter country code (e.g. "GL" for
Greenland, "ET" for Ethiopia).

These codes map directly to country_registry.py — use by_state_dept()
or normalize() to resolve from ISO codes, country names, etc.

JSON shape (single item in array):
    {
        "Title":     "Ethiopia - Level 3: Reconsider Travel",
        "Link":      "https://travel.state.gov/...",
        "Category":  ["ET"],
        "Summary":   "<p>HTML content...</p>",
        "Published": "...",
        "Updated":   "..."
    }

Usage (module):
    from state_department.travel_advisory_by_country import fetch, TravelAdvisory

    advisory = fetch("GL")
    print(advisory.country_name, advisory.level, advisory.level_label)

    # Resolve from ISO2 first, then fetch
    from travelrisk.normalizer.country_registry import by_iso2
    record = by_iso2("GL")
    advisory = fetch(record.state_dept_code)

Usage (CLI):
    python travel_advisory_by_country.py GL
    python travel_advisory_by_country.py ET --json
    python travel_advisory_by_country.py FR
"""

from __future__ import annotations

import html
import json
import re
import sys
from dataclasses import asdict, dataclass
from typing import Optional

import httpx

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BASE_URL = "https://cadataapi.state.gov"
ENDPOINT = "/api/TravelAdvisories/{country_code}"
HEADERS  = {"User-Agent": "travelrisk/1.0 (+https://github.com/Aureum01/StateGovTravelAdvisory)"}

_LEVEL_RE = re.compile(r"Level\s+(\d)", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------

@dataclass
class TravelAdvisory:
    """
    A US State Department travel advisory for a single country.

    Attributes:
        country_code  : State Dept internal 2-letter code (e.g. "GL").
                        Use country_registry.by_state_dept() to resolve
                        to a full CountryRecord with ISO codes etc.
        country_name  : Country name parsed from the title (e.g. "Greenland").
        level         : Advisory level integer 1-4, or None if unparseable.
                            1 = Exercise Normal Precautions
                            2 = Exercise Increased Caution
                            3 = Reconsider Travel
                            4 = Do Not Travel
        level_label   : Full level description (e.g. "Level 2: Exercise Increased Caution").
        title         : Full advisory title string.
        summary_html  : Raw HTML summary as returned by the API.
        summary_text  : Summary with HTML tags stripped (plain text).
        link          : URL to the full advisory page on travel.state.gov.
        published     : ISO 8601 publish timestamp string.
        updated       : ISO 8601 last-updated timestamp string.
    """
    country_code:  Optional[str]
    country_name:  Optional[str]
    level:         Optional[int]
    level_label:   Optional[str]
    title:         Optional[str]
    summary_html:  Optional[str]
    summary_text:  Optional[str]
    link:          Optional[str]
    published:     Optional[str]
    updated:       Optional[str]

    @classmethod
    def from_dict(cls, d: dict) -> "TravelAdvisory":
        """Parse a single advisory JSON object into a TravelAdvisory dataclass."""
        title        = d.get("Title")
        summary_html = d.get("Summary")
        summary_text = _strip_html(summary_html) if summary_html else None
        level, level_label = _parse_level(title)
        country_name = _parse_country_name(title)

        # Category is a list e.g. ["ET"] — take first element
        category = d.get("Category") or []
        country_code = category[0].strip() if category else None

        return cls(
            country_code  = country_code,
            country_name  = country_name,
            level         = level,
            level_label   = level_label,
            title         = title,
            summary_html  = summary_html,
            summary_text  = summary_text,
            link          = d.get("Link"),
            published     = d.get("Published"),
            updated       = d.get("Updated"),
        )

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strip_html(raw: str) -> str:
    """Remove HTML tags and decode entities, returning plain text."""
    no_tags = re.sub(r"<[^>]+>", " ", raw)
    clean = re.sub(r"\s+", " ", no_tags).strip()
    return html.unescape(clean)


def _parse_level(title: Optional[str]) -> tuple[Optional[int], Optional[str]]:
    """Extract advisory level integer and label from a title string.

    Example:
        "Ethiopia - Level 3: Reconsider Travel" → (3, "Level 3: Reconsider Travel")
    """
    if not title:
        return None, None
    match = _LEVEL_RE.search(title)
    if not match:
        return None, None
    level = int(match.group(1))
    label = title[match.start():].strip()
    return level, label


def _parse_country_name(title: Optional[str]) -> Optional[str]:
    """Extract country name from the title (everything before ' - Level')."""
    if not title:
        return None
    parts = re.split(r"\s+-\s+Level", title, maxsplit=1)
    return parts[0].strip() if parts else None

# ---------------------------------------------------------------------------
# HTTP (mock-patchable)
# ---------------------------------------------------------------------------

def _get(url: str, timeout: int = 15) -> httpx.Response:
    """Perform GET request. Isolated for test-mocking."""
    response = httpx.get(url, headers=HEADERS, timeout=timeout, follow_redirects=True)
    response.raise_for_status()
    return response

# ---------------------------------------------------------------------------
# Core fetch
# ---------------------------------------------------------------------------

def fetch(country_code: str, timeout: int = 15) -> Optional[TravelAdvisory]:
    """
    Fetch the current travel advisory for a specific country.

    Args:
        country_code: State Dept internal 2-letter country code, e.g. "GL"
                      for Greenland, "ET" for Ethiopia, "FR" for France.
                      Automatically uppercased.
                      Use country_registry.normalize() to resolve from
                      ISO codes, country names, or other identifiers.
        timeout:      Request timeout in seconds.

    Returns:
        TravelAdvisory dataclass, or None if no advisory found.
    """
    url = f"{BASE_URL}{ENDPOINT.format(country_code=country_code.strip().upper())}"
    try:
        response = _get(url, timeout=timeout)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return None
        raise

    data = response.json()
    # Response is a JSON array — take first item
    if not data:
        return None
    return TravelAdvisory.from_dict(data[0])

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Fetch the travel advisory for a specific country."
    )
    parser.add_argument(
        "country_code",
        type=str,
        help="State Dept 2-letter country code (e.g. GL, ET, FR, MX)"
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Output as JSON instead of plain text"
    )
    parser.add_argument("--timeout", type=int, default=15)
    args = parser.parse_args()

    try:
        advisory = fetch(args.country_code, timeout=args.timeout)
    except httpx.HTTPStatusError as e:
        print(f"HTTP error {e.response.status_code}: {e.response.text[:200]}", file=sys.stderr)
        sys.exit(1)

    if advisory is None:
        print(f"No advisory found for country code '{args.country_code.upper()}'.")
        sys.exit(0)

    if args.json:
        print(json.dumps(asdict(advisory), indent=2))
    else:
        LEVEL_LABELS = {
            1: "Exercise Normal Precautions",
            2: "Exercise Increased Caution",
            3: "Reconsider Travel",
            4: "Do Not Travel",
        }
        level_str = f"Level {advisory.level}" if advisory.level else "Level ?"
        label_str = LEVEL_LABELS.get(advisory.level, "Unknown") if advisory.level else "Unknown"
        print(f"{advisory.country_name or advisory.country_code} — {level_str}: {label_str}")
        print()
        if advisory.updated:
            print(f"Last updated : {advisory.updated}")
        if advisory.link:
            print(f"Full advisory: {advisory.link}")
        print()
        if advisory.summary_text:
            print(advisory.summary_text)