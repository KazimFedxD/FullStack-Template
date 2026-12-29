from __future__ import annotations

from rest_framework import serializers

from usermanagement.models import AuthAcc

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


class AdminUserSerializer(serializers.ModelSerializer):
    is_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = AuthAcc
        fields = [
            "id",
            "username",
            "email",
            "verified",
            "is_staff",
            "is_superuser",
            "is_admin",
            "is_active",
            "last_login",
        ]
        read_only_fields = fields


class AdminUserUpdateSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(required=True)
    verified = serializers.BooleanField(required=False)
    is_staff = serializers.BooleanField(required=False)
    is_superuser = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)
