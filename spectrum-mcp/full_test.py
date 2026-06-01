import asyncio, os, json
os.environ["SPECTRUM_BASE_URL"] = "http://localhost:18080"
os.environ["SPECTRUM_USERNAME"] = "admin"
os.environ["SPECTRUM_PASSWORD"] = "admin"

from connector.services.session_manager import SpectrumSessionManager
from connector.services.http_client import SpectrumHttpClient
from connector.services.catalog_loader import load_catalog

async def test():
    mgr = SpectrumSessionManager("http://localhost:18080", "admin", "admin")
    client = SpectrumHttpClient("http://localhost:18080", session_manager=mgr)
    headers = await client._auth_headers()
    auth_val = headers.get("Authorization", "")
    print("Auth:", "Bearer" if auth_val.startswith("Bearer") else "NONE")
    print("Token length:", len(auth_val.split(" ")[1]) if " " in auth_val else 0)
    cat = load_catalog("connector/catalog/actions.seed.json")
    entry = cat.get("mgmt.platform.version")
    result = await client.call(entry.mapping, {}, action_id="mgmt.platform.version")
    print("RESULT:", json.dumps(result, default=str)[:300])
    await mgr.invalidate()

asyncio.run(test())

