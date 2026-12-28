from __future__ import annotations

from rest_framework import serializers

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "event_type",
            "outcome",
            "user_id",
            "actor_email_masked",
            "ip_address",
            "user_agent",
            "path",
            "metadata",
            "created_at",
        ]
        read_only_fields = fields
