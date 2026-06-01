"""Quick test of the check_permission SOAP call after the namespace fix."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

os.environ.setdefault("SPECTRUM_BASE_URL", "http://127.0.0.1:18080")
os.environ.setdefault("SPECTRUM_USERNAME", "admin")
os.environ.setdefault("SPECTRUM_PASSWORD", "admin")

from connector.services.session_manager import SpectrumSessionManager
from connector.services.soap_client import SpectrumSoapClient
from connector.models.action_entry import ActionMapping

SERVICES = [
    "ValidateAddress",
    "GlobalGeocode",
    "GlobalAddressValidation",
    "GetCandidateAddresses",
    "GetCityStateProvince",
    "GetPostalCodes",
    "USDatabaseLookup",
    "GeoEnrichmentLookup",
    "CalculateDistance",
    "ReverseGeoTAXInfoLookup",
    "GlobalTypeAhead",
    "OpenNameParser",
    "AssignGeoTAXInfo",
]

PERMS = {1: "READ", 2: "WRITE", 4: "EXECUTE"}


async def main():
    base_url = os.environ["SPECTRUM_BASE_URL"]
    sm = SpectrumSessionManager(base_url, os.environ["SPECTRUM_USERNAME"], os.environ["SPECTRUM_PASSWORD"], 60)
    token = await sm.get_token()
    headers = {"Authorization": f"Bearer {token}"}
    client = SpectrumSoapClient(base_url)

    mapping = ActionMapping(
        operation="soap", method="POST", path="/managers/AclManagerService",
        op_name=None, soap_operation="hasPermission",
        soap_namespace="http://access.managers.dcg.g1.com/",
        soap_action=None, response_xpath="return",
        param_prefix=None, response_key=None, body_builder=None,
    )

    print(f"{'Service':<35} {'READ':<8} {'WRITE':<8} {'EXECUTE'}")
    print("-" * 65)

    for svc in SERVICES:
        row = []
        for perm_val, perm_name in PERMS.items():
            try:
                result = await client.call(
                    mapping,
                    {"id": svc, "type": "service", "permission": perm_val},
                    headers,
                )
                val = result.get("return", "?")
                row.append("✓" if str(val).lower() == "true" else "✗")
            except Exception as e:
                row.append("ERR")
        print(f"{svc:<35} {row[0]:<8} {row[1]:<8} {row[2]}")

    await sm.invalidate()


if __name__ == "__main__":
    asyncio.run(main())

