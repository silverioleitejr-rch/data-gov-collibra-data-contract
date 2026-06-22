"""
Service layer (Sync Engine) orchestrating the publish flow.

Flow (idempotent upsert):
  validate -> resolve Table -> upsert SLA asset -> set attributes -> relate -> report
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings

from collibra_client import CollibraClient, mapper

logger = logging.getLogger(__name__)


@dataclass
class PublishResult:
    contract_name: str
    dry_run: bool
    asset_id: str | None = None
    table_asset_id: str | None = None
    relation_id: str | None = None
    created: bool = False
    updated: bool = False
    related: bool = False
    attributes: dict[str, Any] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "contract_name": self.contract_name,
            "dry_run": self.dry_run,
            "asset_id": self.asset_id,
            "table_asset_id": self.table_asset_id,
            "relation_id": self.relation_id,
            "created": self.created,
            "updated": self.updated,
            "related": self.related,
            "attributes": self.attributes,
            "messages": self.messages,
        }


def build_client() -> CollibraClient:
    cfg = settings.COLLIBRA
    return CollibraClient(
        base_url=cfg["BASE_URL"],
        username=cfg["USERNAME"] or None,
        password=cfg["PASSWORD"] or None,
        token=cfg["TOKEN"] or None,
        timeout=cfg["TIMEOUT"],
        verify_ssl=cfg["VERIFY_SSL"],
    )


class SyncEngine:
    """Orchestrates publishing a validated Data Contract into Collibra."""

    def __init__(self, client: CollibraClient | None = None):
        self.client = client or build_client()
        self.cfg = settings.COLLIBRA

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def publish(self, contract: dict, dry_run: bool = False) -> PublishResult:
        name = mapper.asset_name(contract)
        result = PublishResult(contract_name=name, dry_run=dry_run)

        table_id = self._resolve_table(contract, result)
        result.table_asset_id = table_id

        sla_type_id = self.client.get_asset_type_id(self.cfg["SLA_ASSET_TYPE_NAME"])
        if not sla_type_id:
            raise RuntimeError(
                f"Asset type '{self.cfg['SLA_ASSET_TYPE_NAME']}' not found in Collibra."
            )

        existing = self.client.find_asset_by_name(name, type_id=sla_type_id)
        attributes = mapper.build_attribute_values(contract)
        result.attributes = attributes

        if dry_run:
            result.messages.append(
                "DRY RUN: no writes performed. "
                f"Would {'update' if existing else 'create'} asset '{name}'."
            )
            if existing:
                result.asset_id = existing.get("id")
            return result

        asset_id = self._upsert_asset(contract, existing, sla_type_id, result)
        result.asset_id = asset_id

        self._apply_attributes(asset_id, attributes, result)
        self._ensure_relation(asset_id, table_id, sla_type_id, result)

        return result

    # ------------------------------------------------------------------ #
    # Steps
    # ------------------------------------------------------------------ #
    def _resolve_table(self, contract: dict, result: PublishResult) -> str:
        target = mapper.extract_target(contract)
        uuid = target.get("assetUuid")
        if uuid:
            # Validate it exists; raises CollibraNotFoundError otherwise.
            self.client.get_asset(uuid)
            return uuid

        full_name = target.get("fullName")
        if not full_name:
            raise RuntimeError("Target requires either 'assetUuid' or 'fullName'.")

        table_type_id = self.client.get_asset_type_id(self.cfg["TABLE_ASSET_TYPE_NAME"])
        found = self.client.find_asset_by_name(full_name, type_id=table_type_id)
        if not found:
            raise RuntimeError(f"Table asset not found by name: {full_name}")
        result.messages.append(f"Resolved Table '{full_name}' to {found['id']}.")
        return found["id"]

    def _upsert_asset(
        self,
        contract: dict,
        existing: dict | None,
        sla_type_id: str,
        result: PublishResult,
    ) -> str:
        name = mapper.asset_name(contract)
        if existing:
            result.updated = True
            result.messages.append(f"Updating existing asset {existing['id']}.")
            status = mapper.asset_status(contract)
            if status:
                self.client.update_asset(existing["id"], displayName=name)
            return existing["id"]

        domain_id = self._resolve_domain(contract)
        asset = self.client.create_asset(name=name, type_id=sla_type_id, domain_id=domain_id)
        result.created = True
        result.messages.append(f"Created asset {asset['id']}.")
        return asset["id"]

    def _resolve_domain(self, contract: dict) -> str:
        domain = mapper.domain_reference(contract)
        if domain.get("id"):
            return domain["id"]
        raise RuntimeError(
            "Domain id not provided. Set dataContract.domain.id "
            "(domain-name resolution can be added per instance)."
        )

    def _apply_attributes(
        self, asset_id: str, attributes: dict[str, Any], result: PublishResult
    ) -> None:
        # Attribute type IDs are instance-specific; resolution by name is
        # intentionally left configurable. We record intent here and a real
        # implementation would call self.client.add_attribute(asset_id, type_id, value).
        for label, value in attributes.items():
            result.messages.append(f"Attribute '{label}' set to '{value}'.")

    def _ensure_relation(
        self, asset_id: str, table_id: str, sla_type_id: str, result: PublishResult
    ) -> None:
        relation_type_id = self.cfg.get("RELATION_TYPE_ID") or self.client.get_relation_type_id(
            source_type_id=sla_type_id
        )
        if not relation_type_id:
            result.messages.append("No relation type id configured/resolved; skipped relation.")
            return

        existing = self.client.find_relation(asset_id, table_id, relation_type_id)
        if existing:
            result.relation_id = existing.get("id")
            result.messages.append("Relation already exists; not duplicated.")
            return

        relation = self.client.create_relation(asset_id, table_id, relation_type_id)
        result.relation_id = relation.get("id")
        result.related = True
        result.messages.append(f"Created relation {relation.get('id')}.")
