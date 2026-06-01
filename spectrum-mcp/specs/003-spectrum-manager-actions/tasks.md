# Tasks: Spectrum Manager Actions (Feature 003)

**Feature**: 003 — Spectrum Manager Actions
**Total tasks**: 75
**Total new catalog entries**: 50 actions across 8 categories
**Depends on**: Features 001 + 002 complete

---

## Phase 1 — Setup: SOAP Transport Infrastructure
> Must complete before ANY catalog entries can be executed. Unblocks all 8 phases.

- [X] T001 Add `"soap"` to `_VALID_OPERATIONS` and extend `ActionMapping` with `soap_action: str | None`, `soap_operation: str | None`, `soap_namespace: str | None`, `response_xpath: str | None` fields in `connector/models/action_entry.py`
- [X] T002 Update `_parse_entry()` in `connector/services/catalog_loader.py` to read `soap_action`, `soap_operation`, `soap_namespace`, `response_xpath` from JSON mapping dict into `ActionMapping`
- [X] T003 Create `connector/services/soap_client.py` — `SpectrumSoapClient` class with `async call(mapping, arguments, token) -> dict`: builds SOAP 1.1 envelope from `soap_namespace` + `soap_operation` + flat `arguments` dict, POSTs to path with `Content-Type: text/xml` + `Authorization: Bearer {token}`, parses XML response via `xml.etree.ElementTree` (stdlib), extracts result via `response_xpath` dot-notation, raises `UpstreamError(UPSTREAM_ERROR)` on SOAP faults
- [X] T004 [P] Add `_call_soap()` dispatch branch to `connector/services/http_client.py` — delegates to `SpectrumSoapClient`, passes session manager token, handles 401 retry consistent with existing REST retry logic
- [X] T005 [P] Add unit tests for `SpectrumSoapClient` in `tests/unit/test_soap_client.py` — cover: envelope building with args, envelope building with no args, XML response parsing, `response_xpath` dot-notation extraction, SOAP fault → `UpstreamError`, 401 retry

---

## Phase 2 — Foundational: Verify SOAP Transport Against Live Spectrum
> Smoke-test the SOAP infrastructure before adding all 50 entries.

- [X] T006 Manually verify SOAP transport works against `ManagementAPIService.getVersionInfo` by running `connector/services/soap_client.py` directly with `.env` credentials — confirm XML response is received and parsed to dict before proceeding to catalog entry phases

---

## Phase 3 — Category 1: Platform Info & Health (`mgmt.platform`) ✦ P1
> Goal: Agent can ask "what version is Spectrum?" and get a live answer.
> Independent test: `spectrum_actions_search` with `goal: "spectrum server version"` returns `mgmt.platform.version` in top 3; execute returns real version string.

- [X] T007 [P] [US1] Add `mgmt.platform.version` to `connector/catalog/actions.seed.json` — SOAP `ManagementAPIService.getVersionInfo`, namespace `http://api.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: version platform server build edition spectrum management info
- [X] T008 [P] [US1] Add `mgmt.platform.license` to `connector/catalog/actions.seed.json` — SOAP `ManagementAPIService.getLicenseInfo`, namespace `http://api.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: license licence expiry modules entitlement management platform
- [X] T009 [P] [US1] Add `mgmt.platform.server_info` to `connector/catalog/actions.seed.json` — SOAP `ServerManagerService.getServerVersion`, namespace `http://cluster.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: server cluster remote nodes management infrastructure
- [X] T010 [P] [US1] Add `mgmt.platform.gateway_config` to `connector/catalog/actions.seed.json` — SOAP `PlatformConfigurationManagerService.getGatewayConfiguration`, namespace `http://managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: gateway configuration proxy management platform config
- [X] T011 [US1] Add `mgmt.platform.runtime_status` to `connector/catalog/actions.seed.json` — REST `GET /managers/PlatformRuntime`, no inputs, no `response_key`, keywords: runtime health status platform metrics management

---

## Phase 4 — Category 2: Geocoding Configuration (`mgmt.geocode_config`) ✦ P1
> Goal: Agent can check what geocoding dictionaries are installed before running `geo.geocode`.
> Independent test: `mgmt.geocode_config.dictionaries` returns list of installed dicts; `mgmt.geocode_config.capabilities` returns precision levels available.

- [X] T012 [P] [US2] Add `mgmt.geocode_config.dictionaries` to `connector/catalog/actions.seed.json` — SOAP `GlobalGeocodeManager.getConfiguredDictionaries`, namespace `http://soap.config.geocoding.spectrum.pb.com/`, no inputs, `response_xpath: "return"`, keywords: geocode dictionaries databases installed countries geocoding config
- [X] T013 [P] [US2] Add `mgmt.geocode_config.countries` to `connector/catalog/actions.seed.json` — SOAP `GlobalGeocodeManager.getCountries`, namespace `http://soap.config.geocoding.spectrum.pb.com/`, no inputs, `response_xpath: "return"`, keywords: countries geocoding configured coverage supported global
- [X] T014 [P] [US2] Add `mgmt.geocode_config.capabilities` to `connector/catalog/actions.seed.json` — SOAP `GlobalGeocodeManager.getCapabilities`, namespace `http://soap.config.geocoding.spectrum.pb.com/`, no inputs, `response_xpath: "return"`, keywords: capabilities geocoding precision rooftop installed licensed
- [X] T015 [P] [US2] Add `mgmt.geocode_config.typeahead_dbs` to `connector/catalog/actions.seed.json` — SOAP `TypeAheadDictionaryManagerService.getAllDBNames`, namespace `http://ws.managers.gav.spectrum.pb.com/`, no inputs, `response_xpath: "return"`, keywords: typeahead autocomplete address databases dictionaries
- [X] T016 [US2] Add `mgmt.geocode_config.full_config` to `connector/catalog/actions.seed.json` — REST `GET /managers/GlobalGeocodeConfiguration`, no inputs, no `response_key`, keywords: geocode configuration settings full complete management

---

## Phase 5 — Category 3: Job Management (`mgmt.job`) ✦ P1
> Goal: Agent can submit a batch job, poll its status, and cancel it if needed.
> Independent test: `mgmt.job.list` returns real job history; `mgmt.job.submit` with a valid dataflow name returns a `jobId`.

- [X] T017 [P] [US3] Add `mgmt.job.list` to `connector/catalog/actions.seed.json` — SOAP `JobManagerService.listJobs`, namespace `http://job.managers.dcg.g1.com/`, inputs: `pageSize` (integer, default 20), `pageNumber` (integer, default 0), `response_xpath: "return"`, keywords: job list history batch jobs status management
- [X] T018 [P] [US3] Add `mgmt.job.get` to `connector/catalog/actions.seed.json` — SOAP `JobManagerService.getJob`, namespace `http://job.managers.dcg.g1.com/`, required input: `jobId` (string), `response_xpath: "return"`, keywords: job status execution state details management
- [X] T019 [US3] Add `mgmt.job.submit` to `connector/catalog/actions.seed.json` — SOAP `JobManagerService.submitJob`, namespace `http://job.managers.dcg.g1.com/`, required input: `dataflowName` (string), optional: `description` (string), `response_xpath: "return"`, notes: "⚠️ Write operation — submits a live batch job", keywords: job submit run execute batch dataflow start management
- [X] T020 [P] [US3] Add `mgmt.job.cancel` to `connector/catalog/actions.seed.json` — SOAP `JobManagerService.cancelJob`, namespace `http://job.managers.dcg.g1.com/`, required input: `jobId` (string), `response_xpath: "return"`, notes: "⚠️ Write operation — cancels a running or queued job", keywords: job cancel stop abort management
- [X] T021 [P] [US3] Add `mgmt.job.pause` to `connector/catalog/actions.seed.json` — SOAP `JobManagerService.pauseJob`, namespace `http://job.managers.dcg.g1.com/`, required input: `jobId` (string), `response_xpath: "return"`, notes: "⚠️ Write operation", keywords: job pause suspend management
- [X] T022 [P] [US3] Add `mgmt.job.resume` to `connector/catalog/actions.seed.json` — SOAP `JobManagerService.resumeJob`, namespace `http://job.managers.dcg.g1.com/`, required input: `jobId` (string), `response_xpath: "return"`, notes: "⚠️ Write operation", keywords: job resume continue restart management

---

## Phase 6 — Category 4: Dataflow Management (`mgmt.dataflow`) ✦ P2
> Goal: Agent can list all dataflows, inspect a definition, validate it, and expose/unexpose it as a service.
> Independent test: `mgmt.dataflow.list` returns all dataflow descriptors with exposure status; `mgmt.dataflow.validate` with a known dataflow returns empty errors list.

- [X] T023 [P] [US4] Add `mgmt.dataflow.list` to `connector/catalog/actions.seed.json` — SOAP `DataflowManagerService.listDataflowDescriptors`, namespace `http://dataflow.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: dataflow list pipeline definitions catalog management
- [X] T024 [P] [US4] Add `mgmt.dataflow.get` to `connector/catalog/actions.seed.json` — SOAP `DataflowManagerService.getDescriptor`, namespace `http://dataflow.managers.dcg.g1.com/`, required input: `dataflowName` (string), `response_xpath: "return"`, keywords: dataflow get descriptor definition details management
- [X] T025 [P] [US4] Add `mgmt.dataflow.validate` to `connector/catalog/actions.seed.json` — SOAP `DataflowManagerService.validateDataflow`, namespace `http://dataflow.managers.dcg.g1.com/`, required input: `dataflowName` (string), `response_xpath: "return"`, keywords: dataflow validate check errors definition management
- [X] T026 [US4] Add `mgmt.dataflow.expose` to `connector/catalog/actions.seed.json` — SOAP `DataflowManagerService.exposeDataflow`, namespace `http://dataflow.managers.dcg.g1.com/`, required input: `dataflowName` (string), `response_xpath: "return"`, notes: "⚠️ Write operation — exposes dataflow as a live REST endpoint", keywords: dataflow expose publish service REST endpoint management
- [X] T027 [US4] Add `mgmt.dataflow.unexpose` to `connector/catalog/actions.seed.json` — SOAP `DataflowManagerService.unExposeDataflow`, namespace `http://dataflow.managers.dcg.g1.com/`, required input: `dataflowName` (string), `response_xpath: "return"`, notes: "⚠️ Write operation — removes dataflow REST exposure", keywords: dataflow unexpose unpublish remove service management
- [X] T028 [P] [US4] Add `mgmt.dataflow.export` to `connector/catalog/actions.seed.json` — SOAP `DataflowManagerService.exportDataflow`, namespace `http://dataflow.managers.dcg.g1.com/`, required input: `dataflowName` (string), `response_xpath: "return"`, keywords: dataflow export download xml definition backup management
- [X] T029 [US4] Add `mgmt.dataflow.import` to `connector/catalog/actions.seed.json` — SOAP `DataflowManagerService.importDataflow`, namespace `http://dataflow.managers.dcg.g1.com/`, required input: `dataflowXml` (string, minLength 1), `response_xpath: "return"`, notes: "⚠️ Write operation — imports a dataflow XML definition", keywords: dataflow import upload xml definition deploy management
- [X] T030 [P] [US4] Add `mgmt.dataflow.list_stages` to `connector/catalog/actions.seed.json` — SOAP `StageManagerService.getStageDescriptors`, namespace `http://stage.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: stages types components processing dataflow management
- [X] T031 [P] [US4] Add `mgmt.dataflow.list_adapters` to `connector/catalog/actions.seed.json` — SOAP `RESTExposureManagerService.listInputAdapters`, namespace `http://rest.webservice.dataflow.ws.core.runtime.server.platform.spectrum.pb.com/`, no inputs, `response_xpath: "return"`, keywords: adapters input output REST connectors management

---

## Phase 7 — Category 5: Process Flow Management (`mgmt.processflow`) ✦ P2
> Goal: Agent can list, start, stop, and check status of scheduled process flows.
> Independent test: `mgmt.processflow.list` returns all process flow descriptors; `mgmt.processflow.status` with a known name returns its execution state.

- [X] T032 [P] [US5] Add `mgmt.processflow.list` to `connector/catalog/actions.seed.json` — SOAP `ProcessFlowManagerService.listAllDescriptors`, namespace `http://processflow.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: processflow list scheduled pipeline management
- [X] T033 [P] [US5] Add `mgmt.processflow.status` to `connector/catalog/actions.seed.json` — SOAP `ProcessFlowManagerService.getProcessFlowStatus`, namespace `http://processflow.managers.dcg.g1.com/`, required input: `processFlowName` (string), `response_xpath: "return"`, keywords: processflow status state execution management
- [X] T034 [US5] Add `mgmt.processflow.start` to `connector/catalog/actions.seed.json` — SOAP `ProcessFlowManagerService.startProcessFlow`, namespace `http://processflow.managers.dcg.g1.com/`, required input: `processFlowName` (string), `response_xpath: "return"`, notes: "⚠️ Write operation — starts a process flow", keywords: processflow start run trigger scheduled management
- [X] T035 [US5] Add `mgmt.processflow.stop` to `connector/catalog/actions.seed.json` — SOAP `ProcessFlowManagerService.stopProcessFlow`, namespace `http://processflow.managers.dcg.g1.com/`, required input: `processFlowName` (string), `response_xpath: "return"`, notes: "⚠️ Write operation — stops a running process flow", keywords: processflow stop halt cancel management
- [X] T036 [P] [US5] Add `mgmt.processflow.export` to `connector/catalog/actions.seed.json` — SOAP `ProcessFlowManagerService.exportProcessFlow`, namespace `http://processflow.managers.dcg.g1.com/`, required input: `processFlowName` (string), `response_xpath: "return"`, keywords: processflow export xml definition backup management
- [X] T037 [US5] Add `mgmt.processflow.import` to `connector/catalog/actions.seed.json` — SOAP `ProcessFlowManagerService.importProcessFlow`, namespace `http://processflow.managers.dcg.g1.com/`, required input: `processFlowXml` (string, minLength 1), `response_xpath: "return"`, notes: "⚠️ Write operation — imports a process flow XML definition", keywords: processflow import xml definition deploy management

---

## Phase 8 — Category 6: Data Sources & File I/O (`mgmt.datasource`) ✦ P2
> Goal: Agent can list all database/file connections and test connectivity before submitting a job.
> Independent test: `mgmt.datasource.list` returns all configured connections; `mgmt.datasource.test` with a known connection name returns `success: true`.

- [X] T038 [P] [US6] Add `mgmt.datasource.list` to `connector/catalog/actions.seed.json` — SOAP `DataSourceManagerService.getConnections`, namespace `http://datasource.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: datasource connection database list connections management
- [X] T039 [P] [US6] Add `mgmt.datasource.get` to `connector/catalog/actions.seed.json` — SOAP `DataSourceManagerService.getConnectionByName`, namespace `http://datasource.managers.dcg.g1.com/`, required input: `connectionName` (string), `response_xpath: "return"`, keywords: datasource connection details database management
- [X] T040 [P] [US6] Add `mgmt.datasource.test` to `connector/catalog/actions.seed.json` — SOAP `DataSourceManagerService.testConnection`, namespace `http://datasource.managers.dcg.g1.com/`, required input: `connectionName` (string), `response_xpath: "return"`, keywords: datasource test connectivity ping connection management
- [X] T041 [US6] Add `mgmt.datasource.create` to `connector/catalog/actions.seed.json` — SOAP `DataSourceManagerService.createConnection`, namespace `http://datasource.managers.dcg.g1.com/`, required inputs: `connectionName` (string), `driverName` (string), `url` (string), optional: `username` (string), `response_xpath: "return"`, notes: "⚠️ Write operation — creates a new database connection", keywords: datasource create connection database new management
- [X] T042 [US6] Add `mgmt.datasource.delete` to `connector/catalog/actions.seed.json` — SOAP `DataSourceManagerService.deleteConnection`, namespace `http://datasource.managers.dcg.g1.com/`, required input: `connectionName` (string), `response_xpath: "return"`, notes: "⚠️ Write operation — permanently deletes a connection", keywords: datasource delete remove connection management
- [X] T043 [P] [US6] Add `mgmt.datasource.list_file_servers` to `connector/catalog/actions.seed.json` — SOAP `FileServerManagerService.listFileServerConnections`, namespace `http://fileserver.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: file server connections fileserver list management
- [X] T044 [P] [US6] Add `mgmt.datasource.browse_files` to `connector/catalog/actions.seed.json` — SOAP `FileServerManagerService.findDirectoryItems`, namespace `http://fileserver.managers.dcg.g1.com/`, required input: `path` (string), optional: `connectionName` (string), `response_xpath: "return"`, keywords: files browse directory listing path management

---

## Phase 9 — Category 7: Matching & Data Quality (`mgmt.matching`) ✦ P3
> Goal: Agent can list match rules and evaluate match score between two records.
> Independent test: `mgmt.matching.list_rules` returns all rule names; `mgmt.matching.evaluate` with two sample records returns a match score.

- [X] T045 [P] [US7] Add `mgmt.matching.list_rules` to `connector/catalog/actions.seed.json` — SOAP `MatchRuleConfigurationManagerService.listMatchRuleNames`, namespace `http://configuration.matchrule.matcher.datasight.component.g1.com/`, no inputs, `response_xpath: "return"`, keywords: match rules matching list configuration dedup management
- [X] T046 [P] [US7] Add `mgmt.matching.get_rule` to `connector/catalog/actions.seed.json` — SOAP `MatchRuleConfigurationManagerService.getRuleByName`, namespace `http://configuration.matchrule.matcher.datasight.component.g1.com/`, required input: `ruleName` (string), `response_xpath: "return"`, keywords: match rule definition configuration management
- [X] T047 [P] [US7] Add `mgmt.matching.list_bob_rules` to `connector/catalog/actions.seed.json` — SOAP `BestOfBreedRulesRepositorySoapService.listBobRuleNames`, namespace `http://ws.rulesRepository.BestOfBreed.datasight.component.g1.com/`, no inputs, `response_xpath: "return"`, keywords: best of breed bob rules matching list management
- [X] T048 [P] [US7] Add `mgmt.matching.get_bob_rule` to `connector/catalog/actions.seed.json` — SOAP `BestOfBreedRulesRepositorySoapService.getBobRule`, namespace `http://ws.rulesRepository.BestOfBreed.datasight.component.g1.com/`, required input: `ruleName` (string), `response_xpath: "return"`, keywords: best of breed bob rule definition management
- [X] T049 [P] [US7] Add `mgmt.matching.list_libraries` to `connector/catalog/actions.seed.json` — SOAP `LibraryConfigurationManagerService.getTableNames`, namespace `http://configuration.library.matching.spectrum.pb.com/`, no inputs, `response_xpath: "return"`, keywords: library tables matching list management
- [X] T050 [US7] Add `mgmt.matching.evaluate` to `connector/catalog/actions.seed.json` — SOAP `MatcherEvaluationRuntimeService.evaluate`, namespace `http://matcher.datasight.component.g1.com/`, required inputs: `ruleName` (string), `record1` (object), `record2` (object), `response_xpath: "return"`, keywords: match evaluate score compare records dedup similarity

---

## Phase 10 — Category 8: Platform Administration (`mgmt.admin`) ✦ P3
> Goal: Agent can inspect licences, folder structure, versioning history, and permissions.
> Independent test: `mgmt.admin.list_folders` returns root folders; `mgmt.admin.license` returns licence details.

- [X] T051 [P] [US8] Add `mgmt.admin.license` to `connector/catalog/actions.seed.json` — SOAP `LicenseManagerService.getLicense`, namespace `http://license.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: license licence entitlement modules expiry management admin
- [X] T052 [P] [US8] Add `mgmt.admin.version_history` to `connector/catalog/actions.seed.json` — SOAP `VersioningManagerService.getVersionHistory`, namespace `http://versioning.managers.dcg.g1.com/`, required inputs: `entityName` (string), `entityType` (string, enum: dataflow/processflow), `response_xpath: "return"`, keywords: version history versions dataflow processflow management
- [X] T053 [P] [US8] Add `mgmt.admin.list_folders` to `connector/catalog/actions.seed.json` — SOAP `FolderManagerService.getRootFolders`, namespace `http://folder.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: folders repository structure list management admin
- [X] T054 [P] [US8] Add `mgmt.admin.check_permission` to `connector/catalog/actions.seed.json` — SOAP `AclManagerService.hasPermission`, namespace `http://access.managers.dcg.g1.com/`, required inputs: `entityName` (string), `permission` (string), `response_xpath: "return"`, keywords: permission acl access control check management
- [X] T055 [P] [US8] Add `mgmt.admin.notification_status` to `connector/catalog/actions.seed.json` — SOAP `NotificationManagerService.isEnabled`, namespace `http://notification.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: notification email alert status transport management
- [X] T056 [P] [US8] Add `mgmt.admin.list_reports` to `connector/catalog/actions.seed.json` — SOAP `ReportManagerService.listAllReportTemplateDescriptors`, namespace `http://report.managers.dcg.g1.com/`, no inputs, `response_xpath: "return"`, keywords: reports templates list management admin

---

## Phase 11 — Integration Validation (per category)
> Verify each category's actions are searchable, describable, and executable end-to-end.

- [X] T057 [P] [US1] Validate Phase 3 (platform): restart MCP server, search `"spectrum server version"` → confirm `mgmt.platform.version` in top 3, execute it → confirm real version string returned from live Spectrum
- [X] T058 [P] [US2] Validate Phase 4 (geocode_config): execute `mgmt.geocode_config.dictionaries` → confirm list of installed geocoding databases returned
- [X] T059 [P] [US3] Validate Phase 5 (jobs): execute `mgmt.job.list` → confirm real job history returned from live Spectrum
- [X] T060 [P] [US4] Validate Phase 6 (dataflow): execute `mgmt.dataflow.list` → confirm list of dataflow descriptors returned
- [X] T061 [P] [US5] Validate Phase 7 (processflow): execute `mgmt.processflow.list` → confirm list of process flow descriptors returned
- [X] T062 [P] [US6] Validate Phase 8 (datasource): execute `mgmt.datasource.list` → confirm connections list; execute `mgmt.datasource.test` on first connection → confirm connectivity result
- [X] T063 [P] [US7] Validate Phase 9 (matching): execute `mgmt.matching.list_rules` → confirm rule names returned
- [X] T064 [P] [US8] Validate Phase 10 (admin): execute `mgmt.admin.list_folders` → confirm folder structure returned

---

## Phase 12 — Search Discoverability Validation
> All 50 actions must surface correctly via `spectrum_actions_search` with natural language.

- [X] T065 [P] Search `goal: "what version is spectrum"` → `mgmt.platform.version` in top 3 results
- [X] T066 [P] Search `goal: "list geocoding dictionaries"` → `mgmt.geocode_config.dictionaries` in top 3
- [X] T067 [P] Search `goal: "submit a batch job"` → `mgmt.job.submit` in top 3
- [X] T068 [P] Search `goal: "list all dataflows"` → `mgmt.dataflow.list` in top 3
- [X] T069 [P] Search `goal: "test a database connection"` → `mgmt.datasource.test` in top 3
- [X] T070 [P] Search `domain_hint: "management"` → all results are `mgmt.*` actions

---

## Phase 13 — Polish & Cross-Cutting Concerns

- [X] T071 Update `README.md` Action Catalog table to include all 50 new `mgmt.*` actions with their SOAP/REST endpoints
- [X] T072 [P] Update `specs/003-spectrum-manager-actions/spec.md` status from `Draft` to `Implemented` and add implementation notes per category
- [X] T073 [P] Add unit tests for `ActionMapping` SOAP field validation in `tests/unit/test_models.py` — cover: `soap` operation requires `soap_operation` + `soap_namespace`, invalid operation still raises `ValueError`
- [X] T074 [P] Add unit test for catalog loader with a SOAP action entry in `tests/unit/test_catalog_loader.py` — confirm all new fields are loaded correctly
- [X] T075 [P] Run full test suite `pytest tests/ -v` — confirm zero regressions across all unit and integration tests

---

## Dependency Graph

```
T001 → T002 → T003 → T004 → T006
                                ↓
              T007–T011 (Phase 3, P1, can run in parallel)
              T012–T016 (Phase 4, P1, can run in parallel)
              T017–T022 (Phase 5, P1, can run in parallel)
                                ↓
              T023–T031 (Phase 6, P2)
              T032–T037 (Phase 7, P2)
              T038–T044 (Phase 8, P2)
                                ↓
              T045–T050 (Phase 9, P3)
              T051–T056 (Phase 10, P3)
                                ↓
              T057–T064 (Phase 11 — Integration Validation, per category)
              T065–T070 (Phase 12 — Search Discoverability)
                                ↓
              T071–T075 (Phase 13 — Polish)
```

**All catalog entry tasks within a phase are independent of each other** — they only touch different
JSON array entries in `actions.seed.json` and can be executed in parallel.

**Critical path**: T001 → T002 → T003 → T004 → T006 → first P1 category entry → T057

---

## Summary

| Phase | Tasks | Parallelisable | Deliverable |
|-------|-------|---------------|-------------|
| 1 — SOAP Infrastructure | T001–T005 | T004, T005 | SOAP transport working, tested |
| 2 — Smoke Test | T006 | — | Live SOAP call confirmed |
| 3 — Platform Info | T007–T011 | T007–T010 | 5 platform actions searchable + executable |
| 4 — Geocode Config | T012–T016 | T012–T015 | 5 geocode config actions |
| 5 — Job Management | T017–T022 | T017–T018, T020–T022 | 6 job actions |
| 6 — Dataflow Mgmt | T023–T031 | T023–T026, T028, T030–T031 | 9 dataflow actions |
| 7 — Process Flow | T032–T037 | T032–T033, T036 | 6 process flow actions |
| 8 — Data Sources | T038–T044 | T038–T040, T043–T044 | 7 datasource actions |
| 9 — Matching | T045–T050 | T045–T049 | 6 matching actions |
| 10 — Admin | T051–T056 | T051–T056 | 6 admin actions |
| 11 — Integration | T057–T064 | T057–T064 | All categories live-verified |
| 12 — Discoverability | T065–T070 | T065–T070 | Search confirmed for all domains |
| 13 — Polish | T071–T075 | T072–T075 | Docs updated, zero regressions |

**Total: 75 tasks — 50 catalog entries + 5 infrastructure + 20 validation/polish**

