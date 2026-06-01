"""ExecuteService - orchestrates policy, validation, HTTP, and summarisation.

Execution order (non-negotiable, FR-010):
1. Policy check -> FORBIDDEN
2. Catalog lookup -> NOT_FOUND
3. Schema validate -> VALIDATION_ERROR
4. HTTP / mock call -> UPSTREAM_ERROR
5. Summarise -> truncated flag
6. Return ExecuteResult
"""

from __future__ import annotations

import time
from typing import Any

from connector.logging_config import get_logger
from connector.models.catalog import ActionCatalog
from connector.models.errors import ErrorCode, StructuredError, UpstreamError
from connector.models.execute_result import ExecuteMetadata, ExecuteResult
from connector.models.policy_context import PolicyContext, PolicyFilter
from connector.services.http_client import SpectrumHttpClient
from connector.services.schema_validator import SchemaValidator
from connector.services.summariser import Summariser

logger = get_logger(__name__)


class ExecuteService:
    """Executes an action through the full policy -> validate -> call pipeline."""

    def __init__(
        self,
        catalog: ActionCatalog,
        policy: PolicyFilter,
        validator: SchemaValidator,
        http_client: SpectrumHttpClient,
        summariser: Summariser,
    ) -> None:
        self._catalog = catalog
        self._policy = policy
        self._validator = validator
        self._http_client = http_client
        self._summariser = summariser

    @staticmethod
    def _flatten_dotted_args(
        arguments: dict[str, Any], schema: dict[str, Any]
    ) -> dict[str, Any]:
        """Re-flatten nested dicts into dot-notation keys where the schema expects them.

        MCP clients (e.g. VS Code Copilot) may convert dotted keys like
        ``{"Data.Name": "foo"}`` into nested objects ``{"Data": {"Name": "foo"}}``
        before sending.  This method detects such nesting by checking whether the
        schema declares any dotted-property names that share a prefix with a
        top-level dict value, and flattens them back.
        """
        declared = set(schema.get("properties", {}).keys())
        # Build a set of dotted prefixes expected by the schema
        dotted_prefixes: dict[str, str] = {}  # prefix -> separator "."
        for key in declared:
            if "." in key:
                prefix = key.split(".")[0]
                dotted_prefixes[prefix] = "."

        if not dotted_prefixes:
            return arguments

        result: dict[str, Any] = {}
        for k, v in arguments.items():
            if k in dotted_prefixes and isinstance(v, dict):
                # Expand nested dict back to dotted keys
                for sub_k, sub_v in v.items():
                    result[f"{k}.{sub_k}"] = sub_v
            else:
                result[k] = v
        return result

    async def execute(
        self,
        action_id: str,
        arguments: dict[str, Any],
        ctx: PolicyContext,
    ) -> ExecuteResult | StructuredError:
        """Execute an action. Returns ExecuteResult or StructuredError."""
        start_ms = int(time.time() * 1000)

        # 1. Catalog lookup
        entry = self._catalog.get(action_id)
        if entry is None:
            return StructuredError(
                code=ErrorCode.NOT_FOUND,
                message=f"Action '{action_id}' not found in catalog",
                details={"action_id": action_id},
            )

        # 2. Policy check (BEFORE validation - FR-010, finding C2)
        if not self._policy.is_entitled(entry, ctx):
            return StructuredError(
                code=ErrorCode.FORBIDDEN,
                message=f"Not entitled to action '{action_id}'",
                details={"action_id": action_id},
            )

        # 3. Schema validation
        # Normalise: re-flatten nested dicts that MCP clients emit for dotted keys
        arguments = self._flatten_dotted_args(arguments, entry.inputs_schema)
        vr = self._validator.validate(arguments, entry.inputs_schema)
        if not vr.valid:
            details: dict[str, Any] = {}
            if vr.unknown_fields:
                details["unknown_fields"] = vr.unknown_fields
            if vr.missing_fields:
                details["missing_fields"] = vr.missing_fields
            if vr.other_errors:
                details["errors"] = vr.other_errors
            return StructuredError(
                code=ErrorCode.VALIDATION_ERROR,
                message="Arguments failed schema validation",
                details=details,
            )

        # 4. HTTP / mock call
        try:
            raw_result = await self._http_client.call(
                entry.mapping, arguments, action_id=action_id
            )
        except UpstreamError as ue:
            return ue.structured
        except Exception as exc:
            logger.error("Upstream call failed for %s: %s", action_id, exc)
            return StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message=f"Upstream call failed: {exc}",
                details={"reason": str(exc)},
            )

        # 5. Summarise
        result_payload, truncated = self._summariser.summarise(raw_result)

        # 6. Return ExecuteResult
        duration_ms = int(time.time() * 1000) - start_ms
        return ExecuteResult(
            action_id=action_id,
            result=result_payload,
            truncated=truncated,
            metadata=ExecuteMetadata(duration_ms=duration_ms),
        )

