#!/usr/bin/env python3
"""Submit a batch job using the full DataflowDefinition from DataflowManagerService.get."""
import asyncio, base64, httpx, xml.etree.ElementTree as ET

NS_DF   = "http://dataflow.managers.dcg.g1.com/"
NS_JOB  = "http://job.managers.dcg.g1.com/"
NS_SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
DF_NAME = "HUB_WriteToHub_CustomerBanking_DataType_df"

async def soap(client, token, path, ns, op, body_inner):
    env = (f'<?xml version="1.0" encoding="UTF-8"?>'
           f'<soapenv:Envelope xmlns:soapenv="{NS_SOAP}" xmlns:ns="{ns}">'
           f"<soapenv:Header/><soapenv:Body><ns:{op}>{body_inner}</ns:{op}>"
           f"</soapenv:Body></soapenv:Envelope>")
    r = await client.post(f"http://localhost:18080{path}", content=env.encode(),
                          headers={"Content-Type": "text/xml; charset=utf-8",
                                   "Authorization": f"Bearer {token}", "SOAPAction": '""'})
    return r.status_code, r.text

async def main():
    basic = "Basic " + base64.b64encode(b"admin:admin").decode()
    async with httpx.AsyncClient(timeout=15.0) as c:
        token = (await c.get("http://localhost:18080/security/rest/token/access/60",
                              headers={"Authorization": basic})).json()["access_token"]

    async with httpx.AsyncClient(timeout=60.0) as client:
        # Step 1: Get the full DataflowDefinition (includes stages)
        st, resp = await soap(client, token,
                               "/managers/DataflowManagerService", NS_DF,
                               "get", f"<arg0>{DF_NAME}</arg0>")
        print(f"DataflowManagerService.get -> HTTP {st}")
        root = ET.fromstring(resp)
        fault = root.find(f".//{{{NS_SOAP}}}Fault") or root.find(".//Fault")
        if fault is not None and len(fault):
            print("FAULT:", fault.findtext("faultstring"))
            return

        ret = root.find(".//return")
        if ret is None:
            print("No return element"); return

        stages = ret.findall("stages/stage")
        print(f"  Stages in definition: {len(stages)}")

        # Step 2: Submit job with the full DataflowDefinition
        inner_xml = "".join(ET.tostring(child, encoding="unicode") for child in ret)
        st2, resp2 = await soap(client, token,
                                 "/managers/JobManagerService", NS_JOB,
                                 "submitJob", f"<arg0>{inner_xml}</arg0>")
        print(f"\nJobManagerService.submitJob -> HTTP {st2}")
        root2 = ET.fromstring(resp2)
        fault2 = root2.find(f".//{{{NS_SOAP}}}Fault") or root2.find(".//Fault")
        if fault2 is not None and len(fault2):
            print("FAULT:", fault2.findtext("faultstring"))
            return

        ret2 = root2.find(".//return")
        if ret2 is not None:
            print(f"\nJob submitted!")
            print(f"  Raw XML: {ET.tostring(ret2, encoding='unicode')[:600]}")
        else:
            print(resp2[:1000])

asyncio.run(main())
