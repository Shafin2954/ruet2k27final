import {
  Activity,
  BookOpenText,
  Building2,
  Coins,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Megaphone,
  ShieldCheck,
  Snowflake,
  Workflow,
} from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { Logo } from '@/components/logo'
import { Button } from '@/components/ui/button'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

const BANK_PAGES = [
  { to: '/cases', label: 'Cases', icon: ListChecks },
  { to: '/freezes', label: 'Freezes', icon: Snowflake },
  { to: '/notices', label: 'Notices', icon: Megaphone },
  { to: '/documents', label: 'Documents', icon: BookOpenText },
  { to: '/p', label: 'How it works', icon: Workflow },
]

const ADMIN_PAGES = [
  { to: '/overview', label: 'Overview', icon: LayoutDashboard },
  { to: '/banks', label: 'Banks', icon: Building2 },
  { to: '/cases', label: 'Cases', icon: ListChecks },
  { to: '/activity', label: 'Activity', icon: Activity },
  { to: '/costs', label: 'AI costs', icon: Coins },
  { to: '/security', label: 'Security', icon: ShieldCheck },
  { to: '/documents', label: 'Documents', icon: BookOpenText },
  { to: '/p', label: 'How it works', icon: Workflow },
]

export function Shell() {
  const { me, auth } = useSession()
  const pages = me?.role === 'ADMIN' ? ADMIN_PAGES : BANK_PAGES
  return (
    <div className="min-h-svh lg:grid lg:grid-cols-[15rem_1fr]">
      <aside className="flex flex-col bg-ink text-ink-foreground lg:sticky lg:top-0 lg:h-svh">
        <div className="flex items-center justify-between px-5 py-4 lg:py-6">
          <Logo />
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-col lg:overflow-visible">
          {pages.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  'flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-ink-foreground/70 transition-colors hover:bg-white/5 hover:text-ink-foreground focus-visible:outline-2 focus-visible:outline-gold',
                  isActive && 'bg-white/10 font-medium text-ink-foreground',
                )
              }
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto hidden border-t border-white/10 px-5 py-4 text-sm lg:block">
          <p className="font-medium">{me?.bank_name ?? 'Administrator'}</p>
          <p className="truncate text-xs text-ink-foreground/60">{me?.email}</p>
          <Button
            variant="ghost"
            size="sm"
            className="mt-3 -ml-2.5 text-ink-foreground/70 hover:bg-white/10 hover:text-ink-foreground"
            onClick={() => void auth.auth.signOut()}
          >
            <LogOut aria-hidden /> Sign out
          </Button>
        </div>
      </aside>
      <main className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-8 sm:py-10">
        <Outlet />
        <Button
          variant="outline"
          size="sm"
          className="mt-10 lg:hidden"
          onClick={() => void auth.auth.signOut()}
        >
          <LogOut aria-hidden /> Sign out
        </Button>
      </main>
    </div>
  )
}
