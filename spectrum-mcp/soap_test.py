import asyncio, httpx, base64

async def test():
    b = "http://localhost:18080"
    creds = base64.b64encode(b"admin:admin").decode()
    async with httpx.AsyncClient(timeout=10) as c:
        r1 = await c.get(b+"/security/rest/token/access/60", headers={"Authorization":"Basic "+creds})
        print("token_status:", r1.status_code)
        t1 = r1.json().get("access_token","")
        print("token_ok:", bool(t1))
        env = '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ns="http://api.managers.dcg.g1.com/"><soapenv:Header/><soapenv:Body><ns:getVersionInfo/></soapenv:Body></soapenv:Envelope>'
        r2 = await c.post(b+"/managers/ManagementAPIService", content=env, headers={"Content-Type":"text/xml","Authorization":"Bearer "+t1})
        print("soap_bearer:", r2.status_code)
        r3 = await c.post(b+"/managers/ManagementAPIService", content=env, headers={"Content-Type":"text/xml","Authorization":"Basic "+creds})
        print("soap_basic:", r3.status_code)

asyncio.run(test())

