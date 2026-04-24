"""
debug_response.py — inspect raw API responses for all endpoints.
"""
import httpx

urls = [
    "https://cadataapi.state.gov/api/CountryTravelInformation/AR/health",
    "https://cadataapi.state.gov/api/CountryTravelInformation/AR",
]
headers = {"User-Agent": "travelrisk/1.0"}

for url in urls:
    r = httpx.get(url, headers=headers, follow_redirects=True)
    print("URL         :", url)
    print("Status      :", r.status_code)
    print("Content-Type:", r.headers.get("content-type"))
    print("First 300   :", r.text[:300])
    print()