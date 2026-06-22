"""Validation of Data Contract documents against the JSON Schema."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(settings.BASE_DIR) / "schemas" / "data_contract.schema.json"


class ContractValidationError(Exception):
    """Raised when a Data Contract fails schema validation."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    with SCHEMA_PATH.open(encoding="utf-8") as fh:
        schema = json.load(fh)
    return Draft202012Validator(schema)


def validate_contract(contract: dict) -> None:
    """Validate a parsed contract dict. Raises ContractValidationError if invalid."""
    validator = _validator()
    errors = sorted(validator.iter_errors(contract), key=lambda e: list(e.path))
    if errors:
        messages = []
        for err in errors:
            location = ".".join(str(p) for p in err.path) or "<root>"
            messages.append(f"{location}: {err.message}")
        raise ContractValidationError(messages)


def load_and_validate(raw: str | bytes) -> dict:
    """Parse JSON text and validate it. Raises ContractValidationError on failure."""
    try:
        contract = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ContractValidationError([f"Invalid JSON: {exc}"]) from exc
    validate_contract(contract)
    return contract
