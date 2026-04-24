"""
state_department/country_travel_info_by_country.py

Endpoint : GET https://cadataapi.state.gov/api/CountryTravelInformation/{tag}
Returns  : JSON — array containing a single country object
Source   : US State Department Consular Affairs Data API

Fetches full travel information for a specific country.

Response shape:
    [{
        "tag": "AR",
        "geopoliticalarea": "Argentina",
        "travel_transportation": "<div>...HTML...</div>",
        "entry_exit_requirements": "<div>...HTML...</div>",
        "health": "<div>...HTML...</div>",
        "safety_and_security": "<div>...HTML...</div>",
        "local_laws_and_special_circumstances": "<div>...HTML...</div>",
        "destination_description": "<div>...HTML...</div>",
        "travel_embassyAndConsulate": "...HTML...",
        "last_update_date": "Last Updated: March 11, 2025"
    }]

All HTML fields are stored as-is in *_html attributes and also provided
as stripped plain text in *_text attributes.

The `tag` field maps directly to country_registry.py via by_state_dept().

Usage (module):
    from state_department.country_travel_info_by_country import fetch, CountryTravelInfo
    info = fetch("AR")
    print(info.geopoliticalarea)
    print(info.safety_and_security_text)
    print(info.travel_embassy_and_consulate_text)

Usage (CLI):
    python country_travel_info_by_country.py AR
    python country_travel_info_by_country.py AR --json
    python country_travel_info_by_country.py AR --field safety_and_security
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
ENDPOINT = "/api/CountryTravelInformation/{tag}"
HEADERS  = {"User-Agent": "travelrisk/1.0 (+https://github.com/Aureum01/StateGovTravelAdvisory)"}

# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------

@dataclass
class CountryTravelInfo:
    """
    Full travel information record for a single country.

    Each HTML field has a corresponding _text variant with tags stripped.

    Attributes:
        tag                                       : State Dept 2-letter code (e.g. "AR").
        geopoliticalarea                          : Country name (plain text).
        last_update_date                          : Update date string.
        destination_description_html              : Raw HTML.
        destination_description_text              : Plain text.
        entry_exit_requirements_html              : Raw HTML.
        entry_exit_requirements_text              : Plain text.
        health_html                               : Raw HTML.
        health_text                               : Plain text.
        local_laws_and_special_circumstances_html : Raw HTML.
        local_laws_and_special_circumstances_text : Plain text.
        safety_and_security_html                  : Raw HTML.
        safety_and_security_text                  : Plain text.
        travel_embassy_and_consulate_html         : Raw HTML.
        travel_embassy_and_consulate_text         : Plain text.
        travel_transportation_html                : Raw HTML.
        travel_transportation_text                : Plain text.
    """
    tag:                                          Optional[str]
    geopoliticalarea:                             Optional[str]
    last_update_date:                             Optional[str]
    destination_description_html:                 Optional[str]
    destination_description_text:                 Optional[str]
    entry_exit_requirements_html:                 Optional[str]
    entry_exit_requirements_text:                 Optional[str]
    health_html:                                  Optional[str]
    health_text:                                  Optional[str]
    local_laws_and_special_circumstances_html:    Optional[str]
    local_laws_and_special_circumstances_text:    Optional[str]
    safety_and_security_html:                     Optional[str]
    safety_and_security_text:                     Optional[str]
    travel_embassy_and_consulate_html:            Optional[str]
    travel_embassy_and_consulate_text:            Optional[str]
    travel_transportation_html:                   Optional[str]
    travel_transportation_text:                   Optional[str]

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CountryTravelInfo":
        """Parse a single country JSON object into a CountryTravelInfo dataclass."""

        def html_field(key: str) -> Optional[str]:
            val = d.get(key)
            return val if isinstance(val, str) and val.strip() else None

        def text_field(key: str) -> Optional[str]:
            raw = html_field(key)
            return _strip_html(raw) if raw else None

        return cls(
            tag                                       = d.get("tag"),
            geopoliticalarea                          = d.get("geopoliticalarea"),
            last_update_date                          = d.get("last_update_date"),
            destination_description_html              = html_field("destination_description"),
            destination_description_text              = text_field("destination_description"),
            entry_exit_requirements_html              = html_field("entry_exit_requirements"),
            entry_exit_requirements_text              = text_field("entry_exit_requirements"),
            health_html                               = html_field("health"),
            health_text                               = text_field("health"),
            local_laws_and_special_circumstances_html = html_field("local_laws_and_special_circumstances"),
            local_laws_and_special_circumstances_text = text_field("local_laws_and_special_circumstances"),
            safety_and_security_html                  = html_field("safety_and_security"),
            safety_and_security_text                  = text_field("safety_and_security"),
            travel_embassy_and_consulate_html         = html_field("travel_embassyAndConsulate"),
            travel_embassy_and_consulate_text         = text_field("travel_embassyAndConsulate"),
            travel_transportation_html                = html_field("travel_transportation"),
            travel_transportation_text                = text_field("travel_transportation"),
        )

    def get_field(self, field_name: str) -> Optional[str]:
        """
        Return a specific field by name. Accepts the raw API field name,
        or the dataclass attribute name with _html / _text suffix.

        Examples:
            info.get_field("safety_and_security")       → plain text
            info.get_field("safety_and_security_html")  → raw HTML
            info.get_field("safety_and_security_text")  → plain text
        """
        val = getattr(self, field_name, None)
        if val is not None:
            return val
        # Try _text suffix for bare API field names
        return getattr(self, f"{field_name}_text", None)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strip_html(raw: str) -> str:
    """Remove HTML tags and decode entities, returning plain text."""
    no_tags = re.sub(r"<[^>]+>", " ", raw)
    clean   = re.sub(r"\s+", " ", no_tags).strip()
    return html.unescape(clean)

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

def fetch(tag: str, timeout: int = 15) -> Optional[CountryTravelInfo]:
    """
    Fetch full travel information for a specific country.

    Args:
        tag:     State Dept internal 2-letter country code, e.g. "AR".
                 Automatically uppercased.
                 Use country_registry.normalize() to resolve from ISO codes,
                 country names, or other identifiers.
        timeout: Request timeout in seconds.

    Returns:
        CountryTravelInfo dataclass, or None if not found.
    """
    url = f"{BASE_URL}{ENDPOINT.format(tag=tag.strip().upper())}"
    try:
        response = _get(url, timeout=timeout)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return None
        raise

    data = response.json()
    if not data:
        return None
    return CountryTravelInfo.from_dict(data[0])

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    AVAILABLE_FIELDS = [
        "destination_description",
        "entry_exit_requirements",
        "health",
        "local_laws_and_special_circumstances",
        "safety_and_security",
        "travel_embassy_and_consulate",
        "travel_transportation",
        "last_update_date",
        "geopoliticalarea",
    ]

    parser = argparse.ArgumentParser(
        description="Fetch full travel information for a specific country."
    )
    parser.add_argument("tag", type=str,
                        help="State Dept 2-letter country code (e.g. AR, FR, MX)")
    parser.add_argument("--json",  action="store_true",
                        help="Output full record as JSON")
    parser.add_argument("--field", type=str, default=None,
                        choices=AVAILABLE_FIELDS,
                        help="Print only a specific field (plain text)")
    parser.add_argument("--timeout", type=int, default=15)
    args = parser.parse_args()

    try:
        info = fetch(args.tag, timeout=args.timeout)
    except httpx.HTTPStatusError as e:
        print(f"HTTP error {e.response.status_code}: {e.response.text[:200]}", file=sys.stderr)
        sys.exit(1)

    if info is None:
        print(f"No travel information found for '{args.tag.upper()}'.")
        sys.exit(0)

    if args.json:
        print(json.dumps(asdict(info), indent=2))
    elif args.field:
        value = info.get_field(args.field)
        print(value or f"Field '{args.field}' not available for {args.tag.upper()}.")
    else:
        print(f"=== {info.geopoliticalarea} ({info.tag}) ===")
        print(f"Last updated: {info.last_update_date}")
        print()
        sections = [
            ("Safety & Security",       info.safety_and_security_text),
            ("Entry/Exit Requirements", info.entry_exit_requirements_text),
            ("Health",                  info.health_text),
            ("Local Laws",              info.local_laws_and_special_circumstances_text),
            ("Transportation",          info.travel_transportation_text),
            ("Embassy & Consulate",     info.travel_embassy_and_consulate_text),
        ]
        for title, content in sections:
            if content:
                preview = content[:400] + ("..." if len(content) > 400 else "")
                print(f"--- {title} ---")
                print(preview)
                print()