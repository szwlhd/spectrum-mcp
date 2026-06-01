"""Unit tests for SpectrumSoapClient — envelope building, XML parsing, fault handling."""

from __future__ import annotations

import pytest

from connector.models.action_entry import ActionMapping
from connector.models.errors import UpstreamError
from connector.services.soap_client import SpectrumSoapClient, _element_to_dict, _extract_xpath

import xml.etree.ElementTree as ET


# --- Fixtures ---

@pytest.fixture
def client() -> SpectrumSoapClient:
    return SpectrumSoapClient(base_url="http://localhost:18080")


def _soap_mapping(**overrides) -> ActionMapping:
    defaults = dict(
        operation="soap",
        method="POST",
        path="/managers/ManagementAPIService",
        op_name=None,
        soap_operation="getVersionInfo",
        soap_namespace="http://api.managers.dcg.g1.com/",
        response_xpath="return",
    )
    defaults.update(overrides)
    return ActionMapping(**defaults)


# --- Envelope Building ---

class TestBuildEnvelope:
    def test_envelope_no_args(self, client: SpectrumSoapClient):
        env = client.build_envelope("http://api.managers.dcg.g1.com/", "getVersionInfo", {})
        assert 'xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"' in env
        assert 'xmlns:ns="http://api.managers.dcg.g1.com/"' in env
        assert "<ns:getVersionInfo>" in env
        assert "</ns:getVersionInfo>" in env
        # Valid XML
        ET.fromstring(env)

    def test_envelope_with_string_arg(self, client: SpectrumSoapClient):
        env = client.build_envelope("http://job.managers.dcg.g1.com/", "getJob", {"jobId": "abc-123"})
        # Spectrum document/literal binding: operation wrapper has ns: prefix,
        # but child argument elements are UNQUALIFIED (no ns: prefix)
        assert "<jobId>abc-123</jobId>" in env
        assert "<ns:getJob>" in env   # wrapper still namespace-qualified
        ET.fromstring(env)

    def test_envelope_with_multiple_args(self, client: SpectrumSoapClient):
        env = client.build_envelope("http://test.com/", "search", {"query": "hello", "limit": "10"})
        assert "<query>hello</query>" in env
        assert "<limit>10</limit>" in env
        ET.fromstring(env)

    def test_envelope_escapes_xml_special_chars(self, client: SpectrumSoapClient):
        env = client.build_envelope("http://test.com/", "op", {"val": 'a<b&c"d'})
        assert "a&lt;b&amp;c&quot;d" in env
        ET.fromstring(env)

    def test_envelope_with_dict_arg(self, client: SpectrumSoapClient):
        env = client.build_envelope("http://test.com/", "op", {"record": {"name": "Alice", "age": "30"}})
        assert "<record>" in env
        assert "<name>Alice</name>" in env
        ET.fromstring(env)

    def test_envelope_with_list_arg(self, client: SpectrumSoapClient):
        env = client.build_envelope("http://test.com/", "op", {"ids": ["a", "b", "c"]})
        assert env.count("<ids>") == 3
        ET.fromstring(env)


# --- XML Response Parsing ---

class TestParseResponse:
    def test_simple_response(self, client: SpectrumSoapClient):
        xml = '''<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
          <soap:Body>
            <ns2:getVersionInfoResponse xmlns:ns2="http://api.managers.dcg.g1.com/">
              <return><name>Spectrum</name><version>2023.1</version></return>
            </ns2:getVersionInfoResponse>
          </soap:Body>
        </soap:Envelope>'''
        result = client._parse_response(xml, "return")
        assert "return" in result
        assert result["return"]["name"] == "Spectrum"
        assert result["return"]["version"] == "2023.1"

    def test_multiple_return_elements(self, client: SpectrumSoapClient):
        xml = '''<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
          <soap:Body>
            <ns2:getVersionInfoResponse xmlns:ns2="http://api.managers.dcg.g1.com/">
              <return><name>Module A</name></return>
              <return><name>Module B</name></return>
            </ns2:getVersionInfoResponse>
          </soap:Body>
        </soap:Envelope>'''
        result = client._parse_response(xml, "return")
        assert "return" in result
        assert isinstance(result["return"], list)
        assert len(result["return"]) == 2

    def test_no_xpath_returns_full_body(self, client: SpectrumSoapClient):
        xml = '''<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
          <soap:Body>
            <ns2:opResponse xmlns:ns2="http://test.com/">
              <return>hello</return>
            </ns2:opResponse>
          </soap:Body>
        </soap:Envelope>'''
        result = client._parse_response(xml, None)
        assert "opResponse" in result

    def test_soap_fault_raises(self, client: SpectrumSoapClient):
        xml = '''<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
          <soap:Body>
            <soap:Fault>
              <faultcode>soap:Server</faultcode>
              <faultstring>Something went wrong</faultstring>
            </soap:Fault>
          </soap:Body>
        </soap:Envelope>'''
        with pytest.raises(UpstreamError) as exc_info:
            client._parse_response(xml, "return")
        assert "Something went wrong" in str(exc_info.value)

    def test_invalid_xml_raises(self, client: SpectrumSoapClient):
        with pytest.raises(UpstreamError) as exc_info:
            client._parse_response("not xml at all", "return")
        assert "Invalid XML" in str(exc_info.value)


# --- ActionMapping SOAP Validation ---

class TestSoapMappingValidation:
    def test_soap_valid(self):
        m = ActionMapping(
            operation="soap", method="POST", path="/managers/Test",
            op_name=None, soap_operation="getInfo", soap_namespace="http://test.com/"
        )
        assert m.operation == "soap"

    def test_soap_missing_operation_raises(self):
        with pytest.raises(ValueError, match="soap_operation is required"):
            ActionMapping(
                operation="soap", method="POST", path="/managers/Test",
                op_name=None, soap_namespace="http://test.com/"
            )

    def test_soap_missing_namespace_raises(self):
        with pytest.raises(ValueError, match="soap_namespace is required"):
            ActionMapping(
                operation="soap", method="POST", path="/managers/Test",
                op_name=None, soap_operation="getInfo"
            )

    def test_soap_missing_path_raises(self):
        with pytest.raises(ValueError, match="path is required"):
            ActionMapping(
                operation="soap", method="POST", path=None,
                op_name=None, soap_operation="getInfo", soap_namespace="http://test.com/"
            )

    def test_invalid_operation_still_raises(self):
        with pytest.raises(ValueError, match="mapping.operation must be one of"):
            ActionMapping(operation="bogus", method=None, path=None, op_name=None)


# --- xpath extraction ---

class TestExtractXpath:
    def test_simple_key(self):
        data = {"getVersionInfoResponse": {"return": {"name": "Spectrum"}}}
        result = _extract_xpath(data, "return")
        assert result == {"return": {"name": "Spectrum"}}

    def test_nested_key(self):
        data = {"opResponse": {"return": {"info": {"version": "1.0"}}}}
        result = _extract_xpath(data, "return.info.version")
        assert result == {"version": "1.0"}

    def test_missing_key_returns_original(self):
        data = {"opResponse": {"other": "val"}}
        result = _extract_xpath(data, "return")
        assert result == data

