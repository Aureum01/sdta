"""
state_department/state_dept_client.py

Unified client for US State Department Consular Affairs API endpoints.
Designed to integrate cleanly into the travelrisk package CLI as:

    travelrisk --state-gov <subcommand> [args]

Subcommands
-----------
  travel-advisory
      COUNTRY_CODE            Advisory for a specific country (e.g. ET, GL)
      --all                   All advisories
      --level N               Filter --all by exact level (1-4)
      --min-level N           Filter --all by minimum level (1-4)

  country-info
      COUNTRY_CODE            Full travel info for a specific country
      --field FIELD           Fetch a single field only (see below)

Valid --field values:
    destination_description
    entry_exit_requirements
    health
    local_laws_and_special_circumstances
    safety_and_security
    travel_embassyAndConsulate
    travel_transportation

Country codes are US State Dept internal 2-letter codes (e.g. AR, ET, GL).
Use country_registry.normalize() to resolve from ISO codes or country names.

Standalone usage
----------------
    python state_dept_client.py travel-advisory ET
    python state_dept_client.py travel-advisory ET --json
    python state_dept_client.py travel-advisory --all
    python state_dept_client.py travel-advisory --all --level 4
    python state_dept_client.py travel-advisory --all --min-level 3

    python state_dept_client.py country-info AR
    python state_dept_client.py country-info AR --field health
    python state_dept_client.py country-info AR --field safety_and_security
    python state_dept_client.py country-info AR --json

Programmatic usage
------------------
    from state_department.state_dept_client import StateDeptClient

    client = StateDeptClient()

    # Travel advisories
    advisory   = client.travel_advisory("ET")
    advisories = client.travel_advisories_all(min_level=3)

    # Country info
    info  = client.country_info("AR")
    field = client.country_info_field("AR", "health")
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from typing import Optional

# ---------------------------------------------------------------------------
# Imports from individual scripts — two-path fallback
# ---------------------------------------------------------------------------

try:
    from state_department.travel_advisories_all        import fetch as _fetch_advisories_all, TravelAdvisory
    from state_department.travel_advisory_by_country   import fetch as _fetch_advisory
    from state_department.country_travel_info_by_country import fetch as _fetch_country_info, CountryTravelInfo
    from state_department.country_travel_info_field    import fetch as _fetch_country_field,  FieldResult
except ImportError:
    from travel_advisories_all          import fetch as _fetch_advisories_all, TravelAdvisory
    from travel_advisory_by_country     import fetch as _fetch_advisory
    from country_travel_info_by_country import fetch as _fetch_country_info,   CountryTravelInfo
    from country_travel_info_field      import fetch as _fetch_country_field,  FieldResult

__all__ = [
    "StateDeptClient",
    "TravelAdvisory",
    "CountryTravelInfo",
    "FieldResult",
]

# ---------------------------------------------------------------------------
# Unified client
# ---------------------------------------------------------------------------

class StateDeptClient:
    """
    Unified client for US State Department Consular Affairs API endpoints.

    Instantiate once and reuse across the travelrisk package.
    """

    # ------------------------------------------------------------------
    # Travel Advisories
    # ------------------------------------------------------------------

    def travel_advisory(
        self, country_code: str, timeout: int = 15
    ) -> Optional[TravelAdvisory]:
        """
        Advisory for a specific country.

        Args:
            country_code: State Dept 2-letter code, e.g. "ET", "GL", "FR".
        """
        return _fetch_advisory(country_code, timeout=timeout)

    def travel_advisories_all(
        self,
        level: Optional[int] = None,
        min_level: Optional[int] = None,
        timeout: int = 30,
    ) -> list[TravelAdvisory]:
        """
        All current travel advisories, with optional level filtering.

        Args:
            level:     Return only advisories at this exact level (1-4).
            min_level: Return only advisories at or above this level (1-4).
            timeout:   Request timeout in seconds.
        """
        advisories = _fetch_advisories_all(timeout=timeout)
        if level is not None:
            advisories = [a for a in advisories if a.level == level]
        if min_level is not None:
            advisories = [a for a in advisories if a.level is not None and a.level >= min_level]
        return advisories

    # ------------------------------------------------------------------
    # Country Travel Information
    # ------------------------------------------------------------------

    def country_info(
        self, country_code: str, timeout: int = 15
    ) -> Optional[CountryTravelInfo]:
        """
        Full travel information for a specific country.

        Args:
            country_code: State Dept 2-letter code, e.g. "AR", "FR", "MX".
        """
        return _fetch_country_info(country_code, timeout=timeout)

    def country_info_field(
        self, country_code: str, field: str, timeout: int = 15
    ) -> Optional[FieldResult]:
        """
        A single field from a country's travel information.

        Args:
            country_code: State Dept 2-letter code, e.g. "AR".
            field:        One of: destination_description, entry_exit_requirements,
                          health, local_laws_and_special_circumstances,
                          safety_and_security, travel_embassyAndConsulate,
                          travel_transportation.
        """
        return _fetch_country_field(country_code, field, timeout=timeout)


# ---------------------------------------------------------------------------
# CLI helpers
# ---------------------------------------------------------------------------

FIELD_CHOICES = [
    "destination_description",
    "entry_exit_requirements",
    "health",
    "local_laws_and_special_circumstances",
    "safety_and_security",
    "travel_embassyAndConsulate",
    "travel_transportation",
]

LEVEL_LABELS = {
    1: "Exercise Normal Precautions",
    2: "Exercise Increased Caution",
    3: "Reconsider Travel",
    4: "Do Not Travel",
}


def _print_advisory(a: TravelAdvisory) -> None:
    level_str = f"Level {a.level}: {LEVEL_LABELS.get(a.level, '?')}" if a.level else "Level ?"
    print(f"{a.country_name or a.country_code} — {level_str}")
    if a.updated:
        print(f"  Updated : {a.updated}")
    if a.link:
        print(f"  URL     : {a.link}")
    if a.summary_text:
        preview = a.summary_text[:300] + ("..." if len(a.summary_text) > 300 else "")
        print(f"  Summary : {preview}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        prog="state_dept_client",
        description="US State Department travel data — unified CLI"
    )
    sub = parser.add_subparsers(dest="group", required=True)

    # ── travel-advisory ─────────────────────────────────────────────
    p_adv = sub.add_parser("travel-advisory", help="Country travel advisories")
    p_adv.add_argument("country_code", type=str, nargs="?", default=None,
                       help="State Dept 2-letter country code (e.g. ET, GL, FR)")
    p_adv.add_argument("--all",       action="store_true",
                       help="Fetch all advisories")
    p_adv.add_argument("--level",     type=int, choices=[1, 2, 3, 4], default=None,
                       help="Filter --all: exact advisory level")
    p_adv.add_argument("--min-level", type=int, choices=[1, 2, 3, 4], default=None,
                       dest="min_level",
                       help="Filter --all: minimum advisory level")
    p_adv.add_argument("--json",      action="store_true")
    p_adv.add_argument("--timeout",   type=int, default=30)

    # ── country-info ─────────────────────────────────────────────────
    p_info = sub.add_parser("country-info", help="Country travel information")
    p_info.add_argument("country_code", type=str,
                        help="State Dept 2-letter country code (e.g. AR, FR, MX)")
    p_info.add_argument("--field",   type=str, choices=FIELD_CHOICES, default=None,
                        help="Fetch a single field only")
    p_info.add_argument("--json",    action="store_true")
    p_info.add_argument("--timeout", type=int, default=15)

    args = parser.parse_args()
    client = StateDeptClient()

    # ── travel-advisory dispatch ─────────────────────────────────────
    if args.group == "travel-advisory":
        if not args.all and not args.country_code:
            parser.error("travel-advisory requires a country code or --all")
        try:
            if args.all:
                results = client.travel_advisories_all(
                    level=args.level, min_level=args.min_level, timeout=args.timeout
                )
                if not results:
                    print("No advisories found.")
                    sys.exit(0)
                if args.json:
                    print(json.dumps([asdict(a) for a in results], indent=2))
                else:
                    print(f"{len(results)} advisories:\n")
                    for a in results:
                        _print_advisory(a)
                        print()
            else:
                result = client.travel_advisory(args.country_code, timeout=args.timeout)
                if result is None:
                    print(f"No advisory found for '{args.country_code.upper()}'.")
                    sys.exit(0)
                if args.json:
                    print(json.dumps(asdict(result), indent=2))
                else:
                    _print_advisory(result)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    # ── country-info dispatch ─────────────────────────────────────────
    elif args.group == "country-info":
        try:
            if args.field:
                result = client.country_info_field(
                    args.country_code, args.field, timeout=args.timeout
                )
                if result is None:
                    print(f"No data for '{args.country_code.upper()}' / '{args.field}'.")
                    sys.exit(0)
                if args.json:
                    print(json.dumps(asdict(result), indent=2))
                else:
                    print(result.text or "")
            else:
                info = client.country_info(args.country_code, timeout=args.timeout)
                if info is None:
                    print(f"No information found for '{args.country_code.upper()}'.")
                    sys.exit(0)
                if args.json:
                    print(json.dumps(asdict(info), indent=2))
                else:
                    print(f"=== {info.geopoliticalarea} ({info.tag}) ===")
                    print(f"Last updated: {info.last_update_date}\n")
                    for title, content in [
                        ("Safety & Security",       info.safety_and_security_text),
                        ("Entry/Exit Requirements", info.entry_exit_requirements_text),
                        ("Health",                  info.health_text),
                        ("Local Laws",              info.local_laws_and_special_circumstances_text),
                        ("Transportation",          info.travel_transportation_text),
                        ("Embassy & Consulate",     info.travel_embassy_and_consulate_text),
                    ]:
                        if content:
                            preview = content[:400] + ("..." if len(content) > 400 else "")
                            print(f"--- {title} ---\n{preview}\n")
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)