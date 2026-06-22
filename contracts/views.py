"""Web views (Django templates) and REST API viewsets (DRF)."""

from __future__ import annotations

import logging

from django.contrib import messages
from django.shortcuts import render
from rest_framework import status, viewsets
from rest_framework.decorators import api_view
from rest_framework.response import Response

from collibra_client import CollibraError

from .forms import AssetFilterForm, ContractUploadForm
from .models import Execution
from .serializers import ExecutionSerializer
from .services import SyncEngine, build_client
from .validators import ContractValidationError, load_and_validate

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------- #
# Web (Django templates)
# --------------------------------------------------------------------- #
def asset_list_view(request):
    form = AssetFilterForm(request.GET or None)
    assets: list[dict] = []
    error = None
    if form.is_valid() and any(request.GET.values()):
        try:
            client = build_client()
            page = client.list_assets(
                type_name=form.cleaned_data.get("type_name") or None,
                name=form.cleaned_data.get("name") or None,
                domain_id=form.cleaned_data.get("domain_id") or None,
                community_id=form.cleaned_data.get("community_id") or None,
                limit=form.cleaned_data.get("limit") or 50,
            )
            assets = page.get("results", [])
        except CollibraError as exc:
            error = str(exc)
    return render(
        request,
        "contracts/asset_list.html",
        {"form": form, "assets": assets, "error": error},
    )


def publish_view(request):
    form = ContractUploadForm(request.POST or None, request.FILES or None)
    result = None
    if request.method == "POST" and form.is_valid():
        raw = form.cleaned_data["file"].read()
        dry_run = form.cleaned_data["dry_run"]
        try:
            contract = load_and_validate(raw)
        except ContractValidationError as exc:
            for err in exc.errors:
                messages.error(request, err)
            return render(request, "contracts/publish.html", {"form": form})

        execution = Execution.objects.create(
            contract_name=contract["dataContract"]["name"],
            dry_run=dry_run,
            contract_json=contract,
        )
        try:
            engine = SyncEngine()
            res = engine.publish(contract, dry_run=dry_run)
            result = res.as_dict()
            execution.status = Execution.Status.DRY_RUN if dry_run else Execution.Status.SUCCESS
            execution.asset_id = res.asset_id or ""
            execution.table_asset_id = res.table_asset_id or ""
            execution.relation_id = res.relation_id or ""
            execution.created = res.created
            execution.updated = res.updated
            execution.related = res.related
            execution.report = result
            execution.save()
            messages.success(request, "Publish completed.")
        except (CollibraError, RuntimeError) as exc:
            execution.status = Execution.Status.FAILED
            execution.error = str(exc)
            execution.save()
            messages.error(request, f"Publish failed: {exc}")

    return render(request, "contracts/publish.html", {"form": form, "result": result})


def execution_list_view(request):
    executions = Execution.objects.all()[:100]
    return render(request, "contracts/execution_list.html", {"executions": executions})


# --------------------------------------------------------------------- #
# REST API (DRF)
# --------------------------------------------------------------------- #
@api_view(["GET"])
def api_list_assets(request):
    try:
        client = build_client()
        page = client.list_assets(
            type_name=request.GET.get("type", "Table"),
            name=request.GET.get("name"),
            domain_id=request.GET.get("domain_id"),
            community_id=request.GET.get("community_id"),
            limit=int(request.GET.get("limit", 100)),
            offset=int(request.GET.get("offset", 0)),
        )
        return Response(page)
    except CollibraError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


@api_view(["POST"])
def api_validate_contract(request):
    try:
        load_and_validate(request.body)
    except ContractValidationError as exc:
        return Response({"valid": False, "errors": exc.errors}, status=status.HTTP_400_BAD_REQUEST)
    return Response({"valid": True})


@api_view(["POST"])
def api_publish_contract(request):
    dry_run = request.GET.get("dry_run", "false").lower() in {"1", "true", "yes"}
    try:
        contract = load_and_validate(request.body)
    except ContractValidationError as exc:
        return Response({"errors": exc.errors}, status=status.HTTP_400_BAD_REQUEST)

    execution = Execution.objects.create(
        contract_name=contract["dataContract"]["name"],
        dry_run=dry_run,
        contract_json=contract,
    )
    try:
        res = SyncEngine().publish(contract, dry_run=dry_run)
        report = res.as_dict()
        execution.status = Execution.Status.DRY_RUN if dry_run else Execution.Status.SUCCESS
        execution.asset_id = res.asset_id or ""
        execution.table_asset_id = res.table_asset_id or ""
        execution.relation_id = res.relation_id or ""
        execution.created = res.created
        execution.updated = res.updated
        execution.related = res.related
        execution.report = report
        execution.save()
        return Response({"execution_id": execution.id, "result": report})
    except (CollibraError, RuntimeError) as exc:
        execution.status = Execution.Status.FAILED
        execution.error = str(exc)
        execution.save()
        return Response(
            {"execution_id": execution.id, "error": str(exc)},
            status=status.HTTP_502_BAD_GATEWAY,
        )


class ExecutionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Execution.objects.all()
    serializer_class = ExecutionSerializer
