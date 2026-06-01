"""ActionEntry, ActionExample, and ActionMapping dataclasses.

These are pure data models with __post_init__ validation.
No external dependencies beyond stdlib.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


_VALID_OPERATIONS = {"rest", "graphql", "mock", "soap", "soap_job_submit"}


@dataclass(frozen=True)
class ActionExample:
    """A single input/output example for an action."""

    input: dict[str, Any]
    output: dict[str, Any] | str


@dataclass(frozen=True)
class ActionMapping:
    """Describes how to reach the backend for an action."""

    operation: str  # "rest" | "graphql" | "mock" | "soap" | "soap_job_submit"
    method: str | None
    path: str | None
    op_name: str | None
    param_prefix: str | None = None   # e.g. "Data." → query params become Data.Field
    response_key: str | None = None   # e.g. "output_port" → unwrap response[response_key]
    body_builder: str | None = None   # e.g. "geocode_envelope" → special POST body construction
    # SOAP-specific fields (Feature 003)
    soap_action: str | None = None      # SOAPAction HTTP header value
    soap_operation: str | None = None   # XML operation element name
    soap_namespace: str | None = None   # XML namespace for the operation
    response_xpath: str | None = None   # dot-path to extract from parsed XML response
    soap_positional_args: bool = False  # True → rename args to arg0, arg1, ... (CXF-generated WSDLs)

    def __post_init__(self) -> None:
        if self.operation not in _VALID_OPERATIONS:
            raise ValueError(
                f"mapping.operation must be one of {_VALID_OPERATIONS}, "
                f"got '{self.operation}'"
            )
        if self.operation == "rest":
            if not self.method:
                raise ValueError(
                    "mapping.method is required when operation is 'rest'"
                )
            if not self.path:
                raise ValueError(
                    "mapping.path is required when operation is 'rest'"
                )
        if self.operation == "graphql":
            if not self.op_name:
                raise ValueError(
                    "mapping.op_name is required when operation is 'graphql'"
                )
        if self.operation == "soap":
            if not self.soap_operation:
                raise ValueError(
                    "mapping.soap_operation is required when operation is 'soap'"
                )
            if not self.soap_namespace:
                raise ValueError(
                    "mapping.soap_namespace is required when operation is 'soap'"
                )
            if not self.path:
                raise ValueError(
                    "mapping.path is required when operation is 'soap'"
                )


@dataclass(frozen=True)
class ActionEntry:
    """A single capability in the Action Catalog.

    All required fields are validated in __post_init__. ValueError is raised
    with a descriptive message for any violation.
    """

    action_id: str
    domain: str
    title: str
    description: str
    keywords: list[str]
    inputs_schema: dict[str, Any]
    examples: list[ActionExample]
    mapping: ActionMapping
    notes: str | None = None

    def __post_init__(self) -> None:
        if not self.action_id:
            raise ValueError("action_id must be a non-empty string")
        if not self.domain:
            raise ValueError("domain must be a non-empty string")
        if not self.title:
            raise ValueError("title must be a non-empty string")
        if not self.description:
            raise ValueError("description must be a non-empty string")
        if not self.keywords:
            raise ValueError("keywords must have at least one element")
        if not self.inputs_schema:
            raise ValueError("inputs_schema must be a non-empty dict")
        if not self.examples:
            raise ValueError("examples must have at least one element")

