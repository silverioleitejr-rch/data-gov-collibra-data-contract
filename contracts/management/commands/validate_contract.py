"""Validate a Data Contract JSON file against the schema (no writes)."""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from contracts.validators import ContractValidationError, load_and_validate


class Command(BaseCommand):
    help = "Validate a Data Contract JSON file against the schema."

    def add_arguments(self, parser):
        parser.add_argument("--file", required=True)

    def handle(self, *args, **opts):
        path = Path(opts["file"])
        if not path.exists():
            raise CommandError(f"File not found: {path}")
        try:
            load_and_validate(path.read_bytes())
        except ContractValidationError as exc:
            self.stderr.write(self.style.ERROR("Invalid Data Contract:"))
            for err in exc.errors:
                self.stderr.write(f"  - {err}")
            raise CommandError("Validation failed.") from exc
        self.stdout.write(self.style.SUCCESS(f"Valid: {path}"))
