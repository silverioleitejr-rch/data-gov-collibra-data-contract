from django.contrib import admin

from .models import Execution


@admin.register(Execution)
class ExecutionAdmin(admin.ModelAdmin):
    list_display = (
        "contract_name",
        "status",
        "dry_run",
        "created",
        "updated",
        "related",
        "created_at",
    )
    list_filter = ("status", "dry_run", "created_at")
    search_fields = ("contract_name", "asset_id", "table_asset_id")
    readonly_fields = ("created_at",)
