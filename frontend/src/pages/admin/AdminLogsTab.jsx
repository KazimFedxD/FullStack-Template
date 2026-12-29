import { Fragment, useCallback, useEffect, useState } from 'react';
import { ChevronDown, ChevronLeft, ChevronRight, ChevronUp, RefreshCw, RotateCcw } from 'lucide-react';
import { useMessages } from '../../contexts/MessageContext';
import { fetchAuditLogs } from '../../utils/admin';

const EVENT_TYPES = [
  'register',
  'login_success',
  'login_failed',
  'login_unverified',
  'logout',
  'email_verified',
  'verification_failed',
  'password_reset_requested',
  'password_reset_completed',
  'password_change_requested',
  'password_changed',
  'profile_updated',
  'account_delete_requested',
  'account_deleted',
  'token_refresh_failed',
  'permission_denied',
  'rate_limit_exceeded',
  'xss_detected',
  'superuser_created',
];

const OUTCOMES = ['success', 'warning', 'failure'];
const PAGE_SIZES = [25, 50, 100];

const OUTCOME_BADGE = {
  success: 'border-emerald-400/30 bg-emerald-500/15 text-emerald-200',
  warning: 'border-amber-400/30 bg-amber-500/15 text-amber-200',
  failure: 'border-rose-400/30 bg-rose-500/15 text-rose-200',
};

function formatDateTime(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function formatEventLabel(value) {
  return value.replace(/_/g, ' ');
}

const INITIAL_FILTERS = {
  event_type: '',
  outcome: '',
  ip_address: '',
  user_id: '',
};

export default function AdminLogsTab() {
  const { showError } = useMessages();

  const [logs, setLogs] = useState([]);
  const [meta, setMeta] = useState({ count: 0, page: 1, page_size: 25, total_pages: 1 });
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [draftFilters, setDraftFilters] = useState(INITIAL_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState(INITIAL_FILTERS);
  const [expandedId, setExpandedId] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  const loadLogs = useCallback(async () => {
    setIsLoading(true);
    try {
      const result = await fetchAuditLogs({
        page,
        page_size: pageSize,
        ...appliedFilters,
      });

      if (!result.ok) {
        showError(result.error);
        return;
      }

      const data = result.data?.data || {};
      setLogs(data.items || []);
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
  }, [appliedFilters, page, pageSize, showError]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  const handleApplyFilters = (event) => {
    event.preventDefault();
    setPage(1);
    setAppliedFilters({
      event_type: draftFilters.event_type,
      outcome: draftFilters.outcome,
      ip_address: draftFilters.ip_address.trim(),
      user_id: draftFilters.user_id.trim(),
    });
  };

  const handleResetFilters = () => {
    setDraftFilters(INITIAL_FILTERS);
    setAppliedFilters(INITIAL_FILTERS);
    setPage(1);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.26em] text-sky-200">Security Trail</p>
          <h1 className="mt-1.5 text-2xl font-semibold tracking-tight text-white md:text-3xl">Audit Logs</h1>
          <p className="mt-1 text-sm text-slate-400">
            Immutable authentication and security events streamed from <code className="text-sky-200">/api/admin/audit-logs/</code>.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-300">
            {meta.count} {meta.count === 1 ? 'entry' : 'entries'}
          </span>
          <button
            type="button"
            onClick={loadLogs}
            disabled={isLoading}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-400/35 hover:bg-sky-400/10 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      <form onSubmit={handleApplyFilters} className="grid gap-3 rounded-2xl border border-white/10 bg-slate-900/50 p-4 sm:grid-cols-2 xl:grid-cols-5">
        <select
          value={draftFilters.event_type}
          onChange={(event) => setDraftFilters((prev) => ({ ...prev, event_type: event.target.value }))}
          className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2 text-xs text-slate-200 outline-none focus:border-sky-400/60"
        >
          <option value="">All event types</option>
          {EVENT_TYPES.map((type) => (
            <option key={type} value={type}>{formatEventLabel(type)}</option>
          ))}
        </select>

        <select
          value={draftFilters.outcome}
          onChange={(event) => setDraftFilters((prev) => ({ ...prev, outcome: event.target.value }))}
          className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2 text-xs text-slate-200 outline-none focus:border-sky-400/60"
        >
          <option value="">All outcomes</option>
          {OUTCOMES.map((outcome) => (
            <option key={outcome} value={outcome}>{outcome}</option>
          ))}
        </select>

        <input
          type="text"
          value={draftFilters.ip_address}
          onChange={(event) => setDraftFilters((prev) => ({ ...prev, ip_address: event.target.value }))}
          placeholder="IP address"
          className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2 text-xs text-white outline-none placeholder:text-slate-500 focus:border-sky-400/60"
        />

        <input
          type="text"
          value={draftFilters.user_id}
          onChange={(event) => setDraftFilters((prev) => ({ ...prev, user_id: event.target.value }))}
          placeholder="User UUID"
          className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2 text-xs text-white outline-none placeholder:text-slate-500 focus:border-sky-400/60"
        />

        <div className="flex items-center gap-2">
          <button
            type="submit"
            className="flex-1 rounded-xl bg-sky-500/80 px-3 py-2 text-xs font-semibold text-white transition hover:bg-sky-400"
          >
            Apply
          </button>
          <button
            type="button"
            onClick={handleResetFilters}
            title="Reset filters"
            className="inline-flex items-center justify-center rounded-xl border border-white/10 bg-white/5 p-2 text-slate-300 transition hover:border-white/20 hover:text-white"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </form>

      <div className="overflow-x-auto rounded-2xl border border-white/10 bg-slate-900/50">
        <table className="w-full min-w-[780px] border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-white/10 bg-white/[0.03] text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-400">
              <th className="px-4 py-3.5">Time</th>
              <th className="px-4 py-3.5">Event</th>
              <th className="px-4 py-3.5">Outcome</th>
              <th className="px-4 py-3.5">Actor</th>
              <th className="px-4 py-3.5">IP</th>
              <th className="px-4 py-3.5">Path</th>
              <th className="px-3 py-3.5 text-right">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.06]">
            {isLoading ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-sm text-slate-400">
                  Loading audit logs...
                </td>
              </tr>
            ) : logs.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-sm text-slate-400">
                  No audit logs found.
                </td>
              </tr>
            ) : (
              logs.map((entry) => {
                const isExpanded = expandedId === entry.id;
                const badgeClass = OUTCOME_BADGE[entry.outcome] || 'border-white/15 bg-white/5 text-slate-200';

                return (
                  <Fragment key={entry.id}>
                    <tr
                      onClick={() => setExpandedId(isExpanded ? null : entry.id)}
                      className="cursor-pointer transition hover:bg-white/[0.03]"
                    >
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-slate-300">
                        {formatDateTime(entry.created_at)}
                      </td>
                      <td className="px-4 py-3">
                        <span className="inline-block rounded-lg border border-white/10 bg-slate-950/60 px-2 py-0.5 font-mono text-[11px] text-sky-100">
                          {entry.event_type}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span className={`inline-block rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-[0.12em] ${badgeClass}`}>
                          {entry.outcome}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-200">
                        {entry.actor_email_masked || 'anonymous'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-slate-400">
                        {entry.ip_address || '—'}
                      </td>
                      <td className="max-w-[200px] truncate px-4 py-3 font-mono text-slate-400" title={entry.path}>
                        {entry.path || '—'}
                      </td>
                      <td className="px-3 py-3 text-right text-slate-400">
                        {isExpanded ? <ChevronUp className="ml-auto h-4 w-4" /> : <ChevronDown className="ml-auto h-4 w-4" />}
                      </td>
                    </tr>
                    {isExpanded && (
                      <tr className="bg-slate-950/60">
                        <td colSpan={7} className="px-4 py-4">
                          <div className="grid gap-3 md:grid-cols-2">
                            <div className="space-y-1.5 text-xs text-slate-300">
                              <p><span className="font-semibold text-slate-100">Log ID:</span> <code className="text-slate-400">{entry.id}</code></p>
                              <p><span className="font-semibold text-slate-100">User ID:</span> <code className="text-slate-400">{entry.user_id || 'None'}</code></p>
                              <p><span className="font-semibold text-slate-100">User Agent:</span> <span className="text-slate-400">{entry.user_agent || '—'}</span></p>
                            </div>
                            <div>
                              <p className="mb-1 text-xs font-semibold text-slate-100">Metadata</p>
                              <pre className="max-h-40 overflow-auto rounded-xl border border-white/10 bg-slate-950 p-3 font-mono text-[11px] text-sky-100">
                                {JSON.stringify(entry.metadata || {}, null, 2)}
                              </pre>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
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
