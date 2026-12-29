from django.urls import path

from .views import admin_user_update, admin_users_list, audit_logs_list

urlpatterns = [
    path("audit-logs/", audit_logs_list, name="admin_audit_logs"),
    path("users/", admin_users_list, name="admin_users_list"),
    path("users/<uuid:user_id>/", admin_user_update, name="admin_user_update"),
]
