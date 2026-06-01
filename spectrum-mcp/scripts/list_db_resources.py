"""List all configured database resources in Spectrum."""
import asyncio, os, sys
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
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    async with httpx.AsyncClient(timeout=15) as client:

        # 1. GlobalGeocode capabilities — lists installed geocoding databases per country
        print("=" * 60)
        print("GLOBAL GEOCODE — Configured Country Databases")
        print("=" * 60)
        r = await client.get(f"{base}/rest/GlobalGeocode/capabilities", headers=headers)
        if r.status_code == 200:
            data = r.json()
            countries = data.get("countries", [])
            if countries:
                print(f"{'Country':<8} {'DB Type':<20} {'Version':<12} {'Precision Levels'}")
                print("-" * 70)
                for c in countries:
                    iso = c.get("countryISO3", c.get("countryISO2", "?"))
                    db_type = c.get("databaseType", "")
                    ver = c.get("databaseVersion", "")
                    levels = ", ".join(c.get("supportedLevelHints", []))
                    print(f"{iso:<8} {db_type:<20} {ver:<12} {levels}")
            else:
                print("No country databases found in capabilities response.")
                print("Raw:", str(data)[:300])
        else:
            print(f"HTTP {r.status_code}: {r.text[:200]}")

        # 2. ValidateAddress — USPS/Addressing datasets
        print()
        print("=" * 60)
        print("US ADDRESS VALIDATION — Dataset Info")
        print("=" * 60)
        payload = {"addresses": [{"addressLines": ["1 Global View"], "country": "USA"}]}
        r = await client.post(f"{base}/rest/ValidateAddress/validateAddress.json",
                              json=payload, headers=headers)
        if r.status_code == 200:
            data = r.json()
            results = data.get("output", [])
            if results:
                cf = results[0].get("customFields", {})
                db_ver = cf.get("DATABASE_VERSION", cf.get("EXPIRATION_DATE", ""))
                datatype = cf.get("DATATYPE_NAME", "")
                print(f"  Database      : {datatype}")
                print(f"  DB Version    : {db_ver}")
        else:
            print(f"HTTP {r.status_code}: {r.text[:200]}")

        # 3. GeoEnrichment datasets
        print()
        print("=" * 60)
        print("GEO ENRICHMENT — Available Datasets")
        print("=" * 60)
        r = await client.get(f"{base}/rest/GeoEnrichmentLookup?_wadl", headers=headers)
        print(f"  WADL available: {'yes' if r.status_code == 200 else 'no'} (HTTP {r.status_code})")

        # 4. Matching library tables
        print()
        print("=" * 60)
        print("DATA SOURCE CONNECTIONS")
        print("=" * 60)
        from connector.services.soap_client import SpectrumSoapClient
        from connector.models.action_entry import ActionMapping
        soap = SpectrumSoapClient(base)
        mapping = ActionMapping(
            operation="soap", method="POST",
            path="/managers/DataSourceManagerService",
            op_name=None, soap_operation="getDataSourceDescriptors",
            soap_namespace="http://datasource.managers.dcg.g1.com/",
            soap_action=None, response_xpath=None,
            param_prefix=None, response_key=None, body_builder=None,
        )
        auth_headers = {"Authorization": f"Bearer {token}"}
        try:
            result = await soap.call(mapping, {}, auth_headers)
            sources = result.get("getDataSourceDescriptorsResponse", {})
            sources = sources.get("return", sources)
            if isinstance(sources, list):
                for s in sources:
                    print(f"  - {s.get('name','?')} (type={s.get('dataSourceDriver',{}).get('name','?')})")
            elif isinstance(sources, dict):
                print(f"  - {sources.get('name','?')} (type={sources.get('dataSourceDriver',{}).get('name','?')})")
            else:
                print(f"  {str(sources)[:300]}")
        except Exception as e:
            print(f"  (could not query: {e})")

    await sm.invalidate()

asyncio.run(main())

