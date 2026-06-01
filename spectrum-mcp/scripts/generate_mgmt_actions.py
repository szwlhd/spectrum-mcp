#!/usr/bin/env python3
"""Generate all 50 mgmt.* catalog entries and append to actions.seed.json."""
import json, sys, os

SEED_PATH = os.path.join(os.path.dirname(__file__), "..", "connector", "catalog", "actions.seed.json")

def soap(action_id, title, desc, keywords, path, ns, op, inputs_schema=None, notes=None, required=None, response_xpath="return"):
    schema = inputs_schema or {"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":required or [],"properties":{},"additionalProperties":False}
    return {
        "action_id": action_id, "domain": "management", "title": title, "description": desc,
        "keywords": keywords,
        "inputs_schema": schema,
        "examples": [{"input": {}, "output": {"status": "ok"}}],
        "mapping": {"operation":"soap","method":"POST","path":path,"op_name":None,
            "soap_operation":op,"soap_namespace":ns,"soap_action":None,"response_xpath":response_xpath,
            "param_prefix":None,"response_key":None,"body_builder":None},
        "notes": notes
    }

def rest(action_id, title, desc, keywords, path, notes=None):
    return {
        "action_id": action_id, "domain": "management", "title": title, "description": desc,
        "keywords": keywords,
        "inputs_schema": {"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":[],"properties":{},"additionalProperties":False},
        "examples": [{"input": {}, "output": {"status": "ok"}}],
        "mapping": {"operation":"rest","method":"GET","path":path,"op_name":None,
            "param_prefix":None,"response_key":None,"body_builder":None,
            "soap_action":None,"soap_operation":None,"soap_namespace":None,"response_xpath":None},
        "notes": notes
    }

def job_id_schema():
    return {"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":["jobId"],
        "properties":{"jobId":{"type":"string","description":"Job ID returned from submit or list"}},
        "additionalProperties":False}

def name_schema(field, desc):
    return {"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":[field],
        "properties":{field:{"type":"string","description":desc}},
        "additionalProperties":False}

NS_API = "http://api.managers.dcg.g1.com/"
NS_CLUSTER = "http://cluster.managers.dcg.g1.com/"
NS_PLATFORM = "http://managers.dcg.g1.com/"
NS_JOB = "http://job.managers.dcg.g1.com/"
NS_DATAFLOW = "http://dataflow.managers.dcg.g1.com/"
NS_PROCESSFLOW = "http://processflow.managers.dcg.g1.com/"
NS_DATASOURCE = "http://datasource.managers.dcg.g1.com/"
NS_FILESERVER = "http://fileserver.managers.dcg.g1.com/"
NS_GEOCODE = "http://soap.config.geocoding.spectrum.pb.com/"
NS_GAV = "http://ws.managers.gav.spectrum.pb.com/"
NS_MATCHRULE = "http://configuration.matchrule.matcher.datasight.component.g1.com/"
NS_BOB = "http://ws.rulesRepository.BestOfBreed.datasight.component.g1.com/"
NS_LIBRARY = "http://configuration.library.matching.spectrum.pb.com/"
NS_MATCHER = "http://matcher.datasight.component.g1.com/"
NS_LICENSE = "http://license.managers.dcg.g1.com/"
NS_VERSION = "http://versioning.managers.dcg.g1.com/"
NS_FOLDER = "http://folder.managers.dcg.g1.com/"
NS_ACL = "http://access.managers.dcg.g1.com/"
NS_NOTIFICATION = "http://notification.managers.dcg.g1.com/"
NS_REPORT = "http://report.managers.dcg.g1.com/"
NS_STAGE = "http://stage.managers.dcg.g1.com/"
NS_RESTEXPOSURE = "http://rest.webservice.dataflow.ws.core.runtime.server.platform.spectrum.pb.com/"

entries = []

# Phase 3 — Platform Info (5)
entries.append(soap("mgmt.platform.version", "Get Spectrum Server Version",
    "Returns the Spectrum server version, build number, edition, and installed module versions.",
    ["version","platform","server","build","edition","spectrum","management","info"],
    "/managers/ManagementAPIService", NS_API, "getVersionInfo"))
entries.append(soap("mgmt.platform.license", "Get Spectrum License Info",
    "Returns license details including expiry date, entitled modules, and feature flags.",
    ["license","licence","expiry","modules","entitlement","management","platform"],
    "/managers/ManagementAPIService", NS_API, "getLicenseInfo"))
entries.append(soap("mgmt.platform.server_info", "Get Server Cluster Info",
    "Returns the Spectrum server version string and list of remote server descriptors in the cluster.",
    ["server","cluster","remote","nodes","management","infrastructure"],
    "/managers/ServerManagerService", NS_CLUSTER, "getServerVersion"))
entries.append(soap("mgmt.platform.gateway_config", "Get Gateway Configuration",
    "Returns the Spectrum gateway/proxy configuration including port bindings and security settings.",
    ["gateway","configuration","proxy","management","platform","config"],
    "/managers/PlatformConfigurationManagerService", NS_PLATFORM, "getGatewayConfiguration"))
entries.append(rest("mgmt.platform.runtime_status", "Get Platform Runtime Status",
    "Returns runtime health metrics for the Spectrum platform including memory, threads, and uptime.",
    ["runtime","health","status","platform","metrics","management"],
    "/managers/PlatformRuntime"))

# Phase 4 — Geocoding Config (5)
entries.append(soap("mgmt.geocode_config.dictionaries", "List Geocoding Dictionaries",
    "Returns all configured geocoding dictionaries with their country coverage and installation status.",
    ["geocode","dictionaries","databases","installed","countries","geocoding","config"],
    "/managers/GlobalGeocodeManager", NS_GEOCODE, "getConfiguredDictionaries"))
entries.append(soap("mgmt.geocode_config.countries", "List Geocoding Countries",
    "Returns the list of countries with configured geocoding data, indicating which precision levels are available.",
    ["countries","geocoding","configured","coverage","supported","global"],
    "/managers/GlobalGeocodeManager", NS_GEOCODE, "getCountries"))
entries.append(soap("mgmt.geocode_config.capabilities", "Get Geocoding Capabilities",
    "Returns the geocoding capabilities installed on this Spectrum instance — precision levels, match modes, and feature support.",
    ["capabilities","geocoding","precision","rooftop","installed","licensed"],
    "/managers/GlobalGeocodeManager", NS_GEOCODE, "getCapabilities"))
entries.append(soap("mgmt.geocode_config.typeahead_dbs", "List TypeAhead Databases",
    "Returns the names of all installed type-ahead address autocomplete databases.",
    ["typeahead","autocomplete","address","databases","dictionaries"],
    "/managers/TypeAheadDictionaryManagerService", NS_GAV, "getAllDBNames"))
entries.append(rest("mgmt.geocode_config.full_config", "Get Full Geocode Configuration",
    "Returns the complete geocoding configuration including all dictionary paths, country settings, and engine parameters.",
    ["geocode","configuration","settings","full","complete","management"],
    "/managers/GlobalGeocodeConfiguration"))

# Phase 5 — Job Management (6)
job_list_schema = {"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":[],
    "properties":{"pageSize":{"type":"integer","default":20,"description":"Number of jobs per page"},
                  "pageNumber":{"type":"integer","default":0,"description":"Zero-based page number"}},
    "additionalProperties":False}
entries.append(soap("mgmt.job.list", "List Jobs",
    "Returns a paginated list of all batch jobs with their execution status, start/end times, and record counts.",
    ["job","list","history","batch","jobs","status","management"],
    "/managers/JobManagerService", NS_JOB, "listJobs", inputs_schema=job_list_schema))
entries.append(soap("mgmt.job.get", "Get Job Details",
    "Returns full details for a specific batch job including execution state, timing, and record counts.",
    ["job","status","execution","state","details","management"],
    "/managers/JobManagerService", NS_JOB, "getJob", inputs_schema=job_id_schema()))
job_submit_schema = {"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":["dataflowName"],
    "properties":{"dataflowName":{"type":"string","description":"Name of the dataflow to run"},
                  "description":{"type":"string","description":"Optional job description/comment"}},
    "additionalProperties":False}
entries.append(soap("mgmt.job.submit", "Submit Batch Job",
    "Submits a new batch job for a named dataflow. Returns the jobId for status tracking.",
    ["job","submit","run","execute","batch","dataflow","start","management"],
    "/managers/JobManagerService", NS_JOB, "submitJob", inputs_schema=job_submit_schema,
    notes="⚠️ Write operation — submits a live batch job against the named dataflow."))
entries.append(soap("mgmt.job.cancel", "Cancel Job",
    "Cancels a running or queued batch job by jobId.",
    ["job","cancel","stop","abort","management"],
    "/managers/JobManagerService", NS_JOB, "cancelJob", inputs_schema=job_id_schema(),
    notes="⚠️ Write operation — cancels a running or queued job."))
entries.append(soap("mgmt.job.pause", "Pause Job",
    "Pauses a running batch job. Can be resumed later with mgmt.job.resume.",
    ["job","pause","suspend","management"],
    "/managers/JobManagerService", NS_JOB, "pauseJob", inputs_schema=job_id_schema(),
    notes="⚠️ Write operation — pauses a running job."))
entries.append(soap("mgmt.job.resume", "Resume Paused Job",
    "Resumes a previously paused batch job.",
    ["job","resume","continue","restart","management"],
    "/managers/JobManagerService", NS_JOB, "resumeJob", inputs_schema=job_id_schema(),
    notes="⚠️ Write operation — resumes a paused job."))

# Phase 6 — Dataflow Management (9)
entries.append(soap("mgmt.dataflow.list", "List Dataflows",
    "Returns all dataflow descriptors with name, version, and REST exposure status.",
    ["dataflow","list","pipeline","definitions","catalog","management"],
    "/managers/DataflowManagerService", NS_DATAFLOW, "listDataflowDescriptors"))
entries.append(soap("mgmt.dataflow.get", "Get Dataflow Descriptor",
    "Returns the full descriptor for a named dataflow including stage configuration and input/output fields.",
    ["dataflow","get","descriptor","definition","details","management"],
    "/managers/DataflowManagerService", NS_DATAFLOW, "getDescriptor",
    inputs_schema=name_schema("dataflowName","Name of the dataflow")))
entries.append(soap("mgmt.dataflow.validate", "Validate Dataflow",
    "Validates a dataflow definition and returns any configuration errors.",
    ["dataflow","validate","check","errors","definition","management"],
    "/managers/DataflowManagerService", NS_DATAFLOW, "validateDataflow",
    inputs_schema=name_schema("dataflowName","Name of the dataflow to validate")))
entries.append(soap("mgmt.dataflow.expose", "Expose Dataflow as REST Service",
    "Exposes a dataflow as a REST service endpoint, making it callable via HTTP.",
    ["dataflow","expose","publish","service","REST","endpoint","management"],
    "/managers/DataflowManagerService", NS_DATAFLOW, "exposeDataflow",
    inputs_schema=name_schema("dataflowName","Name of the dataflow to expose"),
    notes="⚠️ Write operation — exposes the dataflow as a live REST endpoint."))
entries.append(soap("mgmt.dataflow.unexpose", "Unexpose Dataflow REST Service",
    "Removes a dataflow's REST service exposure, making it no longer callable via HTTP.",
    ["dataflow","unexpose","unpublish","remove","service","management"],
    "/managers/DataflowManagerService", NS_DATAFLOW, "unExposeDataflow",
    inputs_schema=name_schema("dataflowName","Name of the dataflow to unexpose"),
    notes="⚠️ Write operation — removes the dataflow REST endpoint."))
entries.append(soap("mgmt.dataflow.export", "Export Dataflow Definition",
    "Exports a dataflow definition as XML for backup or transfer to another Spectrum instance.",
    ["dataflow","export","download","xml","definition","backup","management"],
    "/managers/DataflowManagerService", NS_DATAFLOW, "exportDataflow",
    inputs_schema=name_schema("dataflowName","Name of the dataflow to export")))
entries.append(soap("mgmt.dataflow.import", "Import Dataflow Definition",
    "Imports a dataflow XML definition into the Spectrum server.",
    ["dataflow","import","upload","xml","definition","deploy","management"],
    "/managers/DataflowManagerService", NS_DATAFLOW, "importDataflow",
    inputs_schema={"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":["dataflowXml"],
        "properties":{"dataflowXml":{"type":"string","minLength":1,"description":"Dataflow XML definition string"}},
        "additionalProperties":False},
    notes="⚠️ Write operation — imports a dataflow XML definition."))
entries.append(soap("mgmt.dataflow.list_stages", "List Available Stage Types",
    "Returns all available processing stage types that can be used in dataflow definitions.",
    ["stages","types","components","processing","dataflow","management"],
    "/managers/StageManagerService", NS_STAGE, "getStageDescriptors"))
entries.append(soap("mgmt.dataflow.list_adapters", "List REST Adapters",
    "Returns available REST input and output adapters for dataflow service exposure.",
    ["adapters","input","output","REST","connectors","management"],
    "/managers/RESTExposureManagerService", NS_RESTEXPOSURE, "listInputAdapters"))

# Phase 7 — Process Flow (6)
entries.append(soap("mgmt.processflow.list", "List Process Flows",
    "Returns all process flow descriptors with name and exposure status.",
    ["processflow","list","scheduled","pipeline","management"],
    "/managers/ProcessFlowManagerService", NS_PROCESSFLOW, "listAllDescriptors"))
entries.append(soap("mgmt.processflow.status", "Get Process Flow Status",
    "Returns the execution status of a named process flow including state, timing, and record counts.",
    ["processflow","status","state","execution","management"],
    "/managers/ProcessFlowManagerService", NS_PROCESSFLOW, "getProcessFlowStatus",
    inputs_schema=name_schema("processFlowName","Name of the process flow")))
entries.append(soap("mgmt.processflow.start", "Start Process Flow",
    "Starts a named process flow for execution.",
    ["processflow","start","run","trigger","scheduled","management"],
    "/managers/ProcessFlowManagerService", NS_PROCESSFLOW, "startProcessFlow",
    inputs_schema=name_schema("processFlowName","Name of the process flow to start"),
    notes="⚠️ Write operation — starts a process flow."))
entries.append(soap("mgmt.processflow.stop", "Stop Process Flow",
    "Stops a running process flow.",
    ["processflow","stop","halt","cancel","management"],
    "/managers/ProcessFlowManagerService", NS_PROCESSFLOW, "stopProcessFlow",
    inputs_schema=name_schema("processFlowName","Name of the process flow to stop"),
    notes="⚠️ Write operation — stops a running process flow."))
entries.append(soap("mgmt.processflow.export", "Export Process Flow",
    "Exports a process flow definition as XML for backup or transfer.",
    ["processflow","export","xml","definition","backup","management"],
    "/managers/ProcessFlowManagerService", NS_PROCESSFLOW, "exportProcessFlow",
    inputs_schema=name_schema("processFlowName","Name of the process flow to export")))
entries.append(soap("mgmt.processflow.import", "Import Process Flow",
    "Imports a process flow XML definition into the Spectrum server.",
    ["processflow","import","xml","definition","deploy","management"],
    "/managers/ProcessFlowManagerService", NS_PROCESSFLOW, "importProcessFlow",
    inputs_schema={"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":["processFlowXml"],
        "properties":{"processFlowXml":{"type":"string","minLength":1,"description":"Process flow XML definition string"}},
        "additionalProperties":False},
    notes="⚠️ Write operation — imports a process flow XML definition."))

# Phase 8 — Data Sources (7)
entries.append(soap("mgmt.datasource.list", "List Data Source Connections",
    "Returns all configured database and file connections with their names, types, and status.",
    ["datasource","connection","database","list","connections","management"],
    "/managers/DataSourceManagerService", NS_DATASOURCE, "getConnections"))
entries.append(soap("mgmt.datasource.get", "Get Data Source Connection",
    "Returns full details for a named database or file connection.",
    ["datasource","connection","details","database","management"],
    "/managers/DataSourceManagerService", NS_DATASOURCE, "getConnectionByName",
    inputs_schema=name_schema("connectionName","Name of the connection")))
entries.append(soap("mgmt.datasource.test", "Test Data Source Connection",
    "Tests connectivity to a named data source. Returns success/failure with error details.",
    ["datasource","test","connectivity","ping","connection","management"],
    "/managers/DataSourceManagerService", NS_DATASOURCE, "testConnection",
    inputs_schema=name_schema("connectionName","Name of the connection to test")))
ds_create_schema = {"$schema":"http://json-schema.org/draft-07/schema#","type":"object",
    "required":["connectionName","driverName","url"],
    "properties":{"connectionName":{"type":"string","description":"Name for the new connection"},
                  "driverName":{"type":"string","description":"JDBC driver class name"},
                  "url":{"type":"string","description":"JDBC connection URL"},
                  "username":{"type":"string","description":"Database username"}},
    "additionalProperties":False}
entries.append(soap("mgmt.datasource.create", "Create Data Source Connection",
    "Creates a new database connection with the specified driver and URL.",
    ["datasource","create","connection","database","new","management"],
    "/managers/DataSourceManagerService", NS_DATASOURCE, "createConnection",
    inputs_schema=ds_create_schema,
    notes="⚠️ Write operation — creates a new database connection."))
entries.append(soap("mgmt.datasource.delete", "Delete Data Source Connection",
    "Permanently deletes a named data source connection.",
    ["datasource","delete","remove","connection","management"],
    "/managers/DataSourceManagerService", NS_DATASOURCE, "deleteConnection",
    inputs_schema=name_schema("connectionName","Name of the connection to delete"),
    notes="⚠️ Write operation — permanently deletes a connection."))
entries.append(soap("mgmt.datasource.list_file_servers", "List File Server Connections",
    "Returns all configured file server connections available for dataflow I/O.",
    ["file","server","connections","fileserver","list","management"],
    "/managers/FileServerManagerService", NS_FILESERVER, "listFileServerConnections"))
browse_schema = {"$schema":"http://json-schema.org/draft-07/schema#","type":"object","required":["path"],
    "properties":{"path":{"type":"string","description":"Directory path to browse"},
                  "connectionName":{"type":"string","description":"Optional file server connection name"}},
    "additionalProperties":False}
entries.append(soap("mgmt.datasource.browse_files", "Browse File Server Directory",
    "Lists files and subdirectories at a given path on the file server.",
    ["files","browse","directory","listing","path","management"],
    "/managers/FileServerManagerService", NS_FILESERVER, "findDirectoryItems",
    inputs_schema=browse_schema))

# Phase 9 — Matching (6)
entries.append(soap("mgmt.matching.list_rules", "List Match Rules",
    "Returns the names of all configured match rules for data quality operations.",
    ["match","rules","matching","list","configuration","dedup","management"],
    "/managers/MatchRuleConfigurationManagerService", NS_MATCHRULE, "listMatchRuleNames"))
entries.append(soap("mgmt.matching.get_rule", "Get Match Rule Definition",
    "Returns the full definition of a named match rule including field mappings and thresholds.",
    ["match","rule","definition","configuration","management"],
    "/managers/MatchRuleConfigurationManagerService", NS_MATCHRULE, "getRuleByName",
    inputs_schema=name_schema("ruleName","Name of the match rule")))
entries.append(soap("mgmt.matching.list_bob_rules", "List Best-of-Breed Rules",
    "Returns the names of all configured best-of-breed (survivorship) rules.",
    ["best","of","breed","bob","rules","matching","list","management"],
    "/managers/BestOfBreedRulesRepositorySoapService", NS_BOB, "listBobRuleNames"))
entries.append(soap("mgmt.matching.get_bob_rule", "Get Best-of-Breed Rule",
    "Returns the full definition of a named best-of-breed survivorship rule.",
    ["best","of","breed","bob","rule","definition","management"],
    "/managers/BestOfBreedRulesRepositorySoapService", NS_BOB, "getBobRule",
    inputs_schema=name_schema("ruleName","Name of the best-of-breed rule")))
entries.append(soap("mgmt.matching.list_libraries", "List Library Tables",
    "Returns the names of all user-defined library tables used for matching and standardisation.",
    ["library","tables","matching","list","management"],
    "/managers/LibraryConfigurationManagerService", NS_LIBRARY, "getTableNames"))
eval_schema = {"$schema":"http://json-schema.org/draft-07/schema#","type":"object",
    "required":["ruleName","record1","record2"],
    "properties":{"ruleName":{"type":"string","description":"Name of the match rule to use"},
                  "record1":{"type":"object","description":"First record to compare"},
                  "record2":{"type":"object","description":"Second record to compare"}},
    "additionalProperties":False}
entries.append(soap("mgmt.matching.evaluate", "Evaluate Match Score",
    "Evaluates the match score between two records using a named match rule. Returns similarity score and field-level breakdown.",
    ["match","evaluate","score","compare","records","dedup","similarity"],
    "/managers/MatcherEvaluationRuntimeService", NS_MATCHER, "evaluate",
    inputs_schema=eval_schema))

# Phase 10 — Admin (6)
entries.append(soap("mgmt.admin.license", "Get Full License Details",
    "Returns full licence details including all entitled modules, feature flags, and expiry information.",
    ["license","licence","entitlement","modules","expiry","management","admin"],
    "/managers/LicenseManagerService", NS_LICENSE, "getLicense"))
vh_schema = {"$schema":"http://json-schema.org/draft-07/schema#","type":"object",
    "required":["entityName","entityType"],
    "properties":{"entityName":{"type":"string","description":"Name of the dataflow or process flow"},
                  "entityType":{"type":"string","description":"Type: 'dataflow' or 'processflow'","enum":["dataflow","processflow"]}},
    "additionalProperties":False}
entries.append(soap("mgmt.admin.version_history", "Get Entity Version History",
    "Returns the version history for a named dataflow or process flow, including commit timestamps and authors.",
    ["version","history","versions","dataflow","processflow","management"],
    "/managers/VersionManagerService", NS_VERSION, "getVersionHistory",
    inputs_schema=vh_schema))
entries.append(soap("mgmt.admin.list_folders", "List Repository Folders",
    "Returns the root folder structure in the Spectrum repository for organising dataflows and resources.",
    ["folders","repository","structure","list","management","admin"],
    "/managers/FolderManagerService", NS_FOLDER, "getRootFolders"))
perm_schema = {"$schema":"http://json-schema.org/draft-07/schema#","type":"object",
    "required":["entityName","permission"],
    "properties":{"entityName":{"type":"string","description":"Name of the entity to check"},
                  "permission":{"type":"string","description":"Permission name to check (e.g. 'read', 'write', 'execute')"}},
    "additionalProperties":False}
entries.append(soap("mgmt.admin.check_permission", "Check User Permission",
    "Checks whether the current user has a specified permission on a named entity. Returns true/false.",
    ["permission","acl","access","control","check","management"],
    "/managers/AclManagerService", NS_ACL, "hasPermission",
    inputs_schema=perm_schema))
entries.append(soap("mgmt.admin.notification_status", "Get Notification Status",
    "Returns whether the notification system is enabled and what transport (email, etc.) is configured.",
    ["notification","email","alert","status","transport","management"],
    "/managers/NotificationManagerService", NS_NOTIFICATION, "isEnabled"))
entries.append(soap("mgmt.admin.list_reports", "List Report Templates",
    "Returns all available report template descriptors for system and custom reports.",
    ["reports","templates","list","management","admin"],
    "/managers/ReportManagerService", NS_REPORT, "listAllReportTemplateDescriptors"))

# Now merge with existing seed file
with open(SEED_PATH, "r") as f:
    existing = json.load(f)

print(f"Existing entries: {len(existing)}")
print(f"New entries: {len(entries)}")

# Check for duplicates
existing_ids = {e["action_id"] for e in existing}
for e in entries:
    if e["action_id"] in existing_ids:
        print(f"ERROR: Duplicate action_id: {e['action_id']}")
        sys.exit(1)

combined = existing + entries
with open(SEED_PATH, "w") as f:
    json.dump(combined, f, indent=2)
    f.write("\n")

print(f"Total entries: {len(combined)}")
print("✓ actions.seed.json updated successfully")

