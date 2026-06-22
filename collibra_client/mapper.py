"""
Translate a validated Data Contract JSON into Collibra-oriented structures.

Keeps the mapping logic isolated from both the HTTP client and Django so it can be
unit-tested in isolation.
"""

from __future__ import annotations

from typing import Any


def extract_target(contract: dict) -> dict:
    """Return the target object (Table) reference from the contract."""
    return contract.get("dataContract", {}).get("target", {})


def asset_name(contract: dict) -> str:
    return contract["dataContract"]["name"]


def asset_status(contract: dict) -> str | None:
    return contract.get("dataContract", {}).get("status")


def domain_reference(contract: dict) -> dict:
    return contract.get("dataContract", {}).get("domain", {})


def build_attribute_values(contract: dict) -> dict[str, Any]:
    """
    Flatten contract fields into a simple attribute name -> value map.

    The actual Collibra attribute type IDs are resolved at publish time; here we only
    produce the human-meaningful values that should be written.
    """
    dc = contract.get("dataContract", {})
    sla = dc.get("sla", {}) or {}

    attributes: dict[str, Any] = {}
    if dc.get("description"):
        attributes["Description"] = dc["description"]
    if dc.get("owner"):
        attributes["Owner"] = dc["owner"]
    if dc.get("version"):
        attributes["Version"] = dc["version"]

    for key, label in (
        ("availability", "SLA Availability"),
        ("freshness", "SLA Freshness"),
        ("retention", "SLA Retention"),
        ("supportContact", "Support Contact"),
    ):
        if sla.get(key):
            attributes[label] = sla[key]

    return attributes
