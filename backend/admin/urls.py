from django.urls import path

from .views import audit_logs_list

urlpatterns = [
    path("audit-logs/", audit_logs_list, name="admin_audit_logs"),
]
