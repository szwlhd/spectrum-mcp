#!/usr/bin/env python3
"""Test importing a real Spectrum dataflow via SOAP."""
import asyncio
import base64
import sys
import httpx
import xml.etree.ElementTree as ET

BASE_URL = "http://localhost:18080"
USERNAME = "admin"
PASSWORD = "admin"


# Spectrum dataflow XML — proper format based on exportDataflow structure
# This is a simple pass-through dataflow with ValidateAddress stage
DATAFLOW_XML = """<?xml version="1.0" encoding="UTF-8"?>
<beans>
  <import resource="SpectrumFramework-Common.xml"/>
  <bean id="process" class="com.pb.spectrum.platform.server.common.process.Process" scope="singleton">
    <property name="name" value="MCP_ValidateAddress"/>
    <property name="description" value="Address validation dataflow created via Spectrum MCP connector"/>
    <property name="operations">
      <list>
        <bean class="com.pb.spectrum.platform.server.common.process.ReadFileOperation">
          <property name="name" value="Read"/>
          <property name="stageName" value="InternalReadFromString"/>
          <property name="stage" ref="InternalReadFromString"/>
          <property name="outputPort">
            <bean class="com.pb.spectrum.platform.server.common.process.OutputPort">
              <property name="name" value="output_port"/>
            </bean>
          </property>
        </bean>
        <bean class="com.pb.spectrum.platform.server.common.process.StageOperation">
          <property name="name" value="ValidateAddress"/>
          <property name="stageName" value="ValidateAddress"/>
          <property name="stage" ref="ValidateAddress"/>
          <property name="inputPorts">
            <list>
              <bean class="com.pb.spectrum.platform.server.common.process.InputPort">
                <property name="name" value="input_port"/>
                <property name="sourceOperation" value="Read"/>
                <property name="sourcePort" value="output_port"/>
              </bean>
            </list>
          </property>
          <property name="outputPort">
            <bean class="com.pb.spectrum.platform.server.common.process.OutputPort">
              <property name="name" value="output_port"/>
            </bean>
          </property>
        </bean>
        <bean class="com.pb.spectrum.platform.server.common.process.WriteFileOperation">
          <property name="name" value="Write"/>
          <property name="stageName" value="InternalWriteToString"/>
          <property name="stage" ref="InternalWriteToString"/>
          <property name="inputPorts">
            <list>
              <bean class="com.pb.spectrum.platform.server.common.process.InputPort">
                <property name="name" value="input_port"/>
                <property name="sourceOperation" value="ValidateAddress"/>
                <property name="sourcePort" value="output_port"/>
              </bean>
            </list>
          </property>
        </bean>
      </list>
    </property>
  </bean>
  <bean id="ValidateAddress" class="com.pb.spectrum.addressing.universaladdressing.ValidateAddressStage" scope="singleton">
    <property name="PerformUSProcessing" value="Y"/>
    <property name="PerformCanadianProcessing" value="N"/>
    <property name="PerformInternationalProcessing" value="N"/>
    <property name="OutputCasing" value="M"/>
    <property name="HomeCountry" value="United States"/>
    <property name="StandardAddressFormat" value="C"/>
  </bean>
</beans>"""


async def main():
    raw = f"{USERNAME}:{PASSWORD}".encode()
    basic = "Basic " + base64.b64encode(raw).decode()

    # Get token
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{BASE_URL}/security/rest/token/access/60",
            headers={"Authorization": basic, "Accept": "application/json"},
        )
        token = r.json()["access_token"]
        print(f"Token: {token[:20]}...", file=sys.stderr)

    # Try exportDataflow first to understand the XML format
    export_envelope = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ns="http://dataflow.managers.dcg.g1.com/">
<soapenv:Header/>
<soapenv:Body>
<ns:listDataflowDescriptors/>
</soapenv:Body>
</soapenv:Envelope>"""

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            f"{BASE_URL}/managers/DataflowManagerService",
            content=export_envelope.encode("utf-8"),
            headers={"Content-Type": "text/xml; charset=utf-8", "Authorization": f"Bearer {token}"},
        )
        print(f"listDataflows HTTP {r.status_code}", file=sys.stderr)
        print(f"Response: {r.text[:500]}", file=sys.stderr)

    # Now try import — the XML needs to be XML-escaped inside arg0
    import xml.sax.saxutils as saxutils
    escaped_xml = saxutils.escape(DATAFLOW_XML)

    import_envelope = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:ns="http://dataflow.managers.dcg.g1.com/">
<soapenv:Header/>
<soapenv:Body>
<ns:importDataflow>
<arg0>{escaped_xml}</arg0>
<arg1>true</arg1>
</ns:importDataflow>
</soapenv:Body>
</soapenv:Envelope>"""

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            f"{BASE_URL}/managers/DataflowManagerService",
            content=import_envelope.encode("utf-8"),
            headers={"Content-Type": "text/xml; charset=utf-8", "Authorization": f"Bearer {token}"},
        )
        print(f"\nimportDataflow HTTP {r.status_code}", file=sys.stderr)
        print(f"Response: {r.text[:1000]}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())

