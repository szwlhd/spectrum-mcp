#!/usr/bin/env python3
"""List all dataflows from the Spectrum server."""
import asyncio, base64, httpx, xml.etree.ElementTree as ET

BASE_URL = "http://localhost:18080"
NS_DF = "http://dataflow.managers.dcg.g1.com/"

async def main():
    basic = "Basic " + base64.b64encode(b"admin:admin").decode()
    async with httpx.AsyncClient(timeout=15.0) as c:
        r = await c.get(f"{BASE_URL}/security/rest/token/access/60", headers={"Authorization": basic})
        token = r.json()["access_token"]

    envelope = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ns="{NS_DF}">
<soapenv:Header/>
<soapenv:Body><ns:listDataflowDescriptors/></soapenv:Body>
</soapenv:Envelope>"""

    async with httpx.AsyncClient(timeout=30.0) as c:
        r = await c.post(
            f"{BASE_URL}/managers/DataflowManagerService",
            content=envelope.encode("utf-8"),
            headers={"Content-Type": "text/xml; charset=utf-8", "Authorization": f"Bearer {token}"},
        )

    root = ET.fromstring(r.text)
    all_return = root.findall(f".//{{{NS_DF}}}return")
    if not all_return:
        all_return = root.findall(".//return")

    print(f"Found {len(all_return)} dataflow(s):\n")
    print(f"  {'Name':<45} {'Type':<6} {'Published'}")
    print(f"  {'-'*45} {'-'*6} {'-'*9}")
    for el in all_return:
        name      = el.findtext("id") or "?"
        dftype    = el.findtext("type") or "?"
        published = el.findtext("published") or "?"
        modified  = el.findtext("lastModifiedDate") or ""
        modified  = modified[:10] if modified else "?"
        print(f"  {name:<45} {dftype:<6} {published:<9}  (modified {modified})")

    if not all_return:
        print(r.text[:3000])

asyncio.run(main())
