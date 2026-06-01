"""Print full database resource details."""
import asyncio, os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("SPECTRUM_BASE_URL", "http://127.0.0.1:18080")
os.environ.setdefault("SPECTRUM_USERNAME", "admin")
os.environ.setdefault("SPECTRUM_PASSWORD", "admin")

import httpx
from connector.services.session_manager import SpectrumSessionManager

async def main():
    base = os.environ["SPECTRUM_BASE_URL"]
    sm = SpectrumSessionManager(base, os.environ["SPECTRUM_USERNAME"], os.environ["SPECTRUM_PASSWORD"], 60)
    token = await sm.get_token()
    h = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    async with httpx.AsyncClient(timeout=15) as c:

        # Get full dictionary details for USA only (all territories share same db)
        print("=" * 65)
        print("GEOCODING DATABASES (USA)")
        print("=" * 65)
        r = await c.get(f"{base}/rest/GlobalGeocode/dictionaries.json",
                        params={"country": "USA"}, headers=h)
        data = r.json()
        dicts = data.get("dictionaries", [])
        for d in dicts:
            print(f"  Repository   : {d.get('repositoryName', '')}")
            print(f"  Source       : {d.get('source', '')}")
            print(f"  Vintage      : {d.get('vintage', '(not reported)')}")
            print(f"  Custom       : {d.get('customDictionary', False)}")
            desc = d.get('description') or d.get('name') or ''
            if desc:
                print(f"  Description  : {desc}")
            print()

        # Supported countries/territories
        print("=" * 65)
        print("SUPPORTED COUNTRIES / TERRITORIES")
        print("=" * 65)
        caps = await c.get(f"{base}/rest/GlobalGeocode/capabilities", headers=h)
        cap_data = caps.json()
        country_list = cap_data.get("supportedCountries", [])
        engines = cap_data.get("geocodingEngines", [])
        print(f"  Engine(s)    : {', '.join(engines)}")
        print(f"  Countries    : {', '.join(country_list)}")
        print(f"  (Note: All territories use the same US TomTom dataset — us.gsd)")

        # Get DB version from a live geocode result
        print()
        print("=" * 65)
        print("LIVE DATABASE VERSION CHECK (from geocode result)")
        print("=" * 65)
        geo_payload = {
            "type": "ADDRESS",
            "preferences": {"maxReturnedCandidates": 1, "returnAllCandidateInfo": True},
            "addresses": [{"mainAddressLine": "1 Global View Troy NY 12180", "country": "USA"}]
        }
        r2 = await c.post(f"{base}/rest/GlobalGeocode/geocode.json",
                          json=geo_payload, headers=h)
        if r2.status_code == 200:
            d2 = r2.json()
            responses = d2.get("responses", [])
            if responses:
                candidates = responses[0].get("candidates", [])
                if candidates:
                    cf = candidates[0].get("address", {}).get("customFields", {})
                    print(f"  DATATYPE_NAME    : {cf.get('DATATYPE_NAME', 'N/A')}")
                    print(f"  DATABASE_VERSION : {cf.get('DATABASE_VERSION', 'N/A')}")
                    print(f"  EXPIRATION_DATE  : {cf.get('EXPIRATION_DATE', 'N/A')}")
                    print(f"  MATCHED_DB       : {cf.get('MATCHED_DB', 'N/A')}")

        # Check what GetCandidateAddresses returns for DB info (US CODER dataset)
        print()
        print("=" * 65)
        print("US ADDRESS CODER DATABASE")
        print("=" * 65)
        r3 = await c.get(f"{base}/rest/GetCandidateAddresses?_wadl", headers=h)
        print(f"  GetCandidateAddresses WADL: HTTP {r3.status_code}")

        # ReverseGeoTAX — check available operations
        print()
        print("=" * 65)
        print("GEOTAX / TAX DATABASE")
        print("=" * 65)
        r4 = await c.get(f"{base}/rest/ReverseGeoTAXInfoLookup?_wadl", headers=h)
        print(f"  ReverseGeoTAXInfoLookup WADL: HTTP {r4.status_code}")
        r5 = await c.get(f"{base}/rest/AssignGeoTAXInfo?_wadl", headers=h)
        print(f"  AssignGeoTAXInfo WADL: HTTP {r5.status_code}")

        # GeoEnrichment
        print()
        print("=" * 65)
        print("GEO ENRICHMENT DATABASE")
        print("=" * 65)
        r6 = await c.get(f"{base}/rest/GeoEnrichmentLookup?_wadl", headers=h)
        print(f"  GeoEnrichmentLookup WADL: HTTP {r6.status_code}")

    await sm.invalidate()

asyncio.run(main())

