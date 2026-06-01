# Implementation Plan: Spectrum Manager Actions — Seed File Additions

**Plan for**: Feature 003 — Spectrum Manager Actions
**Scope**: Add all `mgmt.*` actions to `actions.seed.json` by category, making them discoverable
and executable through the existing 3-tool MCP surface.
**Approach**: Category-by-category, P1 first. Each category is a self-contained deliverable.

---

## Transport Reference

All manager actions use one of two transports:

| Transport | operation value | How it works |
|-----------|----------------|--------------|
| **SOAP** | `"soap"` | POST SOAP 1.1 envelope to `/managers/{ServiceName}` with `Content-Type: text/xml` + Bearer token |
| **REST** | `"rest"` | GET/POST to `/managers/{endpoint}` with Bearer token (existing transport, no new code) |

**New `ActionMapping` fields needed before catalog entries work:**
- `operation: "soap"` — new valid value (add to `_VALID_OPERATIONS` in `action_entry.py`)
- `soap_action: str | None` — SOAPAction header (e.g. `"http://api.managers.dcg.g1.com/getVersionInfo"`)
- `soap_body_builder: str | None` — named builder key (e.g. `"simple_soap"`, `"job_submit"`)
- `response_xpath: str | None` — dot-path to result in parsed XML (e.g. `"return"`, `"return.version"`)

**SOAP envelope pattern** (all managers use same wrapper, only body varies):
```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ns="{namespace}">
  <soapenv:Header/>
  <soapenv:Body>
    <ns:{operationName}>
      {fields from arguments dict}
    </ns:{operationName}>
  </soapenv:Body>
</soapenv:Envelope>
```

---

## Category Delivery Order

| Phase | Category | Priority | Action Count | Transport | Notes |
|-------|----------|----------|-------------|-----------|-------|
| **Phase 1** | Platform Info & Health | P1 | 5 | SOAP + REST | Start here — read-only, easiest to verify |
| **Phase 2** | Geocoding Configuration | P1 | 5 | SOAP + REST | Complements existing `geo.*` actions |
| **Phase 3** | Job Management | P1 | 6 | SOAP | Core orchestration use case |
| **Phase 4** | Dataflow Management | P2 | 9 | SOAP + REST | Pipeline deploy/inspect |
| **Phase 5** | Process Flow Management | P2 | 6 | SOAP | Scheduled pipeline orchestration |
| **Phase 6** | Data Sources & File I/O | P2 | 7 | SOAP + REST | Connection discovery |
| **Phase 7** | Matching & Data Quality | P3 | 6 | SOAP + REST | Match rule management |
| **Phase 8** | Platform Administration | P3 | 6 | SOAP | Folders, versioning, ACL, reports |

**Total: 50 new catalog entries across 8 categories**

---

## Phase 1 — Platform Info & Health (`mgmt.platform`) ✦ P1

### Actions to add

| Action ID | SOAP/REST Service | Operation | Description |
|-----------|-------------------|-----------|-------------|
| `mgmt.platform.version` | `ManagementAPIService` | `getVersionInfo` | Spectrum server version, build, edition |
| `mgmt.platform.license` | `ManagementAPIService` | `getLicenseInfo` | Licence details, expiry, entitled modules |
| `mgmt.platform.server_info` | `ServerManagerService` | `getServerVersion` + `listRemoteServerDescriptors` | Server cluster info |
| `mgmt.platform.gateway_config` | `PlatformConfigurationManagerService` | `getGatewayConfiguration` | Gateway/proxy configuration |
| `mgmt.platform.runtime_status` | `PlatformRuntime` (REST) | `GET /managers/PlatformRuntime` | Runtime health metrics |

### Catalog entry template (Phase 1)

```json
{
  "action_id": "mgmt.platform.version",
  "domain": "management",
  "title": "Get Spectrum Server Version",
  "description": "Returns the Spectrum server version, build number, edition, and installed module versions.",
  "keywords": ["version", "platform", "server", "build", "edition", "spectrum", "management", "info"],
  "inputs_schema": {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": [],
    "properties": {},
    "additionalProperties": false
  },
  "examples": [
    {
      "input": {},
      "output": { "version": "2023.1.0", "build": "20231001", "edition": "Enterprise" }
    }
  ],
  "mapping": {
    "operation": "soap",
    "method": "POST",
    "path": "/managers/ManagementAPIService",
    "soap_action": "http://api.managers.dcg.g1.com/getVersionInfo",
    "soap_body_builder": "simple_soap",
    "soap_operation": "getVersionInfo",
    "soap_namespace": "http://api.managers.dcg.g1.com/",
    "response_xpath": "return",
    "param_prefix": null,
    "response_key": null,
    "body_builder": null,
    "op_name": null
  },
  "notes": "SOAP: ManagementAPIService.getVersionInfo. No inputs required. Returns version object."
}
```

### Keywords per action (Phase 1)

| Action ID | Keywords |
|-----------|---------|
| `mgmt.platform.version` | version, platform, server, build, edition, spectrum, management, info |
| `mgmt.platform.license` | license, licence, expiry, modules, entitlement, management, platform |
| `mgmt.platform.server_info` | server, cluster, remote, nodes, management, infrastructure |
| `mgmt.platform.gateway_config` | gateway, configuration, proxy, management, platform, config |
| `mgmt.platform.runtime_status` | runtime, health, status, platform, metrics, management |

---

## Phase 2 — Geocoding Configuration (`mgmt.geocode_config`) ✦ P1

### Actions to add

| Action ID | SOAP/REST Service | Operation | Description |
|-----------|-------------------|-----------|-------------|
| `mgmt.geocode_config.dictionaries` | `GlobalGeocodeManager` | `getConfiguredDictionaries` | List installed geocoding databases |
| `mgmt.geocode_config.countries` | `GlobalGeocodeManager` + `ConfiguredCountriesService` | `getCountries` / `getCounfiguredCountryList` | Countries with configured geocoding data |
| `mgmt.geocode_config.capabilities` | `GlobalGeocodeManager` | `getCapabilities` | What geocoding capabilities are licensed/installed |
| `mgmt.geocode_config.typeahead_dbs` | `TypeAheadDictionaryManagerService` | `getAllDBNames` | Available type-ahead address databases |
| `mgmt.geocode_config.full_config` | `GlobalGeocodeConfiguration` (REST) | `GET /managers/GlobalGeocodeConfiguration` | Complete geocoding configuration |

### Key notes

- `getConfiguredDictionaries` returns list of dict names, countries, and install status
- `getCapabilities` is useful pre-flight before calling `geo.geocode` — confirms what precision is available
- `ConfiguredCountriesService.getCounfiguredCountryList` (note: typo in Spectrum API) merges with `getCountries`
- REST endpoint `GlobalGeocodeConfiguration` may need WADL inspection to find correct GET path

### Keywords per action (Phase 2)

| Action ID | Keywords |
|-----------|---------|
| `mgmt.geocode_config.dictionaries` | geocode, dictionaries, databases, installed, countries, geocoding, config |
| `mgmt.geocode_config.countries` | countries, geocoding, configured, coverage, supported, global |
| `mgmt.geocode_config.capabilities` | capabilities, geocoding, precision, rooftop, installed, licensed |
| `mgmt.geocode_config.typeahead_dbs` | typeahead, autocomplete, address, databases, dictionaries |
| `mgmt.geocode_config.full_config` | geocode, configuration, settings, full, complete, management |

---

## Phase 3 — Job Management (`mgmt.job`) ✦ P1

### Actions to add

| Action ID | SOAP Service | Operation | Inputs | Description |
|-----------|-------------|-----------|--------|-------------|
| `mgmt.job.list` | `JobManagerService` | `listJobs` | `pageSize?`, `pageNumber?` | Paginated list of all jobs with status |
| `mgmt.job.get` | `JobManagerService` | `getJob` | `jobId` | Full job details and execution state |
| `mgmt.job.submit` | `JobManagerService` | `submitJob` | `dataflowName`, `description?` | Submit a batch job for a named dataflow |
| `mgmt.job.cancel` | `JobManagerService` | `cancelJob` | `jobId` | Cancel a running or queued job |
| `mgmt.job.pause` | `JobManagerService` | `pauseJob` | `jobId` | Pause a running job |
| `mgmt.job.resume` | `JobManagerService` | `resumeJob` | `jobId` | Resume a paused job |

### Schema details

**mgmt.job.submit inputs:**
```json
{
  "dataflowName": { "type": "string", "description": "Name of the dataflow to run" },
  "description": { "type": "string", "description": "Optional job description/comment" }
}
```

**mgmt.job.get / cancel / pause / resume inputs:**
```json
{
  "jobId": { "type": "string", "description": "Job ID returned from submit or list" }
}
```

**mgmt.job.list inputs:**
```json
{
  "pageSize": { "type": "integer", "default": 20, "description": "Number of jobs per page" },
  "pageNumber": { "type": "integer", "default": 0, "description": "Zero-based page number" }
}
```

### Expected response shape (mgmt.job.get)
```json
{
  "jobId": "abc-123",
  "dataflowName": "MyDataflow",
  "executionState": "SUCCEEDED",
  "startTime": "2026-03-10T08:00:00Z",
  "endTime": "2026-03-10T08:05:00Z",
  "inputRecords": 10000,
  "outputRecords": 9987,
  "malformedRecords": 13
}
```

### Keywords per action (Phase 3)

| Action ID | Keywords |
|-----------|---------|
| `mgmt.job.list` | job, list, history, batch, jobs, status, management |
| `mgmt.job.get` | job, status, execution, state, details, management |
| `mgmt.job.submit` | job, submit, run, execute, batch, dataflow, start, management |
| `mgmt.job.cancel` | job, cancel, stop, abort, management |
| `mgmt.job.pause` | job, pause, suspend, management |
| `mgmt.job.resume` | job, resume, continue, restart, management |

---

## Phase 4 — Dataflow Management (`mgmt.dataflow`) ✦ P2

### Actions to add

| Action ID | SOAP/REST Service | Operation | Inputs | Description |
|-----------|-------------------|-----------|--------|-------------|
| `mgmt.dataflow.list` | `DataflowManagerService` | `listDataflowDescriptors` | none | All dataflows with name, version, exposure status |
| `mgmt.dataflow.get` | `DataflowManagerService` | `getDescriptor` | `dataflowName` | Full descriptor for a named dataflow |
| `mgmt.dataflow.expose` | `DataflowManagerService` | `exposeDataflow` | `dataflowName` | Expose dataflow as a REST service endpoint |
| `mgmt.dataflow.unexpose` | `DataflowManagerService` | `unExposeDataflow` | `dataflowName` | Remove a dataflow's REST service exposure |
| `mgmt.dataflow.validate` | `DataflowManagerService` | `validateDataflow` | `dataflowName` | Validate a dataflow definition (returns errors) |
| `mgmt.dataflow.export` | `DataflowManagerService` | `exportDataflow` | `dataflowName` | Export dataflow XML definition |
| `mgmt.dataflow.import` | `DataflowManagerService` | `importDataflow` | `dataflowXml` | Import a dataflow XML definition |
| `mgmt.dataflow.list_stages` | `StageManagerService` | `getStageDescriptors` | none | All available processing stage types |
| `mgmt.dataflow.list_adapters` | `RESTExposureManagerService` | `listInputAdapters` + `listOutputAdapters` | none | Available REST input/output adapters |

### Notes
- `expose`/`unexpose` are write operations — include `notes` warning about side effects
- `export` returns XML — connector should return it as a string field in the response dict
- `import` accepts XML string — validate it is non-empty in `inputs_schema`
- `list_stages` is useful for agents building or inspecting dataflow definitions

### Keywords per action (Phase 4)

| Action ID | Keywords |
|-----------|---------|
| `mgmt.dataflow.list` | dataflow, list, pipeline, definitions, catalog, management |
| `mgmt.dataflow.get` | dataflow, get, descriptor, definition, details, management |
| `mgmt.dataflow.expose` | dataflow, expose, publish, service, REST, endpoint, management |
| `mgmt.dataflow.unexpose` | dataflow, unexpose, unpublish, remove, service, management |
| `mgmt.dataflow.validate` | dataflow, validate, check, errors, definition, management |
| `mgmt.dataflow.export` | dataflow, export, download, xml, definition, backup, management |
| `mgmt.dataflow.import` | dataflow, import, upload, xml, definition, deploy, management |
| `mgmt.dataflow.list_stages` | stages, types, components, processing, dataflow, management |
| `mgmt.dataflow.list_adapters` | adapters, input, output, REST, connectors, management |

---

## Phase 5 — Process Flow Management (`mgmt.processflow`) ✦ P2

### Actions to add

| Action ID | SOAP Service | Operation | Inputs | Description |
|-----------|-------------|-----------|--------|-------------|
| `mgmt.processflow.list` | `ProcessFlowManagerService` | `listAllDescriptors` | none | All process flows with name and exposure status |
| `mgmt.processflow.start` | `ProcessFlowManagerService` | `startProcessFlow` | `processFlowName` | Start a process flow |
| `mgmt.processflow.stop` | `ProcessFlowManagerService` | `stopProcessFlow` | `processFlowName` | Stop a running process flow |
| `mgmt.processflow.status` | `ProcessFlowManagerService` | `getProcessFlowStatus` | `processFlowName` | Get execution status of a process flow |
| `mgmt.processflow.export` | `ProcessFlowManagerService` | `exportProcessFlow` | `processFlowName` | Export process flow XML definition |
| `mgmt.processflow.import` | `ProcessFlowManagerService` | `importProcessFlow` | `processFlowXml` | Import a process flow XML definition |

### Notes
- Process flows are event-driven / scheduled wrappers around dataflows
- `start`/`stop` are write operations — include `notes` warning
- `status` returns similar shape to `mgmt.job.get` — `executionState`, timestamps, record counts

### Keywords per action (Phase 5)

| Action ID | Keywords |
|-----------|---------|
| `mgmt.processflow.list` | processflow, list, scheduled, pipeline, management |
| `mgmt.processflow.start` | processflow, start, run, trigger, scheduled, management |
| `mgmt.processflow.stop` | processflow, stop, halt, cancel, management |
| `mgmt.processflow.status` | processflow, status, state, execution, management |
| `mgmt.processflow.export` | processflow, export, xml, definition, backup, management |
| `mgmt.processflow.import` | processflow, import, xml, definition, deploy, management |

---

## Phase 6 — Data Sources & File I/O (`mgmt.datasource`) ✦ P2

### Actions to add

| Action ID | SOAP/REST Service | Operation | Inputs | Description |
|-----------|-------------------|-----------|--------|-------------|
| `mgmt.datasource.list` | `DataSourceManagerService` | `getConnections` | none | All configured DB/file connections |
| `mgmt.datasource.get` | `DataSourceManagerService` | `getConnectionByName` | `connectionName` | Connection details by name |
| `mgmt.datasource.test` | `DataSourceManagerService` | `testConnection` | `connectionName` | Test if a connection is reachable |
| `mgmt.datasource.create` | `DataSourceManagerService` | `createConnection` | `connectionName`, `driverName`, `url`, `username?` | Create a new DB connection |
| `mgmt.datasource.delete` | `DataSourceManagerService` | `deleteConnection` | `connectionName` | Delete a connection by name |
| `mgmt.datasource.list_file_servers` | `FileServerManagerService` | `listFileServerConnections` | none | All configured file server connections |
| `mgmt.datasource.browse_files` | `FileServerManagerService` | `findDirectoryItems` | `path`, `connectionName?` | Browse files at a path on the file server |

### Notes
- `create` and `delete` are write operations — include `notes` warning
- `test` is safe to call frequently — returns `{success: true/false, error: "..."}`
- `browse_files` is useful for agents that need to find input files before submitting a job
- `fileio_config` REST endpoint deferred until WADL is inspected

### Keywords per action (Phase 6)

| Action ID | Keywords |
|-----------|---------|
| `mgmt.datasource.list` | datasource, connection, database, list, connections, management |
| `mgmt.datasource.get` | datasource, connection, details, database, management |
| `mgmt.datasource.test` | datasource, test, connectivity, ping, connection, management |
| `mgmt.datasource.create` | datasource, create, connection, database, new, management |
| `mgmt.datasource.delete` | datasource, delete, remove, connection, management |
| `mgmt.datasource.list_file_servers` | file, server, connections, fileserver, list, management |
| `mgmt.datasource.browse_files` | files, browse, directory, listing, path, management |

---

## Phase 7 — Matching & Data Quality (`mgmt.matching`) ✦ P3

### Actions to add

| Action ID | SOAP/REST Service | Operation | Inputs | Description |
|-----------|-------------------|-----------|--------|-------------|
| `mgmt.matching.list_rules` | `MatchRuleConfigurationManagerService` | `listMatchRuleNames` | none | All configured match rule names |
| `mgmt.matching.get_rule` | `MatchRuleConfigurationManagerService` | `getRuleByName` | `ruleName` | Full match rule definition |
| `mgmt.matching.list_bob_rules` | `BestOfBreedRulesRepositorySoapService` | `listBobRuleNames` | none | All best-of-breed rule names |
| `mgmt.matching.get_bob_rule` | `BestOfBreedRulesRepositorySoapService` | `getBobRule` | `ruleName` | Full best-of-breed rule definition |
| `mgmt.matching.list_libraries` | `LibraryConfigurationManagerService` | `getTableNames` | none | All user-defined library table names |
| `mgmt.matching.evaluate` | `MatcherEvaluationRuntimeService` | `evaluate` | `ruleName`, `record1`, `record2` | Evaluate match score between two records |

### Notes
- `evaluate` is the most valuable action here — real-time match scoring
- `list_rules` / `get_rule` are read-only — safe for agents to call
- CDQ REST endpoints (`CDQConfiguration`, `CDQRuntime`) deferred until WADL is inspected

### Keywords per action (Phase 7)

| Action ID | Keywords |
|-----------|---------|
| `mgmt.matching.list_rules` | match, rules, matching, list, configuration, dedup, management |
| `mgmt.matching.get_rule` | match, rule, definition, configuration, management |
| `mgmt.matching.list_bob_rules` | best of breed, bob, rules, matching, list, management |
| `mgmt.matching.get_bob_rule` | best of breed, bob, rule, definition, management |
| `mgmt.matching.list_libraries` | library, tables, matching, list, management |
| `mgmt.matching.evaluate` | match, evaluate, score, compare, records, dedup, similarity |

---

## Phase 8 — Platform Administration (`mgmt.admin`) ✦ P3

### Actions to add

| Action ID | SOAP Service | Operation | Inputs | Description |
|-----------|-------------|-----------|--------|-------------|
| `mgmt.admin.license` | `LicenseManagerService` | `getLicense` | none | Full licence details and module entitlements |
| `mgmt.admin.version_history` | `VersioningManagerService` | `getVersionHistory` | `entityName`, `entityType` | Version history for a dataflow or process flow |
| `mgmt.admin.list_folders` | `FolderManagerService` | `getRootFolders` | none | Root folder structure in Spectrum repository |
| `mgmt.admin.check_permission` | `AclManagerService` | `hasPermission` | `entityName`, `permission` | Check if current user has a named permission |
| `mgmt.admin.notification_status` | `NotificationManagerService` | `isEnabled` + `getTransport` | none | Notification system status and transport config |
| `mgmt.admin.list_reports` | `ReportManagerService` | `listAllReportTemplateDescriptors` | none | Available report templates |

### Notes
- `check_permission` is read-only ACL check — safe for agents
- `license` is similar to `mgmt.platform.license` but from a different service with more module detail
- `list_folders` is useful for agents that need to navigate the Spectrum repository

### Keywords per action (Phase 8)

| Action ID | Keywords |
|-----------|---------|
| `mgmt.admin.license` | license, licence, entitlement, modules, expiry, management, admin |
| `mgmt.admin.version_history` | version, history, versions, dataflow, processflow, management |
| `mgmt.admin.list_folders` | folders, repository, structure, list, management, admin |
| `mgmt.admin.check_permission` | permission, acl, access, control, check, management |
| `mgmt.admin.notification_status` | notification, email, alert, status, transport, management |
| `mgmt.admin.list_reports` | reports, templates, list, management, admin |

---

## Code Changes Required (alongside catalog entries)

### 1. `connector/models/action_entry.py` — extend `ActionMapping`

Add new fields to support SOAP transport:

```python
# New fields on ActionMapping dataclass
soap_action: str | None = None       # SOAPAction HTTP header value
soap_operation: str | None = None    # XML operation element name
soap_namespace: str | None = None    # XML namespace for the operation
response_xpath: str | None = None    # dot-path to extract from parsed XML response
```

Update `_VALID_OPERATIONS` to include `"soap"`.

### 2. `connector/services/catalog_loader.py` — load new fields

Read `soap_action`, `soap_operation`, `soap_namespace`, `response_xpath` from JSON into `ActionMapping`.

### 3. `connector/services/soap_client.py` — new file

Thin SOAP transport client:

```python
class SpectrumSoapClient:
    """Builds and executes SOAP 1.1 requests against /managers/ endpoints."""

    async def call(
        self,
        mapping: ActionMapping,
        arguments: dict[str, Any],
        token: str | None = None,
    ) -> dict[str, Any]:
        """Build SOAP envelope, POST it, parse XML response."""
        envelope = self._build_envelope(
            namespace=mapping.soap_namespace,
            operation=mapping.soap_operation,
            arguments=arguments,
        )
        # POST with Bearer token + text/xml content type
        # Parse XML → dict via xml.etree.ElementTree (stdlib, no extra deps)
        # Extract result via response_xpath dot-notation
        ...
```

### 4. `connector/services/http_client.py` — add `_call_soap()` branch

Wire `SpectrumSoapClient` into the existing `call()` dispatch:

```python
elif mapping.operation == "soap":
    return await self._call_soap(mapping, arguments)
```

### 5. `connector/server.py` — add `"management"` to allowed_packs

```python
_default_policy_ctx = PolicyContext(
    allowed_packs=list({e.domain for e in catalog.all()}),  # already picks up "management" automatically
    ...
)
```

No explicit change needed — `allowed_packs` is derived from catalog domains dynamically.

---

## Catalog JSON structure for SOAP actions

All SOAP actions follow this mapping template (only values differ):

```json
"mapping": {
  "operation": "soap",
  "method": "POST",
  "path": "/managers/{ServiceName}",
  "soap_action": "{namespace}{operationName}",
  "soap_operation": "{operationName}",
  "soap_namespace": "{namespace}",
  "response_xpath": "return",
  "param_prefix": null,
  "response_key": null,
  "body_builder": null,
  "op_name": null
}
```

All REST manager actions follow the existing REST template:

```json
"mapping": {
  "operation": "rest",
  "method": "GET",
  "path": "/managers/{EndpointName}",
  "param_prefix": null,
  "response_key": null,
  "body_builder": null,
  "op_name": null,
  "soap_action": null,
  "soap_operation": null,
  "soap_namespace": null,
  "response_xpath": null
}
```

---

## Delivery Checklist

### Phase 1 (P1) — Platform Info
- [ ] `mgmt.platform.version` — SOAP `ManagementAPIService.getVersionInfo`
- [ ] `mgmt.platform.license` — SOAP `ManagementAPIService.getLicenseInfo`
- [ ] `mgmt.platform.server_info` — SOAP `ServerManagerService.getServerVersion`
- [ ] `mgmt.platform.gateway_config` — SOAP `PlatformConfigurationManagerService.getGatewayConfiguration`
- [ ] `mgmt.platform.runtime_status` — REST `GET /managers/PlatformRuntime`

### Phase 2 (P1) — Geocoding Config
- [ ] `mgmt.geocode_config.dictionaries` — SOAP `GlobalGeocodeManager.getConfiguredDictionaries`
- [ ] `mgmt.geocode_config.countries` — SOAP `GlobalGeocodeManager.getCountries`
- [ ] `mgmt.geocode_config.capabilities` — SOAP `GlobalGeocodeManager.getCapabilities`
- [ ] `mgmt.geocode_config.typeahead_dbs` — SOAP `TypeAheadDictionaryManagerService.getAllDBNames`
- [ ] `mgmt.geocode_config.full_config` — REST `GET /managers/GlobalGeocodeConfiguration`

### Phase 3 (P1) — Job Management
- [ ] `mgmt.job.list` — SOAP `JobManagerService.listJobs`
- [ ] `mgmt.job.get` — SOAP `JobManagerService.getJob`
- [ ] `mgmt.job.submit` — SOAP `JobManagerService.submitJob`
- [ ] `mgmt.job.cancel` — SOAP `JobManagerService.cancelJob`
- [ ] `mgmt.job.pause` — SOAP `JobManagerService.pauseJob`
- [ ] `mgmt.job.resume` — SOAP `JobManagerService.resumeJob`

### Phase 4 (P2) — Dataflow Management
- [ ] `mgmt.dataflow.list` — SOAP `DataflowManagerService.listDataflowDescriptors`
- [ ] `mgmt.dataflow.get` — SOAP `DataflowManagerService.getDescriptor`
- [ ] `mgmt.dataflow.expose` — SOAP `DataflowManagerService.exposeDataflow`
- [ ] `mgmt.dataflow.unexpose` — SOAP `DataflowManagerService.unExposeDataflow`
- [ ] `mgmt.dataflow.validate` — SOAP `DataflowManagerService.validateDataflow`
- [ ] `mgmt.dataflow.export` — SOAP `DataflowManagerService.exportDataflow`
- [ ] `mgmt.dataflow.import` — SOAP `DataflowManagerService.importDataflow`
- [ ] `mgmt.dataflow.list_stages` — SOAP `StageManagerService.getStageDescriptors`
- [ ] `mgmt.dataflow.list_adapters` — SOAP `RESTExposureManagerService.listInputAdapters`

### Phase 5 (P2) — Process Flow Management
- [ ] `mgmt.processflow.list` — SOAP `ProcessFlowManagerService.listAllDescriptors`
- [ ] `mgmt.processflow.start` — SOAP `ProcessFlowManagerService.startProcessFlow`
- [ ] `mgmt.processflow.stop` — SOAP `ProcessFlowManagerService.stopProcessFlow`
- [ ] `mgmt.processflow.status` — SOAP `ProcessFlowManagerService.getProcessFlowStatus`
- [ ] `mgmt.processflow.export` — SOAP `ProcessFlowManagerService.exportProcessFlow`
- [ ] `mgmt.processflow.import` — SOAP `ProcessFlowManagerService.importProcessFlow`

### Phase 6 (P2) — Data Sources
- [ ] `mgmt.datasource.list` — SOAP `DataSourceManagerService.getConnections`
- [ ] `mgmt.datasource.get` — SOAP `DataSourceManagerService.getConnectionByName`
- [ ] `mgmt.datasource.test` — SOAP `DataSourceManagerService.testConnection`
- [ ] `mgmt.datasource.create` — SOAP `DataSourceManagerService.createConnection`
- [ ] `mgmt.datasource.delete` — SOAP `DataSourceManagerService.deleteConnection`
- [ ] `mgmt.datasource.list_file_servers` — SOAP `FileServerManagerService.listFileServerConnections`
- [ ] `mgmt.datasource.browse_files` — SOAP `FileServerManagerService.findDirectoryItems`

### Phase 7 (P3) — Matching
- [ ] `mgmt.matching.list_rules` — SOAP `MatchRuleConfigurationManagerService.listMatchRuleNames`
- [ ] `mgmt.matching.get_rule` — SOAP `MatchRuleConfigurationManagerService.getRuleByName`
- [ ] `mgmt.matching.list_bob_rules` — SOAP `BestOfBreedRulesRepositorySoapService.listBobRuleNames`
- [ ] `mgmt.matching.get_bob_rule` — SOAP `BestOfBreedRulesRepositorySoapService.getBobRule`
- [ ] `mgmt.matching.list_libraries` — SOAP `LibraryConfigurationManagerService.getTableNames`
- [ ] `mgmt.matching.evaluate` — SOAP `MatcherEvaluationRuntimeService.evaluate`

### Phase 8 (P3) — Administration
- [ ] `mgmt.admin.license` — SOAP `LicenseManagerService.getLicense`
- [ ] `mgmt.admin.version_history` — SOAP `VersioningManagerService.getVersionHistory`
- [ ] `mgmt.admin.list_folders` — SOAP `FolderManagerService.getRootFolders`
- [ ] `mgmt.admin.check_permission` — SOAP `AclManagerService.hasPermission`
- [ ] `mgmt.admin.notification_status` — SOAP `NotificationManagerService.isEnabled`
- [ ] `mgmt.admin.list_reports` — SOAP `ReportManagerService.listAllReportTemplateDescriptors`

---

## SOAP Namespace Reference

| Service | Namespace |
|---------|-----------|
| `ManagementAPIService` | `http://api.managers.dcg.g1.com/` |
| `ServerManagerService` | `http://cluster.managers.dcg.g1.com/` |
| `PlatformConfigurationManagerService` | `http://managers.dcg.g1.com/` |
| `JobManagerService` | `http://job.managers.dcg.g1.com/` |
| `DataflowManagerService` | `http://dataflow.managers.dcg.g1.com/` |
| `ProcessFlowManagerService` | `http://processflow.managers.dcg.g1.com/` |
| `DataSourceManagerService` | `http://datasource.managers.dcg.g1.com/` |
| `FileServerManagerService` | `http://fileserver.managers.dcg.g1.com/` |
| `GlobalGeocodeManager` | `http://soap.config.geocoding.spectrum.pb.com/` |
| `ConfiguredCountriesService` | `http://ws.managers.gav.spectrum.pb.com/` |
| `TypeAheadDictionaryManagerService` | `http://ws.managers.gav.spectrum.pb.com/` |
| `MatchRuleConfigurationManagerService` | `http://configuration.matchrule.matcher.datasight.component.g1.com/` |
| `BestOfBreedRulesRepositorySoapService` | `http://ws.rulesRepository.BestOfBreed.datasight.component.g1.com/` |
| `LibraryConfigurationManagerService` | `http://configuration.library.matching.spectrum.pb.com/` |
| `MatcherEvaluationRuntimeService` | `http://matcher.datasight.component.g1.com/` |
| `LicenseManagerService` | `http://license.managers.dcg.g1.com/` |
| `VersioningManagerService` | `http://versioning.managers.dcg.g1.com/` |
| `FolderManagerService` | `http://folder.managers.dcg.g1.com/` |
| `AclManagerService` | `http://access.managers.dcg.g1.com/` |
| `NotificationManagerService` | `http://notification.managers.dcg.g1.com/` |
| `ReportManagerService` | `http://report.managers.dcg.g1.com/` |
| `StageManagerService` | `http://stage.managers.dcg.g1.com/` |
| `RESTExposureManagerService` | `http://rest.webservice.dataflow.ws.core.runtime.server.platform.spectrum.pb.com/` |

---

## README fix — remove duplicate content

The `README.md` currently has a duplicate second half starting at line ~175. The `## Run` section is
also missing its code block. This should be fixed as part of this feature branch housekeeping:

```markdown
## Run

\`\`\`bash
# Reads credentials from .env automatically
python -m connector

# Or override
SPECTRUM_BASE_URL=http://my-host:18080 SPECTRUM_USERNAME=admin SPECTRUM_PASSWORD=admin python -m connector
\`\`\`
```

