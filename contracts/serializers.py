from rest_framework import serializers

from .models import Execution


class ExecutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Execution
        fields = [
            "id",
            "contract_name",
            "status",
            "dry_run",
            "asset_id",
            "table_asset_id",
            "relation_id",
            "created",
            "updated",
            "related",
            "report",
            "error",
            "created_at",
        ]


class AssetSerializer(serializers.Serializer):
    """Lightweight representation of a Collibra asset for listing."""

    id = serializers.CharField()
    name = serializers.CharField(required=False, allow_null=True)
    type = serializers.SerializerMethodField()
    domain = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    def get_type(self, obj):
        return (obj.get("type") or {}).get("name")

    def get_domain(self, obj):
        return (obj.get("domain") or {}).get("name")

    def get_status(self, obj):
        return (obj.get("status") or {}).get("name")
