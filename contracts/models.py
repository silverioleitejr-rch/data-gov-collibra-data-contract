from django.db import models


class Execution(models.Model):
    """Records a single publish/sync run for auditability and history."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        DRY_RUN = "dry_run", "Dry run"

    contract_name = models.CharField(max_length=255)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    dry_run = models.BooleanField(default=False)

    asset_id = models.CharField(max_length=64, blank=True)
    table_asset_id = models.CharField(max_length=64, blank=True)
    relation_id = models.CharField(max_length=64, blank=True)

    created = models.BooleanField(default=False)
    updated = models.BooleanField(default=False)
    related = models.BooleanField(default=False)

    contract_json = models.JSONField(default=dict, blank=True)
    report = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.contract_name} ({self.status})"
