"""List Collibra assets (and their UUIDs), e.g. type Table."""

import csv
import json
import sys

from django.core.management.base import BaseCommand, CommandError

from collibra_client import CollibraError
from contracts.services import build_client


class Command(BaseCommand):
    help = "List Collibra assets and their UUIDs."

    def add_arguments(self, parser):
        parser.add_argument("--type", dest="type_name", default="Table")
        parser.add_argument("--name", dest="name", default=None)
        parser.add_argument("--domain", dest="domain_id", default=None)
        parser.add_argument("--community", dest="community_id", default=None)
        parser.add_argument("--limit", type=int, default=100)
        parser.add_argument("--output", choices=["table", "json", "csv"], default="table")

    def handle(self, *args, **opts):
        try:
            client = build_client()
            assets = list(
                client.iter_assets(
                    page_size=opts["limit"],
                    type_name=opts["type_name"],
                    name=opts["name"],
                    domain_id=opts["domain_id"],
                    community_id=opts["community_id"],
                )
            )
        except CollibraError as exc:
            raise CommandError(str(exc)) from exc

        if opts["output"] == "json":
            self.stdout.write(json.dumps(assets, indent=2))
            return

        rows = [
            {
                "uuid": a.get("id"),
                "name": a.get("name"),
                "type": (a.get("type") or {}).get("name"),
                "domain": (a.get("domain") or {}).get("name"),
                "status": (a.get("status") or {}).get("name"),
            }
            for a in assets
        ]

        if opts["output"] == "csv":
            writer = csv.DictWriter(
                sys.stdout, fieldnames=["uuid", "name", "type", "domain", "status"]
            )
            writer.writeheader()
            writer.writerows(rows)
            return

        # table
        self.stdout.write(f"{'UUID':36}  {'NAME':30}  {'TYPE':12}  STATUS")
        for r in rows:
            self.stdout.write(
                f"{(r['uuid'] or ''):36}  {(r['name'] or ''):30.30}  "
                f"{(r['type'] or ''):12.12}  {r['status'] or ''}"
            )
        self.stdout.write(self.style.SUCCESS(f"\n{len(rows)} asset(s)."))
