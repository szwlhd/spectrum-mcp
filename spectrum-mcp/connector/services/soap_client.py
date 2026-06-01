"""SpectrumSoapClient — thin SOAP 1.1 transport for Spectrum manager services.

Builds minimal SOAP envelopes, POSTs to /managers/{ServiceName}, parses XML
responses via stdlib xml.etree.ElementTree. No external SOAP library required.

All SOAP faults are raised as UpstreamError(UPSTREAM_ERROR).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

import httpx

from connector.logging_config import get_logger
from connector.models.action_entry import ActionMapping
from connector.models.errors import ErrorCode, StructuredError, UpstreamError

logger = get_logger(__name__)

# SOAP 1.1 envelope namespace
_SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"


class SpectrumSoapClient:
    """Builds and executes SOAP 1.1 requests against /managers/ endpoints."""

    def __init__(self, base_url: str, timeout: float = 30.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def build_envelope(
        self,
        namespace: str,
        operation: str,
        arguments: dict[str, Any],
        positional: bool = False,
    ) -> str:
        """Build a SOAP 1.1 XML envelope string.

        Args:
            namespace: Target namespace (e.g. "http://api.managers.dcg.g1.com/")
            operation: SOAP operation name (e.g. "getVersionInfo")
            arguments: Flat key/value pairs to include as child elements
            positional: When True, rename keys to arg0, arg1, ... (CXF-generated WSDLs)
        """
        # Remap named keys to positional arg0, arg1, ... for CXF-generated WSDLs
        if positional:
            arguments = {f"arg{i}": v for i, v in enumerate(arguments.values())}
        # Build argument elements — Spectrum uses document/literal SOAP binding.
        # Only the operation wrapper element is namespace-qualified (ns:operationName).
        # All parameter child elements MUST be unqualified (no namespace prefix).
        arg_elements = ""
        for key, value in arguments.items():
            if isinstance(value, dict):
                # Nested object — serialize child elements (also unqualified)
                children = "".join(
                    f"<{k}>{_xml_escape(str(v))}</{k}>"
                    for k, v in value.items()
                )
                arg_elements += f"<{key}>{children}</{key}>"
            elif isinstance(value, list):
                for item in value:
                    arg_elements += f"<{key}>{_xml_escape(str(item))}</{key}>"
            else:
                arg_elements += f"<{key}>{_xml_escape(str(value))}</{key}>"

        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            f'<soapenv:Envelope xmlns:soapenv="{_SOAP_NS}" xmlns:ns="{namespace}">'
            "<soapenv:Header/>"
            "<soapenv:Body>"
            f"<ns:{operation}>{arg_elements}</ns:{operation}>"
            "</soapenv:Body>"
            "</soapenv:Envelope>"
        )

    async def call(
        self,
        mapping: ActionMapping,
        arguments: dict[str, Any],
        auth_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Build SOAP envelope, POST it, parse XML response, extract result.

        Args:
            mapping: ActionMapping with soap_namespace, soap_operation, path, etc.
            arguments: Flat input arguments from the caller.
            auth_headers: Authorization headers (e.g. {"Authorization": "Bearer ..."}).

        Returns:
            Parsed response dict extracted via response_xpath.

        Raises:
            UpstreamError on SOAP faults, HTTP errors, or connection failures.
        """
        namespace = mapping.soap_namespace or ""
        operation = mapping.soap_operation or ""
        url = f"{self._base_url}{mapping.path}"
        soap_action = mapping.soap_action or f"{namespace}{operation}"

        envelope = self.build_envelope(namespace, operation, arguments,
                                       positional=getattr(mapping, "soap_positional_args", False))

        headers: dict[str, str] = {
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": '""',
        }
        if auth_headers:
            headers.update(auth_headers)

        logger.info("SOAP POST %s op=%s auth=%s", url, operation,
                    "Bearer" if auth_headers and "Bearer" in auth_headers.get("Authorization","") else
                    "Basic" if auth_headers and "Basic" in auth_headers.get("Authorization","") else "none")

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url, content=envelope, headers=headers)

            # CXF returns 500 for SOAP faults but includes a SOAP XML body — parse it.
            # Only treat as parseable SOAP if it looks like a SOAP envelope, not an HTML error page.
            if response.status_code == 500:
                body = response.text.strip()
                if body.startswith("<") and "Envelope" in body and "<html" not in body[:200].lower():
                    return self._parse_response(body, mapping.response_xpath)
                # HTML or non-SOAP 500 — raise so callers can retry with different auth
                raise UpstreamError(StructuredError(
                    code=ErrorCode.UPSTREAM_ERROR,
                    message="Spectrum API returned 500",
                    details={
                        "url": url,
                        "operation": operation,
                        "status_code": 500,
                        "reason": body[:300],
                    },
                ))

            response.raise_for_status()

            # Parse XML response
            result = self._parse_response(response.text, mapping.response_xpath)
            return result

        except httpx.HTTPStatusError as exc:
            raise UpstreamError(StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message=f"SOAP endpoint returned HTTP {exc.response.status_code}",
                details={
                    "url": url,
                    "operation": operation,
                    "status_code": exc.response.status_code,
                    "response_body": exc.response.text[:500],
                },
            ))
        except httpx.RequestError as exc:
            raise UpstreamError(StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message=f"Connection to SOAP endpoint failed: {exc}",
                details={"url": url, "operation": operation, "reason": str(exc)},
            ))

    def _parse_response(self, xml_text: str, response_xpath: str | None) -> dict[str, Any]:
        """Parse SOAP XML response and extract result via response_xpath.

        Detects SOAP faults and raises UpstreamError.
        """
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            raise UpstreamError(StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message=f"Invalid XML in SOAP response: {exc}",
                details={"raw_response": xml_text[:500]},
            ))

        # Check for SOAP Fault
        fault = root.find(f".//{{{_SOAP_NS}}}Fault")
        if fault is not None:
            fault_string = _find_text(fault, "faultstring") or "Unknown SOAP fault"
            fault_code = _find_text(fault, "faultcode") or ""
            fault_detail = _find_text(fault, "detail") or ""
            raise UpstreamError(StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message=f"SOAP Fault: {fault_string}",
                details={
                    "faultcode": fault_code,
                    "faultstring": fault_string,
                    "detail": fault_detail,
                },
            ))

        # Find the Body element
        body = root.find(f"{{{_SOAP_NS}}}Body")
        if body is None:
            return {"raw": xml_text}

        # Get the operation response element (first child of Body)
        response_elem = None
        for child in body:
            response_elem = child
            break

        if response_elem is None:
            return {"raw": xml_text}

        # Convert response element to dict
        result = _element_to_dict(response_elem)

        # Extract via response_xpath if specified
        if response_xpath and isinstance(result, dict):
            return _extract_xpath(result, response_xpath)

        return result if isinstance(result, dict) else {"result": result}


def _xml_escape(text: str) -> str:
    """Escape XML special characters."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _find_text(elem: ET.Element, tag: str) -> str | None:
    """Find text of a child element, ignoring namespaces."""
    # Try direct match first
    child = elem.find(tag)
    if child is not None and child.text:
        return child.text
    # Try namespace-agnostic match
    for sub in elem:
        local_name = sub.tag.split("}")[-1] if "}" in sub.tag else sub.tag
        if local_name == tag and sub.text:
            return sub.text
    return None


def _element_to_dict(elem: ET.Element) -> dict[str, Any] | str:
    """Recursively convert an XML element to a dict.

    - Leaf elements with text → string value
    - Elements with children → nested dict
    - Repeated tags → list
    """
    # Strip namespace from tag
    tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag

    children = list(elem)
    if not children:
        # Leaf node
        return {tag: elem.text or ""}

    # Group children by tag name
    child_dict: dict[str, Any] = {}
    for child in children:
        child_tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        child_value = _element_to_dict(child)

        # Extract the value from the single-key dict
        if isinstance(child_value, dict) and child_tag in child_value:
            child_value = child_value[child_tag]

        if child_tag in child_dict:
            # Convert to list if repeated
            existing = child_dict[child_tag]
            if isinstance(existing, list):
                existing.append(child_value)
            else:
                child_dict[child_tag] = [existing, child_value]
        else:
            child_dict[child_tag] = child_value

    return {tag: child_dict}


def _extract_xpath(data: dict[str, Any], xpath: str) -> dict[str, Any]:
    """Extract a value from a nested dict using dot-notation path.

    E.g. "return" → {"return": data[first_key]["return"]}
         "return.version" → {"version": data[...]["return"]["version"]}
    """
    # First, try to unwrap the top-level response wrapper
    # SOAP responses typically have {operationNameResponse: {return: ...}}
    value: Any = data
    if isinstance(value, dict) and len(value) == 1:
        value = next(iter(value.values()))

    parts = xpath.split(".")
    try:
        for part in parts:
            if isinstance(value, dict):
                value = value[part]
            elif isinstance(value, list):
                value = value[int(part)]
            else:
                break
        result_key = parts[-1]
        return {result_key: value}
    except (KeyError, IndexError, TypeError, ValueError):
        # Fallback — return the whole unwrapped response
        return data

