"""Tests for the JSON -> Collibra mapper."""

from collibra_client import mapper


def _contract(**dc):
    base = {
        "name": "C1",
        "target": {"objectType": "Table", "assetUuid": "u"},
        "domain": {"name": "D"},
    }
    base.update(dc)
    return {"dataContract": base}


def test_asset_name():
    assert mapper.asset_name(_contract()) == "C1"


def test_extract_target_uuid():
    target = mapper.extract_target(_contract())
    assert target["assetUuid"] == "u"


def test_build_attributes__includes_description_owner_version():
    contract = _contract(description="desc", owner="o@e.com", version="2.0")
    attrs = mapper.build_attribute_values(contract)
    assert attrs["Description"] == "desc"
    assert attrs["Owner"] == "o@e.com"
    assert attrs["Version"] == "2.0"


def test_build_attributes__includes_sla_fields():
    contract = _contract(
        sla={
            "availability": "99.9%",
            "freshness": "daily",
            "retention": "365d",
            "supportContact": "s@e.com",
        }
    )
    attrs = mapper.build_attribute_values(contract)
    assert attrs["SLA Availability"] == "99.9%"
    assert attrs["SLA Freshness"] == "daily"
    assert attrs["SLA Retention"] == "365d"
    assert attrs["Support Contact"] == "s@e.com"


def test_build_attributes__empty_when_no_optional_fields():
    assert mapper.build_attribute_values(_contract()) == {}
