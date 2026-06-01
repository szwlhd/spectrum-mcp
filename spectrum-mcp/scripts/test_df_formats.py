#!/usr/bin/env python3
"""Explore Spectrum dataflow XML format by using the inspectDataflow and checkOut operations."""
import asyncio
import base64
import httpx
import sys
import xml.sax.saxutils as saxutils

BASE_URL = "http://localhost:18080"


async def soap_call(client, token, operation, body_inner, namespace="http://dataflow.managers.dcg.g1.com/"):
    envelope = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ns="{namespace}">
<soapenv:Header/>
<soapenv:Body>
<ns:{operation}>{body_inner}</ns:{operation}>
</soapenv:Body>
</soapenv:Envelope>"""
    r = await client.post(
        f"{BASE_URL}/managers/DataflowManagerService",
        content=envelope.encode("utf-8"),
        headers={"Content-Type": "text/xml; charset=utf-8", "Authorization": f"Bearer {token}"},
    )
    return r.status_code, r.text


async def main():
    raw = b"admin:admin"
    basic = "Basic " + base64.b64encode(raw).decode()
    async with httpx.AsyncClient(timeout=10.0) as c:
        r = await c.get(f"{BASE_URL}/security/rest/token/access/60", headers={"Authorization": basic})
        token = r.json()["access_token"]
    print(f"Token OK: {token[:20]}...", file=sys.stderr)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Try a minimal valid dataflow format with version attribute
        # Spectrum uses Spring integration XML with version
        test_xmls = [
            # Format 1: Spring Integration style with version
            """<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:schemaLocation="http://www.springframework.org/schema/beans http://www.springframework.org/schema/beans/spring-beans.xsd">
  <import resource="SpectrumFramework-Common.xml"/>
  <bean id="process" class="com.pb.spectrum.platform.server.common.process.Process" scope="singleton">
    <property name="name" value="MCP_Test_v1"/>
    <property name="description" value="Test dataflow"/>
  </bean>
</beans>""",
            # Format 2: Spectrum dataflow XML with version
            """<?xml version="1.0" encoding="UTF-8"?>
<dataflow name="MCP_Test_v2" version="4" label="MCP Test" description="Test dataflow">
  <stages/>
  <channels/>
</dataflow>""",
        ]

        for i, xml_content in enumerate(test_xmls):
            escaped = saxutils.escape(xml_content)
            status, resp = await soap_call(client, token, "importDataflow", f"<arg0>{escaped}</arg0><arg1>true</arg1>")
            print(f"\nFormat {i+1}: HTTP {status}", file=sys.stderr)
            if "Fault" in resp:
                import re
                fault = re.search(r"<faultstring>(.*?)</faultstring>", resp)
                print(f"  Fault: {fault.group(1) if fault else resp[:200]}", file=sys.stderr)
            else:
                print(f"  SUCCESS: {resp[:300]}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())

