import { apiGet, apiPatch } from './api';

const ADMIN_ENDPOINTS = {
  users: '/api/admin/users/',
  auditLogs: '/api/admin/audit-logs/',
};

function withQuery(endpoint, params = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      query.set(key, String(value));
    }
  });
  const qs = query.toString();
  return qs ? `${endpoint}?${qs}` : endpoint;
}

export function fetchAdminUsers(params = {}) {
  return apiGet(withQuery(ADMIN_ENDPOINTS.users, params), {
    requireAuth: true,
    skipRetry: true,
  });
}

export function updateAdminUser(userId, payload) {
  return apiPatch(
    ADMIN_ENDPOINTS.users,
    { user_id: userId, ...payload },
    {
      requireAuth: true,
      skipRetry: true,
    },
  );
}

export function fetchAuditLogs(params = {}) {
  return apiGet(withQuery(ADMIN_ENDPOINTS.auditLogs, params), {
    requireAuth: true,
    skipRetry: true,
  });
}
