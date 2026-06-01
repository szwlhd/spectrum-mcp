#!/usr/bin/env python3
"""Quick test to call mgmt.platform.version via SOAP with Bearer token."""
import asyncio
import base64
import sys
import httpx

BASE_URL = "http://localhost:18080"
USERNAME = "admin"
PASSWORD = "admin"


async def main():
    # Step 1: Get token
    raw = f"{USERNAME}:{PASSWORD}".encode()
    basic = "Basic " + base64.b64encode(raw).decode()

    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{BASE_URL}/security/rest/token/access/60",
            headers={"Authorization": basic, "Accept": "application/json"},
        )
        print(f"[token] HTTP {r.status_code}", file=sys.stderr)
        if r.status_code != 200:
            print(f"[token] FAILED: {r.text[:200]}", file=sys.stderr)
            return
        token = r.json().get("access_token", "")
        print(f"[token] Got token: {token[:30]}...", file=sys.stderr)

    # Step 2: SOAP call
    envelope = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"'
        ' xmlns:ns="http://api.managers.dcg.g1.com/">'
        "<soapenv:Header/>"
        "<soapenv:Body><ns:getVersionInfo/></soapenv:Body>"
        "</soapenv:Envelope>"
    )

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            f"{BASE_URL}/managers/ManagementAPIService",
            content=envelope.encode("utf-8"),
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": '""',
                "Authorization": f"Bearer {token}",
            },
        )
        print(f"[soap] HTTP {r.status_code}", file=sys.stderr)
        print(f"[soap] Response: {r.text[:500]}", file=sys.stderr)

    # Step 3: Also try with access/session token
    async with httpx.AsyncClient(timeout=10.0) as client:
        r2 = await client.get(
            f"{BASE_URL}/security/rest/token/access/session/60",
            headers={"Authorization": basic, "Accept": "application/json"},
        )
        print(f"[session-token] HTTP {r2.status_code}", file=sys.stderr)
        session_token = r2.json().get("access_token", "")
        print(f"[session-token] Got token: {session_token[:30]}...", file=sys.stderr)

    async with httpx.AsyncClient(timeout=30.0) as client:
        r3 = await client.post(
            f"{BASE_URL}/managers/ManagementAPIService",
            content=envelope.encode("utf-8"),
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": '""',
                "Authorization": f"Bearer {session_token}",
            },
        )
        print(f"[soap-session] HTTP {r3.status_code}", file=sys.stderr)
        print(f"[soap-session] Response: {r3.text[:500]}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())

