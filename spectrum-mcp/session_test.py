import asyncio, httpx, base64

async def test():
    b = "http://localhost:18080"
    creds = base64.b64encode(b"admin:admin").decode()
    h = {"Authorization": "Basic " + creds}

    async with httpx.AsyncClient(timeout=10) as c:
        # access token
        r1 = await c.get(b + "/security/rest/token/access/60", headers=h)
        t_access = r1.json().get("access_token", "")
        # session token
        r2 = await c.get(b + "/security/rest/token/access/session/60", headers=h)
        t_session = r2.json().get("access_token", "") if r2.status_code == 200 else ""
        print(f"access_token:  status={r1.status_code} len={len(t_access)}")
        print(f"session_token: status={r2.status_code} len={len(t_session)}")

        env = '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ns="http://api.managers.dcg.g1.com/"><soapenv:Header/><soapenv:Body><ns:getVersionInfo/></soapenv:Body></soapenv:Envelope>'

        # Test both tokens against /rest/ and /managers/
        for label, token in [("access", t_access), ("session", t_session)]:
            if not token:
                print(f"{label} token unavailable")
                continue
            r_rest = await c.get(b + "/rest/GeoEnrichmentLookup/result.json",
                                  headers={"Authorization": "Bearer " + token})
            r_soap = await c.post(b + "/managers/ManagementAPIService", content=env,
                                   headers={"Content-Type": "text/xml", "Authorization": "Bearer " + token})
            print(f"{label}_token -> /rest/: {r_rest.status_code}  /managers/: {r_soap.status_code}")

asyncio.run(test())

