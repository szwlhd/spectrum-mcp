"""SchemaValidator - validates arguments against JSON Schema Draft-07.

Separates unknown-field errors, missing-field errors, and type errors
into distinct lists for structured error reporting.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jsonschema import Draft7Validator


@dataclass
class ValidationResult:
    """Result of schema validation."""

    valid: bool
    unknown_fields: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    other_errors: list[str] = field(default_factory=list)


class SchemaValidator:
    """Validates arguments against an action's inputs_schema."""

    def validate(self, arguments: dict[str, Any], inputs_schema: dict[str, Any]) -> ValidationResult:
        """Validate arguments against the schema.

        Injects additionalProperties: false to detect unknown fields.
        Separates errors into unknown_fields, missing_fields, and other_errors.
        """
        # Detect unknown fields by comparing against declared properties
        declared = set(inputs_schema.get("properties", {}).keys())
        unknown_fields = [k for k in arguments if k not in declared]

        # Detect missing required fields
        required = set(inputs_schema.get("required", []))
        missing_fields = [f for f in required if f not in arguments]

        # Run full jsonschema validation for type errors etc.
        # Inject additionalProperties: false
        strict_schema = {**inputs_schema, "additionalProperties": False}
        validator = Draft7Validator(strict_schema)
        all_errors = list(validator.iter_errors(arguments))

        # Filter out errors we already captured (additionalProperties and required)
        other_errors = []
        for err in all_errors:
            if err.validator == "additionalProperties":
                continue
            if err.validator == "required":
                continue
            other_errors.append(err.message)

        valid = not unknown_fields and not missing_fields and not other_errors

        return ValidationResult(
            valid=valid,
            unknown_fields=unknown_fields,
            missing_fields=missing_fields,
            other_errors=other_errors,
        )

