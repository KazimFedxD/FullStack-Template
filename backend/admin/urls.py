from django.urls import path

from .views import AdminUsersView, audit_logs_list

urlpatterns = [
    path("audit-logs/", audit_logs_list, name="admin_audit_logs"),
    path("users/", AdminUsersView.as_view(), name="admin_users"),
]
