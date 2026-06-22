"""Tests for the SyncEngine using a fake Collibra client (no network)."""

import copy

import pytest

from contracts.services import SyncEngine

CONTRACT = {
    "dataContract": {
        "name": "Contrato - vendas.fato_pedidos",
        "version": "1.0.0",
        "description": "desc",
        "owner": "o@e.com",
        "target": {
            "objectType": "Table",
            "assetUuid": "11111111-1111-1111-1111-111111111111",
        },
        "domain": {"name": "Vendas", "id": "domain-1"},
        "sla": {"availability": "99.9%"},
    }
}


class FakeClient:
    """Minimal in-memory stand-in for CollibraClient."""

    def __init__(self, existing_asset=None, existing_relation=None):
        self.existing_asset = existing_asset
        self.existing_relation = existing_relation
        self.created_assets = []
        self.created_relations = []
        self.updated = []

    def get_asset_type_id(self, name):
        return f"type-{name}"

    def get_asset(self, asset_id):
        return {"id": asset_id}

    def find_asset_by_name(self, name, type_id=None):
        return self.existing_asset

    def create_asset(self, name, type_id, domain_id, **kwargs):
        asset = {"id": "asset-new", "name": name}
        self.created_assets.append(asset)
        return asset

    def update_asset(self, asset_id, **fields):
        self.updated.append((asset_id, fields))
        return {"id": asset_id}

    def get_relation_type_id(self, **kwargs):
        return "rel-type-1"

    def find_relation(self, source_id, target_id, relation_type_id):
        return self.existing_relation

    def create_relation(self, source_id, target_id, relation_type_id):
        rel = {"id": "rel-new"}
        self.created_relations.append(rel)
        return rel


@pytest.fixture
def contract():
    return copy.deepcopy(CONTRACT)


def test_publish__creates_asset_and_relation(contract):
    client = FakeClient()
    result = SyncEngine(client=client).publish(contract, dry_run=False)

    assert result.created is True
    assert result.updated is False
    assert result.asset_id == "asset-new"
    assert result.related is True
    assert result.relation_id == "rel-new"
    assert len(client.created_assets) == 1
    assert len(client.created_relations) == 1


def test_publish__updates_existing_asset(contract):
    client = FakeClient(existing_asset={"id": "asset-existing"})
    result = SyncEngine(client=client).publish(contract, dry_run=False)

    assert result.updated is True
    assert result.created is False
    assert result.asset_id == "asset-existing"
    assert client.created_assets == []


def test_publish__relation_not_duplicated_when_exists(contract):
    client = FakeClient(existing_relation={"id": "rel-existing"})
    result = SyncEngine(client=client).publish(contract, dry_run=False)

    assert result.related is False
    assert result.relation_id == "rel-existing"
    assert client.created_relations == []


def test_publish__dry_run_does_not_write(contract):
    client = FakeClient()
    result = SyncEngine(client=client).publish(contract, dry_run=True)

    assert result.dry_run is True
    assert client.created_assets == []
    assert client.created_relations == []
    assert any("DRY RUN" in m for m in result.messages)


def test_publish__missing_table_raises(contract):
    contract["dataContract"]["target"] = {
        "objectType": "Table",
        "fullName": "DW.MISSING",
    }

    class NoTableClient(FakeClient):
        def find_asset_by_name(self, name, type_id=None):
            # Table lookup returns None; SLA lookup also None.
            return None

    with pytest.raises(RuntimeError):
        SyncEngine(client=NoTableClient()).publish(contract, dry_run=False)
