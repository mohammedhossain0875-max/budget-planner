import { NavLink, Outlet } from 'react-router'
import { useMe } from '../api/hooks'
import { useAuth } from '../auth/context'
import { Logo } from './Logo'

const links = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/accounts', label: 'Accounts', end: false },
  { to: '/transactions', label: 'Transactions', end: false },
  { to: '/budgets', label: 'Budgets', end: false },
  { to: '/forecast', label: 'Forecast', end: false },
  { to: '/transfers', label: 'Transfers', end: false },
  { to: '/rates', label: 'Rates', end: false },
]

export function Layout() {
  const { logout } = useAuth()
  const me = useMe()

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Logo />
          <nav className="order-last -mx-1 flex w-full gap-1 overflow-x-auto sm:order-none sm:w-auto">
            {links.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.end}
                className={({ isActive }) =>
                  `rounded-lg px-3 py-1.5 text-sm font-medium ${
                    isActive ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-100'
                  }`
                }
              >
                {link.label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            {me.data && (
              <span className="hidden text-slate-500 xl:inline">
                {me.data.email} · {me.data.home_currency} → {me.data.local_currency}
              </span>
            )}
            <button onClick={logout} className="rounded-lg px-3 py-1.5 font-medium text-slate-600 hover:bg-slate-100">
              Log out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
