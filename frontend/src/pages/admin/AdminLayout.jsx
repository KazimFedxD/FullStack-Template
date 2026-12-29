import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { ScrollText, ShieldCheck, Users } from 'lucide-react';
import TopNav from '../../components/TopNav';
import { useAuth } from '../../contexts/AuthContext';

const ADMIN_NAV_GROUPS = [
  {
    heading: 'Models',
    items: [
      {
        to: '/admin',
        label: 'Users',
        description: 'Auth accounts & roles',
        icon: Users,
        end: true,
        matchPaths: ['/admin', '/admin/users'],
      },
    ],
  },
  {
    heading: 'Monitoring',
    items: [
      {
        to: '/admin/logs',
        label: 'Audit Logs',
        description: 'Security & auth trail',
        icon: ScrollText,
        end: false,
      },
    ],
  },
];

export default function AdminLayout() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const roleLabel = user?.is_superuser ? 'Superuser' : 'Staff';

  return (
    <div className="min-h-screen bg-[radial-gradient(circle_at_top_left,_rgba(14,165,233,0.16),_transparent_30%),radial-gradient(circle_at_bottom_right,_rgba(16,185,129,0.12),_transparent_30%),linear-gradient(145deg,_#020617_0%,_#06101f_50%,_#020617_100%)] px-4 py-6 text-slate-100">
      <div className="mx-auto flex min-h-[calc(100vh-3rem)] w-full max-w-7xl flex-col gap-6">
        <TopNav />

        <div className="grid flex-1 gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
          <aside className="flex flex-col gap-6 rounded-[1.75rem] border border-white/10 bg-white/[0.04] p-5 shadow-2xl shadow-slate-950/30 backdrop-blur-xl">
            <div className="rounded-2xl border border-white/10 bg-slate-950/50 p-4">
              <div className="flex items-center gap-2.5">
                <div className="rounded-xl border border-sky-400/30 bg-sky-400/15 p-2 text-sky-200">
                  <ShieldCheck className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-semibold uppercase tracking-[0.22em] text-sky-200">Admin Console</p>
                  <p className="truncate text-xs text-slate-400">{user?.email || 'Verified session'}</p>
                </div>
              </div>
              <div className="mt-3 inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-400/10 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-[0.16em] text-emerald-200">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                {roleLabel}
              </div>
            </div>

            <nav className="flex flex-col gap-5" aria-label="Admin sections">
              {ADMIN_NAV_GROUPS.map((group) => (
                <div key={group.heading} className="space-y-2">
                  <p className="px-2 text-[11px] font-semibold uppercase tracking-[0.24em] text-slate-400">
                    {group.heading}
                  </p>
                  <div className="flex flex-row gap-2 overflow-x-auto lg:flex-col">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      return (
                        <NavLink
                          key={item.to}
                          to={item.to}
                          end={item.end}
                          className={({ isActive }) => {
                            const active =
                              isActive ||
                              (item.matchPaths && item.matchPaths.includes(pathname));
                            return `group flex shrink-0 items-center gap-3 rounded-2xl border px-3.5 py-3 transition ${
                              active
                                ? 'border-sky-400/40 bg-sky-400/15 text-white shadow-lg shadow-sky-950/20'
                                : 'border-transparent bg-slate-950/25 text-slate-300 hover:border-white/10 hover:bg-white/[0.06] hover:text-white'
                            }`;
                          }}
                        >
                          <Icon className="h-4 w-4 shrink-0 text-sky-300" />
                          <div className="min-w-0">
                            <p className="text-sm font-medium leading-tight">{item.label}</p>
                            <p className="hidden text-xs text-slate-400 lg:block">{item.description}</p>
                          </div>
                        </NavLink>
                      );
                    })}
                  </div>
                </div>
              ))}
            </nav>
          </aside>

          <main className="min-w-0 rounded-[1.75rem] border border-white/10 bg-slate-950/55 p-5 shadow-2xl shadow-slate-950/30 backdrop-blur-xl md:p-6">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
}
