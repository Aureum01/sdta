"""
state_department/country_travel_info_field.py

Endpoint : GET https://cadataapi.state.gov/api/CountryTravelInformation/{id}/{field}
Returns  : JSON — a quoted string containing raw HTML
Source   : US State Department Consular Affairs Data API

Fetches a single specific field from a country's travel information record.

Response shape:
    "<div style=\"margin-top:5px\">...HTML content...</div>"

The response is a JSON-encoded string (i.e. the entire body is a quoted
string, not an object or array).

Available fields:
    destination_description
    entry_exit_requirements
    health
    local_laws_and_special_circumstances
    safety_and_security
    travel_embassyAndConsulate
    travel_transportation

The {id} parameter is the State Dept internal 2-letter country code (e.g. "AR").
Maps directly to country_registry.py via by_state_dept().

Usage (module):
    from state_department.country_travel_info_field import fetch, FieldResult

    result = fetch("AR", "health")
    print(result.text)       # plain text
    print(result.html)       # raw HTML

Usage (CLI):
    python country_travel_info_field.py AR health
    python country_travel_info_field.py AR safety_and_security
    python country_travel_info_field.py AR entry_exit_requirements --html
    python country_travel_info_field.py MX travel_embassyAndConsulate --json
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
ENDPOINT = "/api/CountryTravelInformation/{country_code}/{field}"
HEADERS  = {"User-Agent": "travelrisk/1.0 (+https://github.com/Aureum01/StateGovTravelAdvisory)"}

VALID_FIELDS = [
    "destination_description",
    "entry_exit_requirements",
    "health",
    "local_laws_and_special_circumstances",
    "safety_and_security",
    "travel_embassyAndConsulate",
    "travel_transportation",
]

# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------

@dataclass
class FieldResult:
    """
    Result of a single field fetch.

    Attributes:
        country_code : State Dept 2-letter code (e.g. "AR").
        field        : Field name requested (e.g. "health").
        html         : Raw HTML content as returned by the API.
        text         : Plain text with HTML tags stripped and entities decoded.
    """
    country_code: str
    field:        str
    html:         Optional[str]
    text:         Optional[str]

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

def fetch(country_code: str, field: str, timeout: int = 15) -> Optional[FieldResult]:
    """
    Fetch a single field from a country's travel information record.

    Args:
        country_code: State Dept internal 2-letter country code, e.g. "AR".
                      Automatically uppercased.
        field:        Field name to retrieve. One of:
                          destination_description
                          entry_exit_requirements
                          health
                          local_laws_and_special_circumstances
                          safety_and_security
                          travel_embassyAndConsulate
                          travel_transportation
        timeout:      Request timeout in seconds.

    Returns:
        FieldResult dataclass with both html and text variants,
        or None if the country or field is not found.
    """
    code = country_code.strip().upper()
    url  = f"{BASE_URL}{ENDPOINT.format(country_code=code, field=field.strip())}"

    try:
        response = _get(url, timeout=timeout)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return None
        raise

    # Response is a JSON-encoded string — the entire body is a quoted HTML string
    raw_html = response.json()
    if not raw_html or not isinstance(raw_html, str):
        return None

    return FieldResult(
        country_code = code,
        field        = field,
        html         = raw_html,
        text         = _strip_html(raw_html),
    )

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Fetch a specific field from a country's travel information."
    )
    parser.add_argument("country_code", type=str,
                        help="State Dept 2-letter country code (e.g. AR, FR, MX)")
    parser.add_argument("field", type=str, choices=VALID_FIELDS,
                        help="Field to retrieve")
    parser.add_argument("--html",    action="store_true",
                        help="Output raw HTML instead of plain text")
    parser.add_argument("--json",    action="store_true",
                        help="Output as JSON with both html and text variants")
    parser.add_argument("--timeout", type=int, default=15)
    args = parser.parse_args()

    try:
        result = fetch(args.country_code, args.field, timeout=args.timeout)
    except httpx.HTTPStatusError as e:
        print(f"HTTP error {e.response.status_code}: {e.response.text[:200]}", file=sys.stderr)
        sys.exit(1)

    if result is None:
        print(f"No data found for '{args.country_code.upper()}' / '{args.field}'.")
        sys.exit(0)

    if args.json:
        print(json.dumps(asdict(result), indent=2))
    elif args.html:
        print(result.html or "")
    else:
        print(result.text or "")