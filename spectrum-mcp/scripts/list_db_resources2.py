"""Detailed database resource report for Spectrum."""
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

        # Full capabilities
        print("=" * 60)
        print("GLOBAL GEOCODE CAPABILITIES")
        print("=" * 60)
        r = await c.get(f"{base}/rest/GlobalGeocode/capabilities", headers=h)
        data = r.json()
        print(f"  Service        : {data.get('serviceName')}")
        print(f"  Core Version   : {data.get('coreVersion')}")
        engines = data.get("geocodingEngines", [])
        print(f"  Engines        : {', '.join(engines) if engines else 'none'}")
        countries = data.get("supportedCountries", [])
        print(f"  Countries ({len(countries)}) : {', '.join(countries)}")
        ops = [o.get("name") for o in data.get("supportedOperations", [])]
        print(f"  Operations     : {', '.join(ops)}")

        # Per-country geocode dictionaries
        print()
        print("=" * 60)
        print("GEOCODE DICTIONARIES (per country)")
        print("=" * 60)
        for iso in countries:
            r2 = await c.get(f"{base}/rest/GlobalGeocode/dictionaries.json",
                             params={"country": iso}, headers=h)
            if r2.status_code == 200:
                dd = r2.json()
                dicts = dd.get("countryCatalog", [dd]) if "countryCatalog" in dd else [dd]
                for d in dicts:
                    name = d.get("datasetName", d.get("name", ""))
                    ver = d.get("version", d.get("datasetVersion", ""))
                    dtype = d.get("databaseType", d.get("type", ""))
                    if name or dtype:
                        print(f"  {iso:<6} {name:<25} ver={ver:<10} type={dtype}")
                    else:
                        print(f"  {iso}: {str(d)[:120]}")
            else:
                print(f"  {iso}: HTTP {r2.status_code}")

        # ValidateAddress — try correct endpoint
        print()
        print("=" * 60)
        print("US ADDRESSING DATABASES")
        print("=" * 60)
        va_payload = {
            "input_port": [{
                "AddressLine1": "1 Global View",
                "City": "Troy", "StateProvince": "NY", "PostalCode": "12180", "Country": "USA"
            }]
        }
        r3 = await c.post(f"{base}/rest/ValidateAddress/output.json",
                          json=va_payload, headers=h)
        if r3.status_code == 200:
            data3 = r3.json()
            out = data3.get("output_port", [{}])
            if out:
                cf = out[0].get("customFields", out[0])
                for key in ["DATABASE_VERSION", "DATATYPE_NAME", "EXPIRATION_DATE", "MATCHED_DB"]:
                    if key in cf:
                        print(f"  {key}: {cf[key]}")
        else:
            # Try geocode result (already known to work) for DB info
            geo_payload = {
                "type": "ADDRESS",
                "preferences": {"maxReturnedCandidates": 1},
                "addresses": [{"mainAddressLine": "1 Global View Troy NY 12180", "country": "USA"}]
            }
            r4 = await c.post(f"{base}/rest/GlobalGeocode/geocode.json",
                              json=geo_payload, headers=h)
            if r4.status_code == 200:
                d4 = r4.json()
                candidates = d4.get("responses", [{}])[0].get("candidates", [])
                if candidates:
                    cf = candidates[0].get("address", {}).get("customFields", {})
                    print(f"  Database       : {cf.get('DATATYPE_NAME', 'N/A')}")
                    print(f"  DB Version     : {cf.get('DATABASE_VERSION', 'N/A')}")
                    print(f"  Expiry         : {cf.get('EXPIRATION_DATE', 'N/A')}")

        # Enterprise Tax datasets
        print()
        print("=" * 60)
        print("ENTERPRISE TAX (GeoTAX) DATASETS")
        print("=" * 60)
        tax_payload = {"InputPort": [{"Latitude": "42.682051", "Longitude": "-73.704281"}]}
        r5 = await c.post(f"{base}/rest/AssignGeoTAXInfo/output.json",
                          json=tax_payload, headers=h)
        if r5.status_code == 200:
            d5 = r5.json()
            out5 = d5.get("OutputPort", d5.get("output_port", [{}]))
            if out5:
                row = out5[0]
                for k in ["DATABASE_VERSION", "GNT_VINTAGE", "DATASET_VERSION", "EFFECTIVE_DATE"]:
                    if k in row:
                        print(f"  {k}: {row[k]}")
                if not any(k in row for k in ["DATABASE_VERSION","GNT_VINTAGE","DATASET_VERSION"]):
                    print(f"  {str(row)[:300]}")
        else:
            print(f"  HTTP {r5.status_code}: {r5.text[:100]}")

    await sm.invalidate()

asyncio.run(main())

