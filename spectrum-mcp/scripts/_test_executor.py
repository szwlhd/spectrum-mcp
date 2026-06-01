#!/usr/bin/env python3
"""Test mgmt.job.executor.start via the Spectrum MCP connector."""
import asyncio, sys, json, os
sys.path.insert(0, '.')
from connector.services.catalog_loader import load_catalog
from connector.services.http_client import SpectrumHttpClient
from connector.services.schema_validator import SchemaValidator
from connector.services.summariser import Summariser
from connector.services.execute_service import ExecuteService
from connector.services.session_manager import SpectrumSessionManager
from connector.models.policy_context import PolicyContext, PolicyFilter

catalog = load_catalog('connector/catalog/actions.seed.json')
session = SpectrumSessionManager('http://localhost:18080', 'admin', 'admin', 60)
http = SpectrumHttpClient(base_url='http://localhost:18080', session_manager=session)
ctx = PolicyContext(allowed_packs=list({e.domain for e in catalog.all()}))
svc = ExecuteService(catalog, PolicyFilter(), SchemaValidator(), http, Summariser())

async def main():
    result = await svc.execute(
        'mgmt.job.executor.start',
        {'jobDefinitionId': 'HUB_WriteToHub_CustomerBanking_DataType_df'},
        ctx
    )
    print(json.dumps(result.__dict__ if hasattr(result, '__dict__') else str(result), indent=2, default=str))

asyncio.run(main())
