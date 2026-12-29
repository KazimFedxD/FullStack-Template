import { useCallback, useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, RefreshCw, Search, ShieldAlert } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useMessages } from '../../contexts/MessageContext';
import { fetchAdminUsers, updateAdminUser } from '../../utils/admin';
import { getResponseMessage } from '../../utils/auth';

const FILTER_TABS = [
  { id: 'all', label: 'All', params: {} },
  { id: 'admins', label: 'Admins', params: { is_superuser: 'true' } },
  { id: 'staff', label: 'Staff', params: { is_staff: 'true' } },
  { id: 'verified', label: 'Verified', params: { verified: 'true' } },
  { id: 'unverified', label: 'Unverified', params: { verified: 'false' } },
];

const PAGE_SIZES = [10, 25, 50];

function formatDateTime(value) {
  if (!value) return 'Never';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function FlagToggle({ checked, disabled, loading, label, title, onChange }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      title={title}
      disabled={disabled || loading}
      onClick={onChange}
      className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border transition ${
        checked
          ? 'border-sky-400/50 bg-sky-500/80'
          : 'border-white/15 bg-slate-800/90'
      } ${
        disabled || loading
          ? 'cursor-not-allowed opacity-45'
          : 'cursor-pointer hover:border-sky-300/60'
      }`}
    >
      <span
        className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition ${
          checked ? 'translate-x-5' : 'translate-x-1'
        }`}
      />
    </button>
  );
}

export default function AdminUsersTab() {
  const { user: currentUser } = useAuth();
  const { showSuccess, showError } = useMessages();

  const [users, setUsers] = useState([]);
  const [meta, setMeta] = useState({ count: 0, page: 1, page_size: 25, total_pages: 1 });
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [filterId, setFilterId] = useState('all');
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [updatingKey, setUpdatingKey] = useState(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const loadUsers = useCallback(async () => {
    setIsLoading(true);
    try {
      const activeFilter = FILTER_TABS.find((tab) => tab.id === filterId) || FILTER_TABS[0];
      const result = await fetchAdminUsers({
        page,
        page_size: pageSize,
        search: debouncedSearch,
        ...activeFilter.params,
      });

      if (!result.ok) {
        showError(result.error);
        return;
      }

      const data = result.data?.data || {};
      setUsers(data.items || []);
      setMeta({
        count: data.count ?? 0,
        page: data.page ?? page,
        page_size: data.page_size ?? pageSize,
        total_pages: data.total_pages ?? 1,
      });
    } catch (error) {
      showError(error);
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, filterId, page, pageSize, showError]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleToggle = async (targetUser, field) => {
    const key = `${targetUser.id}:${field}`;
    const nextValue = !targetUser[field];
    setUpdatingKey(key);

    try {
      const result = await updateAdminUser(targetUser.id, { [field]: nextValue });
      if (!result.ok) {
        showError(result.error);
        return;
      }

      const updatedUser = result.data?.data?.user;
      if (updatedUser) {
        setUsers((prev) => prev.map((item) => (item.id === updatedUser.id ? updatedUser : item)));
      }
      showSuccess(getResponseMessage(result.data, 'User settings updated.'));
    } catch (error) {
      showError(error);
    } finally {
      setUpdatingKey(null);
    }
  };

  const canEditPrivileges = Boolean(currentUser?.is_superuser);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.26em] text-sky-200">Auth Model</p>
          <h1 className="mt-1.5 text-2xl font-semibold tracking-tight text-white md:text-3xl">Users</h1>
          <p className="mt-1 text-sm text-slate-400">
            Manage account verification, active status, staff access, and superuser privileges.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-300">
            {meta.count} {meta.count === 1 ? 'user' : 'users'}
          </span>
          <button
            type="button"
            onClick={loadUsers}
            disabled={isLoading}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-400/35 hover:bg-sky-400/10 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {!canEditPrivileges && (
        <div className="flex items-center gap-3 rounded-2xl border border-amber-400/25 bg-amber-500/10 px-4 py-3 text-xs text-amber-100">
          <ShieldAlert className="h-4 w-4 shrink-0 text-amber-300" />
          <span>You are signed in as Staff. You can manage Verified and Active flags on non-superuser accounts; only Superusers can change Staff or Admin roles.</span>
        </div>
      )}

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search by username or email..."
            className="w-full rounded-2xl border border-white/10 bg-slate-900/70 py-2.5 pl-10 pr-4 text-sm text-white outline-none transition placeholder:text-slate-500 focus:border-sky-400/60 focus:ring-2 focus:ring-sky-400/20"
          />
        </div>

        <div className="flex flex-wrap gap-1.5">
          {FILTER_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setFilterId(tab.id);
                setPage(1);
              }}
              className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                filterId === tab.id
                  ? 'border-sky-400/45 bg-sky-400/20 text-sky-100'
                  : 'border-white/10 bg-white/[0.03] text-slate-300 hover:border-white/20 hover:text-white'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-white/10 bg-slate-900/50">
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-white/10 bg-white/[0.03] text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-400">
              <th className="px-4 py-3.5">User</th>
              <th className="px-4 py-3.5">Last Login</th>
              <th className="px-4 py-3.5 text-center">Active</th>
              <th className="px-4 py-3.5 text-center">Verified</th>
              <th className="px-4 py-3.5 text-center">Staff</th>
              <th className="px-4 py-3.5 text-center">Admin</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.06]">
            {isLoading ? (
              <tr>
                <td colSpan={6} className="px-4 py-12 text-center text-slate-400">
                  Loading users...
                </td>
              </tr>
            ) : users.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-12 text-center text-slate-400">
                  No users match the current filter.
                </td>
              </tr>
            ) : (
              users.map((row) => {
                const isSelf = row.id === currentUser?.id;
                const lockedBySuperuser = !canEditPrivileges && row.is_superuser;
                const disableActive = lockedBySuperuser || (isSelf && row.is_active);
                const disableVerified = lockedBySuperuser;
                const disableStaff = !canEditPrivileges || (isSelf && row.is_staff && !row.is_superuser);
                const disableSuperuser = !canEditPrivileges || (isSelf && row.is_superuser);

                return (
                  <tr key={row.id} className="transition hover:bg-white/[0.025]">
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-white">{row.username}</span>
                        {isSelf && (
                          <span className="rounded-full border border-sky-400/30 bg-sky-400/15 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-sky-200">
                            You
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 font-mono text-xs text-slate-400">{row.email}</p>
                    </td>
                    <td className="px-4 py-3.5 font-mono text-xs text-slate-300">
                      {formatDateTime(row.last_login)}
                    </td>
                    <td className="px-4 py-3.5 text-center">
                      <FlagToggle
                        checked={row.is_active}
                        disabled={disableActive}
                        loading={updatingKey === `${row.id}:is_active`}
                        label={`Toggle active for ${row.email}`}
                        title={
                          isSelf && row.is_active
                            ? 'You cannot deactivate your own account'
                            : lockedBySuperuser
                              ? 'Only superusers can modify superuser accounts'
                              : 'Toggle active status'
                        }
                        onChange={() => handleToggle(row, 'is_active')}
                      />
                    </td>
                    <td className="px-4 py-3.5 text-center">
                      <FlagToggle
                        checked={row.verified}
                        disabled={disableVerified}
                        loading={updatingKey === `${row.id}:verified`}
                        label={`Toggle verified for ${row.email}`}
                        title={
                          lockedBySuperuser
                            ? 'Only superusers can modify superuser accounts'
                            : 'Toggle email verified status'
                        }
                        onChange={() => handleToggle(row, 'verified')}
                      />
                    </td>
                    <td className="px-4 py-3.5 text-center">
                      <FlagToggle
                        checked={row.is_staff}
                        disabled={disableStaff}
                        loading={updatingKey === `${row.id}:is_staff`}
                        label={`Toggle staff for ${row.email}`}
                        title={
                          !canEditPrivileges
                            ? 'Only superusers can change staff privileges'
                            : disableStaff
                              ? 'You cannot remove your own admin access'
                              : 'Toggle staff status'
                        }
                        onChange={() => handleToggle(row, 'is_staff')}
                      />
                    </td>
                    <td className="px-4 py-3.5 text-center">
                      <FlagToggle
                        checked={row.is_superuser}
                        disabled={disableSuperuser}
                        loading={updatingKey === `${row.id}:is_superuser`}
                        label={`Toggle admin (superuser) for ${row.email}`}
                        title={
                          !canEditPrivileges
                            ? 'Only superusers can change admin privileges'
                            : isSelf && row.is_superuser
                              ? 'You cannot remove your own superuser status'
                              : 'Toggle superuser (admin) status'
                        }
                        onChange={() => handleToggle(row, 'is_superuser')}
                      />
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
        <div className="flex items-center gap-2">
          <span>Rows per page</span>
          <select
            value={pageSize}
            onChange={(event) => {
              setPageSize(Number(event.target.value));
              setPage(1);
            }}
            className="rounded-xl border border-white/10 bg-slate-900 px-2.5 py-1.5 text-slate-200 outline-none focus:border-sky-400/60"
          >
            {PAGE_SIZES.map((size) => (
              <option key={size} value={size}>{size}</option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-3">
          <span>
            Page <strong className="text-slate-200">{meta.page}</strong> of{' '}
            <strong className="text-slate-200">{meta.total_pages}</strong>
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={page <= 1 || isLoading}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-slate-200 transition hover:border-sky-400/40 hover:bg-sky-400/10 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <button
              type="button"
              disabled={page >= meta.total_pages || isLoading}
              onClick={() => setPage((p) => p + 1)}
              className="inline-flex items-center gap-1 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-slate-200 transition hover:border-sky-400/40 hover:bg-sky-400/10 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Next
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
