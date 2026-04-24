"""
state_department/travel_advisories_all.py

Endpoint : GET https://cadataapi.state.gov/api/TravelAdvisories
Returns  : JSON — array of advisory objects
Source   : US State Department Consular Affairs Data API

Fetches all current US State Department travel advisories.

Response shape (per item):
    {
        "Title":     "Ethiopia - Level 3: Reconsider Travel",
        "Link":      "https://travel.state.gov/...",
        "Category":  ["ET"],
        "Summary":   "<p>HTML content...</p>",
        "Published": "2026-03-31T20:00:00-04:00",
        "Updated":   "2026-03-31T20:00:00-04:00",
        "id":        "https://travel.state.gov/..."
    }

Category[0] is the State Dept internal 2-letter country code.
Maps directly to country_registry.py via by_state_dept().

Usage (module):
    from state_department.travel_advisories_all import fetch, TravelAdvisory
    advisories = fetch()
    for a in advisories:
        print(a.country_code, a.level, a.country_name)

    # Cross-reference with country_registry
    from travelrisk.normalizer.country_registry import by_state_dept
    for a in advisories:
        record = by_state_dept(a.country_code)
        if record:
            print(record.iso2, record.name, a.level)

Usage (CLI):
    python travel_advisories_all.py
    python travel_advisories_all.py --json
    python travel_advisories_all.py --level 3
    python travel_advisories_all.py --min-level 3
"""

from __future__ import annotations

import html
import json
import re
import sys
from dataclasses import asdict, dataclass
from typing import Any, Optional

import httpx

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BASE_URL = "https://cadataapi.state.gov"
ENDPOINT = "/api/TravelAdvisories"
HEADERS  = {"User-Agent": "travelrisk/1.0 (+https://github.com/Aureum01/StateGovTravelAdvisory)"}

_LEVEL_RE = re.compile(r"Level\s+(\d)", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------

@dataclass
class TravelAdvisory:
    """
    A single US State Department travel advisory entry.

    Attributes:
        country_code  : State Dept internal 2-letter code (e.g. "ET").
                        Use country_registry.by_state_dept() to resolve
                        to a full CountryRecord with ISO codes etc.
        country_name  : Country name parsed from the title (e.g. "Ethiopia").
        level         : Advisory level integer 1-4, or None if unparseable.
                            1 = Exercise Normal Precautions
                            2 = Exercise Increased Caution
                            3 = Reconsider Travel
                            4 = Do Not Travel
        level_label   : Full level description (e.g. "Level 3: Reconsider Travel").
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
    def from_dict(cls, d: dict[str, Any]) -> "TravelAdvisory":
        """Parse a single advisory JSON object into a TravelAdvisory dataclass."""
        title        = d.get("Title")
        summary_html = d.get("Summary")
        summary_text = _strip_html(summary_html) if summary_html else None

        # Category is a list — first element is the State Dept country code
        category     = d.get("Category") or []
        country_code = category[0].strip() if category else None

        level, level_label = _parse_level(title)
        country_name       = _parse_country_name(title)

        return cls(
            country_code = country_code,
            country_name = country_name,
            level        = level,
            level_label  = level_label,
            title        = title,
            summary_html = summary_html,
            summary_text = summary_text,
            link         = d.get("Link"),
            published    = d.get("Published"),
            updated      = d.get("Updated"),
        )

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strip_html(raw: str) -> str:
    """Remove HTML tags and decode entities, returning plain text."""
    no_tags = re.sub(r"<[^>]+>", " ", raw)
    clean   = re.sub(r"\s+", " ", no_tags).strip()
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
    """Extract country name from title (everything before ' - Level')."""
    if not title:
        return None
    parts = re.split(r"\s+-\s+Level", title, maxsplit=1)
    return parts[0].strip() if parts else None

# ---------------------------------------------------------------------------
# HTTP (mock-patchable)
# ---------------------------------------------------------------------------

def _get(url: str, timeout: int = 30) -> httpx.Response:
    """Perform GET request. Isolated for test-mocking."""
    response = httpx.get(url, headers=HEADERS, timeout=timeout, follow_redirects=True)
    response.raise_for_status()
    return response

# ---------------------------------------------------------------------------
# Core fetch
# ---------------------------------------------------------------------------

def fetch(timeout: int = 30) -> list[TravelAdvisory]:
    """
    Fetch all current US State Department travel advisories.

    Args:
        timeout: Request timeout in seconds. Defaults to 30 — the full
                 dataset covers ~200 countries.

    Returns:
        List of TravelAdvisory dataclasses, one per country/region,
        ordered as returned by the API (most recently updated first).
    """
    url  = f"{BASE_URL}{ENDPOINT}"
    data = _get(url, timeout=timeout).json()
    return [TravelAdvisory.from_dict(item) for item in data]

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Fetch all US State Department travel advisories."
    )
    parser.add_argument("--json",      action="store_true", help="Output as JSON")
    parser.add_argument("--level",     type=int, choices=[1, 2, 3, 4], default=None,
                        help="Filter: only show advisories at this exact level")
    parser.add_argument("--min-level", type=int, choices=[1, 2, 3, 4], default=None,
                        help="Filter: only show advisories at or above this level")
    parser.add_argument("--timeout",   type=int, default=30)
    args = parser.parse_args()

    try:
        advisories = fetch(timeout=args.timeout)
    except httpx.HTTPStatusError as e:
        print(f"HTTP error {e.response.status_code}: {e.response.text[:200]}", file=sys.stderr)
        sys.exit(1)

    if args.level is not None:
        advisories = [a for a in advisories if a.level == args.level]
    if args.min_level is not None:
        advisories = [a for a in advisories if a.level is not None and a.level >= args.min_level]

    if not advisories:
        print("No advisories found matching the given filters.")
        sys.exit(0)

    if args.json:
        print(json.dumps([asdict(a) for a in advisories], indent=2))
    else:
        LEVEL_LABELS = {
            1: "Normal Precautions",
            2: "Increased Caution",
            3: "Reconsider Travel",
            4: "Do Not Travel",
        }
        print(f"{len(advisories)} advisories:\n")
        for a in advisories:
            level_str = f"L{a.level} - {LEVEL_LABELS.get(a.level, '?')}" if a.level else "L? - Unknown"
            print(f"[{level_str}] {a.country_name or a.country_code or '?'}")
            if a.updated:
                print(f"     Updated : {a.updated}")
            if a.link:
                print(f"     URL     : {a.link}")
            if a.summary_text:
                preview = a.summary_text[:200] + ("..." if len(a.summary_text) > 200 else "")
                print(f"     Summary : {preview}")
            print()