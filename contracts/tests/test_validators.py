"""Tests for Data Contract schema validation."""

import copy

import pytest

from contracts.validators import ContractValidationError, validate_contract

VALID = {
    "dataContract": {
        "name": "Contrato - vendas.fato_pedidos",
        "version": "1.0.0",
        "target": {
            "objectType": "Table",
            "assetUuid": "00000000-0000-0000-0000-000000000000",
        },
        "domain": {"name": "Vendas"},
    }
}


def test_validate__valid_contract__passes():
    validate_contract(copy.deepcopy(VALID))  # should not raise


def test_validate__missing_name__fails():
    contract = copy.deepcopy(VALID)
    del contract["dataContract"]["name"]
    with pytest.raises(ContractValidationError):
        validate_contract(contract)


def test_validate__missing_target__fails():
    contract = copy.deepcopy(VALID)
    del contract["dataContract"]["target"]
    with pytest.raises(ContractValidationError):
        validate_contract(contract)


def test_validate__missing_domain__fails():
    contract = copy.deepcopy(VALID)
    del contract["dataContract"]["domain"]
    with pytest.raises(ContractValidationError):
        validate_contract(contract)


def test_validate__invalid_uuid__fails():
    contract = copy.deepcopy(VALID)
    contract["dataContract"]["target"]["assetUuid"] = "not-a-uuid"
    with pytest.raises(ContractValidationError):
        validate_contract(contract)


def test_validate__target_without_uuid_or_fullname__fails():
    contract = copy.deepcopy(VALID)
    contract["dataContract"]["target"] = {"objectType": "Table"}
    with pytest.raises(ContractValidationError):
        validate_contract(contract)


def test_validate__target_with_fullname_only__passes():
    contract = copy.deepcopy(VALID)
    contract["dataContract"]["target"] = {
        "objectType": "Table",
        "fullName": "DW.VENDAS.FATO_PEDIDOS",
    }
    validate_contract(contract)  # should not raise
