"""SpectrumHttpClient - routes action calls to the appropriate backend.

Supports: mock (stub), rest (httpx), graphql (httpx POST).

Authentication priority:
  1. SpectrumSessionManager (Bearer token) — auto-refresh on 401
  2. Basic Auth (_auth tuple) — fallback when no session manager set
  3. No auth — unauthenticated (dev/mock only)

Raises StructuredError(UPSTREAM_ERROR/AUTH_ERROR) on failures.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from connector.logging_config import get_logger
from connector.models.action_entry import ActionMapping
from connector.models.errors import ErrorCode, StructuredError, UpstreamError

logger = get_logger(__name__)

# Avoid circular import — session_manager imports from errors, not from here
from connector.services.session_manager import SpectrumSessionManager  # noqa: E402
from connector.services.soap_client import SpectrumSoapClient  # noqa: E402

# Mock response stubs keyed by action_id — kept as fallback for offline dev
_MOCK_RESPONSES: dict[str, dict[str, Any]] = {
    "addr.validate": {"output_port": [{"AddressLine1": "1 GLOBAL VW", "City": "TROY", "StateProvince": "NY", "PostalCode": "12180-8371", "Confidence": "95", "DPV": "Y"}]},
    "geo.distance": {"output_port": [{"Distance": "1547.32", "Units": "Miles"}]},
}


class SpectrumHttpClient:
    """Routes action calls to mock, REST, or GraphQL backends."""

    def __init__(
        self,
        base_url: str = "http://localhost:18080",
        timeout: float = 10.0,
        username: str | None = None,
        password: str | None = None,
        session_manager: SpectrumSessionManager | None = None,
    ) -> None:
        self._base_url = base_url
        self._timeout = timeout
        self._session_manager = session_manager
        # Basic Auth fallback — kept alongside session_manager for SOAP 500 retry
        self._auth = (username, password) if (username and password) else None
        # SOAP client for /managers/ endpoints (Feature 003)
        self._soap_client = SpectrumSoapClient(base_url=base_url, timeout=timeout)

    async def _auth_headers(self) -> dict[str, str]:
        """Return auth headers — Bearer token preferred, Basic Auth as fallback."""
        if self._session_manager:
            token = await self._session_manager.get_token()
            return {"Authorization": f"Bearer {token}"}
        return {}

    def _client(self, extra_headers: dict[str, str] | None = None) -> httpx.AsyncClient:
        """Build an AsyncClient with optional extra headers and Basic Auth fallback."""
        kwargs: dict[str, Any] = {"timeout": self._timeout}
        if self._auth:
            kwargs["auth"] = self._auth
        if extra_headers:
            kwargs["headers"] = extra_headers
        return httpx.AsyncClient(**kwargs)

    async def call(
        self, mapping: ActionMapping, arguments: dict[str, Any], action_id: str = ""
    ) -> dict[str, Any]:
        """Execute the action via the appropriate transport.

        Raises StructuredError for unrecognised operations or connection failures.
        """
        if mapping.operation == "mock":
            return self._call_mock(action_id, arguments)
        elif mapping.operation == "rest":
            return await self._call_rest(mapping, arguments)
        elif mapping.operation == "graphql":
            return await self._call_graphql(mapping, arguments)
        elif mapping.operation == "soap":
            return await self._call_soap(mapping, arguments)
        elif mapping.operation == "soap_job_submit":
            return await self._call_soap_job_submit(arguments)
        else:
            raise UpstreamError(StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message=f"Unrecognised mapping operation: '{mapping.operation}'",
                details={"operation": mapping.operation},
            ))

    def _call_mock(self, action_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Return a hardcoded mock response."""
        return _MOCK_RESPONSES.get(action_id, {"status": "ok", "mock": True})

    @staticmethod
    def _unwrap(raw: dict[str, Any], key: str) -> dict[str, Any]:
        """Unwrap a response using a simple key or dot-notation path.

        Examples:
            "output_port"          → {"output_port": raw["output_port"]}
            "responses.0.candidates" → {"candidates": raw["responses"][0]["candidates"]}
        """
        parts = key.split(".")
        value: Any = raw
        try:
            for part in parts:
                if isinstance(value, list):
                    value = value[int(part)]
                else:
                    value = value[part]
            # Use the last part of the path as the result key
            return {parts[-1]: value}
        except (KeyError, IndexError, TypeError, ValueError):
            return raw

    def _build_body(self, body_builder: str | None, arguments: dict[str, Any]) -> dict[str, Any]:
        """Construct a POST request body, applying a named builder if specified."""
        if body_builder == "geocode_envelope":
            return self._build_geocode_envelope(arguments)
        # Default: send arguments as-is
        return arguments

    @staticmethod
    def _build_geocode_envelope(args: dict[str, Any]) -> dict[str, Any]:
        """Wrap flat address fields into the GlobalGeocode POST envelope."""
        # Preference overrides from args (with sensible defaults)
        max_candidates = args.get("maxReturnedCandidates", 1)
        match_mode = args.get("matchMode", "STANDARD")
        fallback_geo = args.get("fallbackToGeographic", True)
        fallback_postal = args.get("fallbackToPostal", True)

        # Address fields — camelCase keys as expected by GlobalGeocode
        address_fields = [
            "mainAddressLine", "addressNumber", "streetName",
            "areaName1", "areaName2", "areaName3", "areaName4",
            "postCode1", "postCode2", "country",
            "placeName", "unitType", "unitValue",
            "addressLastLine", "customFields",
        ]
        address = {k: args.get(k, "") for k in address_fields}
        address["customFields"] = args.get("customFields", {})

        return {
            "type": "ADDRESS",
            "preferences": {
                "returnAllCandidateInfo": True,
                "fallbackToGeographic": fallback_geo,
                "fallbackToPostal": fallback_postal,
                "maxReturnedCandidates": max_candidates,
                "distance": 150,
                "streetOffset": 150,
                "cornerOffset": 150,
                "matchMode": match_mode,
                "clientLocale": None,
                "distanceUnits": "METERS",
                "streetOffsetUnits": "METERS",
                "cornerOffsetUnits": "METERS",
                "mustMatchFields": {},
                "returnFieldsDescriptor": {},
                "preferredDictionaryOrders": [],
                "originXY": [],
                "restrictedSearch": {},
                "maxRanges": 1,
                "maxRangeUnits": 1,
            },
            "addresses": [address],
        }

    async def _call_rest(self, mapping: ActionMapping, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a Spectrum REST endpoint via httpx.

        - GET requests: arguments sent as query params with optional param_prefix.
        - POST requests: body built via body_builder then sent as JSON.
        - Bearer token injected via session_manager; retried once on 401.
        """
        url = f"{self._base_url}{mapping.path}"
        return await self._execute_with_retry(mapping, arguments, url, is_graphql=False)

    async def _call_graphql(self, mapping: ActionMapping, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a GraphQL endpoint via httpx POST with Bearer token and 401 retry."""
        url = f"{self._base_url}/graphql"
        return await self._execute_with_retry(mapping, arguments, url, is_graphql=True)

    async def _execute_with_retry(
        self,
        mapping: ActionMapping,
        arguments: dict[str, Any],
        url: str,
        is_graphql: bool,
    ) -> dict[str, Any]:
        """Execute an HTTP request, retrying once with a fresh token on 401."""
        for attempt in range(2):  # attempt 0 = normal, attempt 1 = after token refresh
            auth_headers = await self._auth_headers()
            try:
                raw = await self._do_request(mapping, arguments, url, auth_headers, is_graphql)
                return raw
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 401 and self._session_manager and attempt == 0:
                    logger.warning(
                        "Received 401 from Spectrum (%s) — refreshing session token and retrying",
                        url,
                    )
                    self._session_manager.clear_token()
                    continue  # retry with fresh token
                elif exc.response.status_code == 401:
                    raise UpstreamError(StructuredError(
                        code=ErrorCode.AUTH_ERROR,
                        message="Spectrum authentication failed — check credentials",
                        details={"url": url, "status_code": 401},
                    ))
                else:
                    raise UpstreamError(StructuredError(
                        code=ErrorCode.UPSTREAM_ERROR,
                        message=f"Spectrum API returned {exc.response.status_code}",
                        details={"status_code": exc.response.status_code, "url": url, "reason": str(exc)},
                    ))
            except httpx.RequestError as exc:
                raise UpstreamError(StructuredError(
                    code=ErrorCode.UPSTREAM_ERROR,
                    message=f"Connection to Spectrum failed: {exc}",
                    details={"url": url, "reason": str(exc)},
                ))
        # Should never reach here
        raise UpstreamError(StructuredError(
            code=ErrorCode.AUTH_ERROR,
            message="Spectrum authentication failed after token refresh",
            details={"url": url},
        ))

    async def _do_request(
        self,
        mapping: ActionMapping,
        arguments: dict[str, Any],
        url: str,
        auth_headers: dict[str, str],
        is_graphql: bool,
    ) -> dict[str, Any]:
        """Execute the actual HTTP request and unwrap the response."""
        async with self._client(extra_headers=auth_headers) as client:
            if is_graphql:
                payload = {"query": mapping.op_name, "variables": arguments}
                response = await client.post(url, json=payload)
            elif (mapping.method or "GET").upper() == "GET":
                # Interpolate {path_params} from arguments into the URL first
                interpolated_url = url
                path_keys: set[str] = set()
                import re as _re
                for token in _re.findall(r"\{(\w+)\}", url):
                    if token in arguments:
                        interpolated_url = interpolated_url.replace(
                            "{" + token + "}", str(arguments[token])
                        )
                        path_keys.add(token)
                # Remaining args become query params
                prefix = mapping.param_prefix or ""
                params = {f"{prefix}{k}": v for k, v in arguments.items() if k not in path_keys}
                response = await client.get(interpolated_url, params=params)
            else:
                # Interpolate {path_params} from arguments into the URL first
                import re as _re
                interpolated_url = url
                path_keys: set[str] = set()
                for token in _re.findall(r"\{(\w+)\}", url):
                    if token in arguments:
                        interpolated_url = interpolated_url.replace(
                            "{" + token + "}", str(arguments[token])
                        )
                        path_keys.add(token)
                body_args = {k: v for k, v in arguments.items() if k not in path_keys}
                body = self._build_body(mapping.body_builder, body_args)
                response = await client.request(mapping.method or "POST", interpolated_url, json=body)

        response.raise_for_status()
        raw: dict[str, Any] = response.json()

        if mapping.response_key:
            return self._unwrap(raw, mapping.response_key)
        return raw

    def _basic_auth_headers(self) -> dict[str, str] | None:
        """Return Basic Auth headers if credentials are available."""
        if not self._auth:
            return None
        import base64
        creds = base64.b64encode(f"{self._auth[0]}:{self._auth[1]}".encode()).decode()
        return {"Authorization": f"Basic {creds}"}

    async def _call_soap(self, mapping: ActionMapping, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call a Spectrum SOAP manager endpoint with 401/500 retry.

        Attempt 0: Bearer token (if session manager available), else Basic Auth.
        Attempt 1: On 401 → refresh Bearer token and retry.
                   On 500 with Bearer → fall back to Basic Auth and retry.
        Delegates envelope building and XML parsing to SpectrumSoapClient.
        """
        used_bearer = False
        for attempt in range(2):
            auth_headers = await self._auth_headers()
            if auth_headers:
                used_bearer = True
            elif self._auth:
                # No session manager — use Basic Auth directly
                auth_headers = self._basic_auth_headers() or {}
                used_bearer = False
            logger.info(
                "SOAP call attempt %d to %s (auth=%s)",
                attempt + 1, mapping.path,
                "Bearer" if "Bearer" in auth_headers.get("Authorization", "") else
                "Basic" if "Basic" in auth_headers.get("Authorization", "") else "none",
            )
            try:
                return await self._soap_client.call(mapping, arguments, auth_headers)
            except UpstreamError as exc:
                details = exc.structured.details or {}
                status_code = details.get("status_code")
                if attempt == 0:
                    if status_code == 401 and self._session_manager:
                        # Token rejected — refresh and retry with fresh Bearer
                        logger.warning(
                            "Received 401 from SOAP endpoint (%s) — refreshing token",
                            mapping.path,
                        )
                        self._session_manager.clear_token()
                        await asyncio.sleep(0.5)
                        continue
                    if status_code == 500 and used_bearer and self._auth:
                        # Spectrum JWT validator NPE (25.1 bug) — retry with Basic Auth
                        logger.warning(
                            "Received 500 from SOAP endpoint (%s) with Bearer — retrying with Basic Auth",
                            mapping.path,
                        )
                        basic = self._basic_auth_headers()
                        if basic:
                            try:
                                return await self._soap_client.call(mapping, arguments, basic)
                            except UpstreamError:
                                pass
                raise
        raise UpstreamError(StructuredError(
            code=ErrorCode.AUTH_ERROR,
            message="SOAP authentication failed after token refresh",
            details={"path": mapping.path},
        ))

    async def _call_soap_job_submit(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Two-step batch job submission for Spectrum dataflows.

        Step 1: DataflowManagerService.get(dataflowName) → DataflowDefinition XML with stages.
        Step 2: JobManagerService.submitJob(DataflowDefinition) → jobId, jobNum, host, port.
        """
        import xml.etree.ElementTree as ET
        import re as _re

        NS_DF   = "http://dataflow.managers.dcg.g1.com/"
        NS_JOB  = "http://job.managers.dcg.g1.com/"
        NS_SOAP = "http://schemas.xmlsoap.org/soap/envelope/"

        df_name = arguments.get("jobDefinitionId") or arguments.get("dataflowName", "")
        if not df_name:
            raise UpstreamError(StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message="jobDefinitionId is required for soap_job_submit",
                details={},
            ))

        def _xml_escape(s: str) -> str:
            return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        def build_envelope(ns: str, op: str, body_inner: str) -> bytes:
            return (
                f'<?xml version="1.0" encoding="UTF-8"?>'
                f'<soapenv:Envelope xmlns:soapenv="{NS_SOAP}" xmlns:ns="{ns}">'
                f"<soapenv:Header/><soapenv:Body>"
                f"<ns:{op}>{body_inner}</ns:{op}>"
                f"</soapenv:Body></soapenv:Envelope>"
            ).encode("utf-8")

        auth_headers = await self._auth_headers()
        if not auth_headers and self._auth:
            auth_headers = self._basic_auth_headers() or {}

        headers = {"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '""'}
        headers.update(auth_headers)

        async with httpx.AsyncClient(timeout=max(self._timeout, 300.0)) as client:
            # Step 1: Get full DataflowDefinition (includes stages/channels)
            r1 = await client.post(
                f"{self._base_url}/managers/DataflowManagerService",
                content=build_envelope(NS_DF, "get", f"<arg0>{_xml_escape(df_name)}</arg0>"),
                headers=headers,
            )
            if r1.status_code != 200:
                raise UpstreamError(StructuredError(
                    code=ErrorCode.UPSTREAM_ERROR,
                    message=f"DataflowManagerService.get returned {r1.status_code}",
                    details={"status_code": r1.status_code},
                ))
            root1 = ET.fromstring(r1.text)
            fault1 = root1.find(f".//{{{NS_SOAP}}}Fault") or root1.find(".//Fault")
            if fault1 is not None and len(fault1):
                msg = fault1.findtext("faultstring") or "Unknown SOAP fault"
                raise UpstreamError(StructuredError(
                    code=ErrorCode.UPSTREAM_ERROR,
                    message=f"DataflowManagerService.get fault: {msg}",
                    details={"faultstring": msg},
                ))
            ret1 = root1.find(".//return")
            if ret1 is None:
                raise UpstreamError(StructuredError(
                    code=ErrorCode.UPSTREAM_ERROR,
                    message="DataflowManagerService.get returned no result",
                    details={},
                ))
            inner_xml = "".join(ET.tostring(child, encoding="unicode") for child in ret1)

            # Step 2: Submit the job
            r2 = await client.post(
                f"{self._base_url}/managers/JobManagerService",
                content=build_envelope(NS_JOB, "submitJob", f"<arg0>{inner_xml}</arg0>"),
                headers=headers,
            )
            root2 = ET.fromstring(r2.text)
            fault2 = root2.find(f".//{{{NS_SOAP}}}Fault") or root2.find(".//Fault")
            if fault2 is not None and len(fault2):
                msg = fault2.findtext("faultstring") or "Unknown SOAP fault"
                raise UpstreamError(StructuredError(
                    code=ErrorCode.UPSTREAM_ERROR,
                    message=f"JobManagerService.submitJob fault: {msg}",
                    details={"faultstring": msg},
                ))

            ret2 = root2.find(".//return")
            if ret2 is None:
                return {"status": "submitted"}
            return {
                "jobId":           ret2.findtext("jobId") or "",
                "jobNum":          ret2.findtext("jobNum") or "",
                "runtimeHostname": ret2.findtext("runtimeHostname") or "",
                "runtimePort":     ret2.findtext("runtimePort") or "",
                "fileResources":   [
                    {
                        "resourceId":     fr.findtext("resourceId") or "",
                        "localFilename":  fr.findtext("localFilename") or "",
                        "input":          fr.findtext("input") or "",
                    }
                    for fr in ret2.findall("fileResources/fileResource")
                ],
            }

