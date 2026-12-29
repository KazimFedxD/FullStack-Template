import { Link, NavLink } from 'react-router-dom';
import { Shield } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';

const NAV_LINKS = [
  { to: '/login', label: 'Login' },
  { to: '/register', label: 'Register' },
  { to: '/verify', label: 'Verify' },
  { to: '/forgot-password', label: 'Forgot Password' },
  { to: '/profile', label: 'Profile' },
];

export default function TopNav({ brand = 'FullStack Template' }) {
  const { isAdmin } = useAuth();

  return (
    <header className="flex flex-wrap items-center justify-between gap-3 rounded-full border border-white/10 bg-white/5 px-5 py-3 backdrop-blur-xl">
      <Link to="/" className="text-sm font-semibold uppercase tracking-[0.25em] text-slate-200 transition hover:text-white">
        {brand}
      </Link>
      <nav className="flex flex-wrap items-center gap-3 text-sm text-slate-300">
        {NAV_LINKS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `transition hover:text-white ${isActive ? 'font-medium text-white' : ''}`
            }
          >
            {item.label}
          </NavLink>
        ))}
        {isAdmin && (
          <NavLink
            to="/admin"
            className={({ isActive }) =>
              `inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.16em] transition ${
                isActive
                  ? 'border-sky-400/50 bg-sky-400/20 text-sky-100'
                  : 'border-sky-400/25 bg-sky-400/10 text-sky-200 hover:border-sky-400/45 hover:bg-sky-400/20 hover:text-white'
              }`
            }
          >
            <Shield className="h-3.5 w-3.5" />
            Admin
          </NavLink>
        )}
      </nav>
    </header>
  );
}
