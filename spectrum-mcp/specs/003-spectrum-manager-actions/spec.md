# Feature Specification: Spectrum Manager Actions

**Feature Branch**: `003-spectrum-manager-actions`
**Created**: 2026-03-10
**Status**: ✅ Implemented (2026-03-10)
**Depends on**: 001 (Spectrum MCP Connector), 002 (Session Auth)

## Objective

Extend the Action Catalog with a new `management` domain covering Spectrum's platform management
capabilities exposed at `http://{host}:18080/managers/`. These actions let agents inspect platform
health, manage jobs and dataflows, explore data sources, configure geocoding dictionaries, and perform
other operational tasks — all through the same 3-tool MCP surface (`search`, `describe`, `execute`).

The management layer uses SOAP (via CXF) and REST (via WADL). This spec defines which services to
surface, how they are grouped, the transport strategy (SOAP-to-REST bridge vs native REST), and the
new action catalog entries required.

## Target Users

- **Precisely engineers** monitoring or automating Spectrum platform operations via AI agents
- **Customer DevOps** running the connector in CI/CD pipelines (e.g. deploy a dataflow, submit a job)
- **AI agents** that need to inspect platform state before or after executing data actions

## Non-Goals

- Full coverage of every SOAP method on every manager (35 services × N methods would be hundreds of actions)
- UI/portal for manager configuration
- Write operations that alter platform security policy (ACL creation/deletion) — read-only ACL check only
- SOAP envelope generation exposed to callers — all SOAP is wrapped internally

## Service Inventory & Categorisation

The `http://localhost:18080/managers/` endpoint exposes **35 SOAP services** and **14 REST services**.
They are grouped into 8 functional categories below. Each category maps to a sub-domain prefix in the
action catalog (e.g. `mgmt.platform.*`, `mgmt.job.*`).

---

### Category 1 — Platform Info & Health (`mgmt.platform`)

**Purpose**: Inspect server version, licence status, gateway configuration, and runtime health.
**Priority**: P1 — most useful for any agent that needs to know what platform it is talking to.

| SOAP/REST Service | Key Operations | Proposed Action IDs |
|---|---|---|
| `ManagementAPIService` (SOAP) | `getVersionInfo`, `getLicenseInfo` | `mgmt.platform.version`, `mgmt.platform.license` |
| `ServerManagerService` (SOAP) | `getServerVersion`, `getServerDisplayVersion`, `listRemoteServerDescriptors` | `mgmt.platform.server_info` |
| `PlatformConfigurationManagerService` (SOAP) | `getGatewayConfiguration`, `getVersionGroups` | `mgmt.platform.gateway_config` |
| `PlatformContainer` (REST) | Container-level status | `mgmt.platform.container_status` |
| `PlatformRuntime` (REST) | Runtime metrics | `mgmt.platform.runtime_status` |

---

### Category 2 — Job Management (`mgmt.job`)

**Purpose**: Submit, monitor, pause, resume, and cancel batch jobs. List job history.
**Priority**: P1 — essential for agents orchestrating data processing workflows.

| SOAP Service | Key Operations | Proposed Action IDs |
|---|---|---|
| `JobManagerService` (SOAP) | `submitJob`, `getJob`, `listJobs`, `pauseJob`, `resumeJob`, `cancelJob`, `getJobsByPage`, `getExecutionState`, `removeJob` | `mgmt.job.submit`, `mgmt.job.get`, `mgmt.job.list`, `mgmt.job.cancel`, `mgmt.job.pause`, `mgmt.job.resume` |

---

### Category 3 — Dataflow Management (`mgmt.dataflow`)

**Purpose**: List, inspect, export/import, expose/unexpose, and validate dataflow definitions.
**Priority**: P2 — useful for agents that deploy or inspect pipeline definitions.

| SOAP/REST Service | Key Operations | Proposed Action IDs |
|---|---|---|
| `DataflowManagerService` (SOAP) | `listDataflowDescriptors`, `get`, `getDescriptor`, `addDataflow`, `deleteDataflow`, `exportDataflow`, `importDataflow`, `exposeDataflow`, `unExposeDataflow`, `validateDataflow`, `inspectDataflow` | `mgmt.dataflow.list`, `mgmt.dataflow.get`, `mgmt.dataflow.expose`, `mgmt.dataflow.unexpose`, `mgmt.dataflow.validate`, `mgmt.dataflow.export`, `mgmt.dataflow.import` |
| `StageManagerService` (SOAP) | `getStageDescriptors` | `mgmt.dataflow.list_stages` |
| `RESTExposureManagerService` (SOAP) | `listInputAdapters`, `listOutputAdapters` | `mgmt.dataflow.list_adapters` |
| `Dataflow_StagesRuntime` (REST) | Stage runtime status | `mgmt.dataflow.stage_runtime` |

---

### Category 4 — Process Flow Management (`mgmt.processflow`)

**Purpose**: Start, stop, monitor, and export/import process flows (scheduled/event-driven pipelines).
**Priority**: P2 — complements dataflow management for automated pipeline orchestration.

| SOAP Service | Key Operations | Proposed Action IDs |
|---|---|---|
| `ProcessFlowManagerService` (SOAP) | `startProcessFlow`, `stopProcessFlow`, `listAllDescriptors`, `getExecutionState`, `listProcessFlowStatus`, `getProcessFlowStatus`, `exportProcessFlow`, `importProcessFlow`, `exposeProcessFlow`, `unExposeProcessFlow` | `mgmt.processflow.list`, `mgmt.processflow.start`, `mgmt.processflow.stop`, `mgmt.processflow.status`, `mgmt.processflow.export`, `mgmt.processflow.import` |

---

### Category 5 — Data Sources & File I/O (`mgmt.datasource`)

**Purpose**: Manage database connections, file server connections, and inspect available data sources.
**Priority**: P2 — agents need to discover available connections before configuring dataflows.

| SOAP/REST Service | Key Operations | Proposed Action IDs |
|---|---|---|
| `DataSourceManagerService` (SOAP) | `getConnections`, `getConnectionNames`, `testConnection`, `createConnection`, `updateConnection`, `deleteConnection`, `getConnectionByName`, `findDataSourceItems` | `mgmt.datasource.list`, `mgmt.datasource.get`, `mgmt.datasource.test`, `mgmt.datasource.create`, `mgmt.datasource.delete` |
| `FileServerManagerService` (SOAP) | `listFileServerConnections`, `findDirectoryItems`, `getDefaultFileServerConnection` | `mgmt.datasource.list_file_servers`, `mgmt.datasource.browse_files` |
| `DataServerManagerService` (SOAP) | `getFieldSeparators`, `getTextQualifiers`, `getRecordSeparators` | `mgmt.datasource.list_separators` |
| `LocalSystemManagerService` (SOAP) | `getLocalSystemRootDirectories` | `mgmt.datasource.list_local_dirs` |
| `FileIOConfiguration` (REST) | File I/O settings | `mgmt.datasource.fileio_config` |
| `fileConnectorConfiguration` (REST) | File connector settings | `mgmt.datasource.file_connector_config` |

---

### Category 6 — Geocoding Configuration (`mgmt.geocode_config`)

**Purpose**: Inspect configured geocoding dictionaries, countries, and capabilities. Read-only.
**Priority**: P1 — directly complements the existing `geo.*` actions in the catalog.

| SOAP/REST Service | Key Operations | Proposed Action IDs |
|---|---|---|
| `GlobalGeocodeManager` (SOAP) | `getConfiguredDictionaries`, `getCountries`, `getAllCountries`, `getCapabilities`, `getDictionaryInfo` | `mgmt.geocode_config.dictionaries`, `mgmt.geocode_config.countries`, `mgmt.geocode_config.capabilities` |
| `ConfiguredCountriesService` (SOAP) | `getCounfiguredCountryList` | (merged into `mgmt.geocode_config.countries`) |
| `TypeAheadDictionaryManagerService` (SOAP) | `getAllDBNames` | `mgmt.geocode_config.typeahead_dbs` |
| `GlobalGeocodeConfiguration` (REST) | Full geocode config | `mgmt.geocode_config.full_config` |
| `GlobalAddressValidationCoderConfiguration` (REST) | GAV coder config | `mgmt.geocode_config.gav_config` |

---

### Category 7 — Matching & Data Quality (`mgmt.matching`)

**Purpose**: Inspect and manage match rules, best-of-breed rules, and library tables for data quality.
**Priority**: P3 — useful for agents auditing or deploying matching configurations.

| SOAP/REST Service | Key Operations | Proposed Action IDs |
|---|---|---|
| `MatchRuleConfigurationManagerService` (SOAP) | `listMatchRules`, `listMatchRuleNames`, `getRuleByName`, `createMatchRule`, `updateMatchRule`, `deleteMatchRule` | `mgmt.matching.list_rules`, `mgmt.matching.get_rule`, `mgmt.matching.create_rule`, `mgmt.matching.delete_rule` |
| `BestOfBreedRulesRepositorySoapService` (SOAP) | `getBobRules`, `listBobRuleNames`, `getBobRule`, `createBobRule`, `updateBobRule`, `deleteBobRule` | `mgmt.matching.list_bob_rules`, `mgmt.matching.get_bob_rule` |
| `LibraryConfigurationManagerService` (SOAP) | `listUserDefinedTables`, `getTableNames`, `createTable`, `deleteTable`, `addEntry`, `updateEntry`, `removeEntry` | `mgmt.matching.list_libraries`, `mgmt.matching.get_library` |
| `MatcherEvaluationRuntimeService` (SOAP) | `evaluate` | `mgmt.matching.evaluate` |
| `CDQConfiguration` (REST) | CDQ config | `mgmt.matching.cdq_config` |
| `CDQRuntime` (REST) | CDQ runtime | `mgmt.matching.cdq_runtime` |

---

### Category 8 — Platform Administration (`mgmt.admin`)

**Purpose**: Licence info, versioning, folder management, access control checks, and notifications.
**Priority**: P3 — operational/administrative tasks for platform managers.

| SOAP Service | Key Operations | Proposed Action IDs |
|---|---|---|
| `LicenseManagerService` (SOAP) | `getLicense`, `exportLicense` | `mgmt.admin.license` |
| `VersioningManagerService` (SOAP) | `getVersionHistory`, `getVersion`, `removeVersion`, `commitDataflow`, `commitProcessFlow` | `mgmt.admin.version_history`, `mgmt.admin.commit` |
| `FolderManagerService` (SOAP) | `getRootFolders`, `addFolder`, `deleteFolder`, `renameFolder`, `moveFolder` | `mgmt.admin.list_folders`, `mgmt.admin.manage_folder` |
| `AclManagerService` (SOAP) | `hasPermission`, `hasDefaultOrOverridePermission` | `mgmt.admin.check_permission` |
| `NotificationManagerService` (SOAP) | `isEnabled`, `getTransport` | `mgmt.admin.notification_status` |
| `ReportManagerService` (SOAP) | `listAllReportTemplateDescriptors`, `getSystemReportConfiguration` | `mgmt.admin.list_reports` |

---

### Out of Scope for This Feature (deferred)

These services are low-value for agent use cases or require significant SOAP envelope complexity:

| Service | Reason Deferred |
|---|---|
| `ConversionManagerService` | 36 type-conversion utility methods — better handled client-side |
| `OpenParserConfigurationManagerService` / `OpenParserRuntimeManagerService` | Grammar validation — niche, complex SOAP payloads |
| `AdvTransformerConfigurationManagerService` | Internal matching config — low agent demand |
| `GemDatasetManager` | GEM-specific, limited general use |
| `TransliteratorService` | List-only, minimal value |
| `SortConfigurationManagerService` | Read-only system config bounds |
| `TypeManagerService` | Low-level type introspection |
| `IndexMetadataConfigurationManagerService` | Niche index metadata config |
| `LibraryDataInstallerService` | Data install — risky write operation |
| `CandidateFinderPreviewService` | Preview-only, needs full context |
| `ProfilerConfiguration` (REST) | Profiler config — niche |
| `metadatainsightsConfiguration` (REST) | Metadata insights — deferred |
| `ExternalWebServicesConfiguration` (REST) | External WS config — deferred |

---

## Transport Strategy

All manager services use SOAP (CXF). Rather than building a generic SOAP client, the connector will
use a **thin SOAP envelope builder** per action, keeping the approach consistent with the existing
REST-based action mapping model.

### New mapping fields

The existing `ActionMapping` dataclass will be extended with:

```
operation: "soap"          # new operation type alongside "rest", "graphql", "mock"
soap_action: str           # SOAPAction header value (from WSDL)
soap_body_builder: str     # named builder function (e.g. "job_submit_envelope")
response_xpath: str        # dot-notation path to unwrap from SOAP response XML
```

### SOAP transport approach

1. Build a minimal SOAP 1.1 envelope from the action's input arguments using a named builder
2. POST to `{base_url}/managers/{ServiceName}` with headers:
   - `Content-Type: text/xml; charset=utf-8`
   - `SOAPAction: "{namespace}{operation}"`
   - `Authorization: Bearer {token}` (reuses existing session manager)
3. Parse XML response → extract result via `response_xpath`
4. Return as dict (same shape contract as REST actions)

### REST managers

The REST manager endpoints (`/managers/PlatformContainer`, `/managers/GlobalGeocodeConfiguration`, etc.)
use the existing `rest` operation type with Bearer token — no new transport code needed.

---

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Discover Platform State Before Running Actions (Priority: P1)

An agent wants to confirm Spectrum is healthy and knows what geocoding dictionaries are configured
before executing `geo.geocode`.

**Acceptance Scenarios**:

1. **Given** the connector is running, **When** `spectrum_actions_search` is called with
   `goal: "what version is spectrum"`, **Then** `mgmt.platform.version` appears in top results.
2. **Given** `mgmt.platform.version` is executed, **Then** the result contains server version,
   build number, and edition — sourced live from `ManagementAPIService.getVersionInfo`.
3. **Given** `mgmt.geocode_config.dictionaries` is executed, **Then** the result lists all
   configured geocoding dictionaries with their country coverage and status.

---

### User Story 2 — Submit and Monitor a Batch Job (Priority: P1)

An agent orchestrates a data processing job: submit it, poll for completion, retrieve the final status.

**Acceptance Scenarios**:

1. **Given** a valid dataflow name, **When** `mgmt.job.submit` is called with `dataflowName`,
   **Then** the response contains a `jobId` that can be used for subsequent status calls.
2. **Given** a `jobId`, **When** `mgmt.job.get` is called, **Then** the response includes
   `executionState` (RUNNING, SUCCEEDED, FAILED, CANCELLED), `startTime`, and record counts.
3. **Given** a running job, **When** `mgmt.job.cancel` is called with its `jobId`,
   **Then** the job transitions to CANCELLED state and the response confirms cancellation.
4. **Given** `mgmt.job.list` is called with optional filters, **Then** the response returns
   paginated job history with execution states.

---

### User Story 3 — Inspect and Deploy a Dataflow (Priority: P2)

An agent lists available dataflows, validates a definition, then exposes it as a service.

**Acceptance Scenarios**:

1. **When** `mgmt.dataflow.list` is called, **Then** the response lists all dataflow descriptors
   with name, version, and exposure status.
2. **Given** a dataflow name, **When** `mgmt.dataflow.get` is called, **Then** the full dataflow
   descriptor including stage configuration is returned.
3. **When** `mgmt.dataflow.expose` is called with a dataflow name, **Then** the dataflow becomes
   accessible as a REST service endpoint and the response confirms the exposure URL.
4. **When** `mgmt.dataflow.validate` is called with a dataflow definition, **Then** the response
   returns a list of validation errors (empty list = valid).

---

### User Story 4 — Discover and Test Data Source Connections (Priority: P2)

An agent lists all database connections and tests connectivity before configuring a new dataflow.

**Acceptance Scenarios**:

1. **When** `mgmt.datasource.list` is called, **Then** all configured connections are returned
   with name, type (JDBC, file, etc.), and connection status.
2. **Given** a connection name, **When** `mgmt.datasource.test` is called, **Then** the response
   indicates whether the connection is reachable (`success: true/false`, with error message on failure).
3. **When** `mgmt.datasource.browse_files` is called with a path, **Then** the directory listing
   is returned including file names, sizes, and types.

---

### User Story 5 — Management Actions are Discoverable via Search (Priority: P1)

All new `mgmt.*` actions are discoverable through the existing `spectrum_actions_search` tool
without any changes to the tool interface.

**Acceptance Scenarios**:

1. **When** `spectrum_actions_search` is called with `goal: "submit a batch job"`,
   **Then** `mgmt.job.submit` appears in top 3 results.
2. **When** `spectrum_actions_search` is called with `goal: "list configured geocoding dictionaries"`,
   **Then** `mgmt.geocode_config.dictionaries` appears in top 3 results.
3. **When** `spectrum_actions_search` is called with `domain_hint: "management"`,
   **Then** all results are `mgmt.*` actions and non-management actions are ranked lower.

---

## Functional Requirements

### FR-001 — New `management` domain in Action Catalog
- All new actions use domain `"management"` (or sub-prefixed `"mgmt.*"` action IDs)
- `actions.seed.json` receives a new section with all Priority P1 + P2 actions defined
- Each action has `inputs_schema`, at least 1 example, and `notes` documenting the SOAP service/method

### FR-002 — New `"soap"` operation type in `ActionMapping`
- `ActionMapping` gains `operation: "soap"` as a valid value
- New fields: `soap_action: str | None`, `soap_body_builder: str | None`, `response_xpath: str | None`
- `SpectrumHttpClient` gains `_call_soap()` that:
  - Builds SOAP 1.1 envelope via named builder
  - POSTs to `/managers/{service}` with `Content-Type: text/xml` and Bearer token
  - Parses XML response via `response_xpath`
  - Raises `UpstreamError(UPSTREAM_ERROR)` on SOAP faults

### FR-003 — SOAP envelope builders (one per SOAP action group)
- Each action group gets a named builder function in a new `connector/services/soap_builders.py`
- Builders accept a flat `dict[str, Any]` and return a SOAP envelope string
- SOAP response parser extracts the result element and converts it to `dict[str, Any]`

### FR-004 — REST manager actions reuse existing `rest` operation type
- `mgmt.platform.container_status`, `mgmt.geocode_config.full_config`, etc. use `operation: "rest"`
- Bearer token injection already handled by the session manager (Feature 002)
- No new transport code required for REST manager actions

### FR-005 — Policy domain `"management"` added to default policy context
- The POC policy stub in `server.py` adds `"management"` to `allowed_packs`
- All `mgmt.*` actions are entitled by default in the POC

### FR-006 — `mgmt.*` actions are fully searchable
- All new action keywords include domain-relevant terms so lexical scorer ranks them correctly
- `domain_hint: "management"` boosts all `mgmt.*` actions above other domains

### FR-007 — Structured error for SOAP faults
- SOAP faults are returned as `UpstreamError` with `code: UPSTREAM_ERROR`
- Fault string and detail are included in `details` dict

---

## Success Criteria

1. At least **20 new management actions** added to the catalog across all 8 categories
2. `spectrum_actions_search` with `goal: "submit a batch job"` returns `mgmt.job.submit` in top 3
3. `mgmt.platform.version` executes successfully against live Spectrum and returns version info
4. `mgmt.job.list` returns real job history from live Spectrum
5. `mgmt.geocode_config.dictionaries` returns the configured geocoding database list
6. `mgmt.datasource.list` returns all configured data source connections
7. All existing unit and integration tests continue to pass (no regressions)
8. New unit tests cover SOAP envelope builders and XML response parsing

---

## Key Entities

| Entity | Description |
|--------|-------------|
| `mgmt.platform.*` | 5 actions — platform version, licence, server info, gateway config, runtime status |
| `mgmt.job.*` | 6 actions — submit, get, list, cancel, pause, resume |
| `mgmt.dataflow.*` | 9 actions — list, get, expose, unexpose, validate, export, import, list_stages, list_adapters |
| `mgmt.processflow.*` | 6 actions — list, start, stop, status, export, import |
| `mgmt.datasource.*` | 7 actions — list, get, test, create, delete, list_file_servers, browse_files |
| `mgmt.geocode_config.*` | 5 actions — dictionaries, countries, capabilities, typeahead_dbs, full_config |
| `mgmt.matching.*` | 6 actions — list_rules, get_rule, create_rule, evaluate, cdq_config, cdq_runtime |
| `mgmt.admin.*` | 6 actions — license, version_history, commit, list_folders, check_permission, list_reports |
| `ActionMapping.operation = "soap"` | New transport type for SOAP manager services |
| `soap_builders.py` | New service — named envelope builder functions for each SOAP action group |

---

## Assumptions

1. All manager SOAP services accept `Authorization: Bearer {token}` in the HTTP header — the same
   session token obtained via Feature 002 is reused (confirmed: token endpoint is on same host/port).
2. SOAP responses are standard CXF XML — no WS-Security envelope signing required.
3. The `DataflowManagerService.exposeDataflow` / `submitJob` write operations are safe to include
   in the POC catalog with appropriate `notes` warnings about side effects.
4. Manager endpoints are on the same `SPECTRUM_BASE_URL` (port 18080) as the REST services.
5. The POC covers P1 categories (platform, job, geocode_config) end-to-end; P2 and P3 categories
   (dataflow, processflow, datasource, matching, admin) are defined in the catalog but may use
   mock operation type until SOAP builders are fully implemented.

---

## Dependencies

| Dependency | Description |
|------------|-------------|
| Feature 001 — MCP Connector | Base catalog, 3-tool surface, `ActionMapping`, `SpectrumHttpClient` |
| Feature 002 — Session Auth | Bearer token reused for all SOAP and REST manager calls |
| `httpx` (already installed) | SOAP POST uses same httpx client as REST |
| `xmltodict` or `xml.etree.ElementTree` (stdlib) | SOAP XML response parsing |

