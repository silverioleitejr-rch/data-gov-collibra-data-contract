"""Publish a Data Contract JSON to Collibra (create/update SLA asset + relation)."""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from collibra_client import CollibraError
from contracts.models import Execution
from contracts.services import SyncEngine
from contracts.validators import ContractValidationError, load_and_validate


class Command(BaseCommand):
    help = "Publish a Data Contract JSON to Collibra."

    def add_arguments(self, parser):
        parser.add_argument("--file", required=True)
        parser.add_argument("--dry-run", action="store_true", default=False)

    def handle(self, *args, **opts):
        path = Path(opts["file"])
        if not path.exists():
            raise CommandError(f"File not found: {path}")

        try:
            contract = load_and_validate(path.read_bytes())
        except ContractValidationError as exc:
            self.stderr.write(self.style.ERROR("Invalid Data Contract:"))
            for err in exc.errors:
                self.stderr.write(f"  - {err}")
            raise CommandError("Validation failed.") from exc

        dry_run = opts["dry_run"]
        execution = Execution.objects.create(
            contract_name=contract["dataContract"]["name"],
            dry_run=dry_run,
            contract_json=contract,
        )

        try:
            result = SyncEngine().publish(contract, dry_run=dry_run)
        except (CollibraError, RuntimeError) as exc:
            execution.status = Execution.Status.FAILED
            execution.error = str(exc)
            execution.save()
            raise CommandError(str(exc)) from exc

        report = result.as_dict()
        execution.status = Execution.Status.DRY_RUN if dry_run else Execution.Status.SUCCESS
        execution.asset_id = result.asset_id or ""
        execution.table_asset_id = result.table_asset_id or ""
        execution.relation_id = result.relation_id or ""
        execution.created = result.created
        execution.updated = result.updated
        execution.related = result.related
        execution.report = report
        execution.save()

        self.stdout.write(json.dumps(report, indent=2))
        self.stdout.write(self.style.SUCCESS(f"Execution #{execution.id} recorded."))
