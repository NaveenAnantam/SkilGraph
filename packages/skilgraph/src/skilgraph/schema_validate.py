from __future__ import annotations

import json
from importlib.resources import files as pkg_files
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA_NAMES = (
    "registry.schema.json",
    "skill-manifest.schema.json",
    "issue.schema.json",
    "trace.schema.json",
)

_VALIDATORS: dict[str, Draft202012Validator] = {}


def bundled_schema_names() -> tuple[str, ...]:
    return SCHEMA_NAMES


def read_bundled_schema(name: str) -> str:
    if name not in SCHEMA_NAMES:
        raise ValueError(f"Unknown schema '{name}'. Expected one of: {', '.join(SCHEMA_NAMES)}")
    return pkg_files("skilgraph.schemas").joinpath(name).read_text(encoding="utf-8")


def _validator(name: str) -> Draft202012Validator:
    cached = _VALIDATORS.get(name)
    if cached is not None:
        return cached
    schema = json.loads(read_bundled_schema(name))
    validator = Draft202012Validator(schema)
    _VALIDATORS[name] = validator
    return validator


def validate_instance(instance: Any, schema_name: str) -> list[str]:
    """Return human-readable schema validation errors (empty if valid)."""
    validator = _validator(schema_name)
    errors: list[str] = []
    for err in sorted(validator.iter_errors(instance), key=lambda item: list(item.path)):
        path = ".".join(str(part) for part in err.path) or "(root)"
        errors.append(f"{path}: {err.message}")
    return errors
