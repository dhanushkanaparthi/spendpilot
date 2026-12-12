import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Building2,
  FileText,
  CheckSquare,
  Receipt,
  History,
  Plug,
  LogOut,
  ChevronLeft,
  ChevronRight,
  Menu,
  X,
} from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { BrandLogo } from '@/components/BrandLogo';
import { RoleBadge } from '@/components/ui';
import { cn } from '@/lib/utils';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/departments', label: 'Departments & Budgets', icon: Building2 },
  { to: '/purchase-requests', label: 'Purchase Requests', icon: FileText },
  { to: '/approvals', label: 'Approval Center', icon: CheckSquare },
  { to: '/purchase-orders', label: 'Purchase Orders', icon: Receipt },
  { to: '/audit-logs', label: 'Audit Logs', icon: History },
  { to: '/mcp', label: 'MCP Integration', icon: Plug },
];

export function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const sidebarContent = (isMobile = false) => (
    <div className="flex h-full flex-col bg-navy-900 text-slate-300">
      <div
        className={cn(
          'flex h-16 items-center border-b border-white/10 px-4 shrink-0',
          collapsed && !isMobile ? 'justify-center px-2' : 'justify-between',
        )}
      >
        <BrandLogo collapsed={collapsed && !isMobile} light />
        {isMobile && (
          <button
            onClick={() => setMobileOpen(false)}
            className="text-slate-400 hover:text-white p-1"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto py-4 px-2.5 space-y-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            title={collapsed && !isMobile ? label : undefined}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
                isActive
                  ? 'bg-white/10 text-white'
                  : 'text-slate-300 hover:bg-white/5 hover:text-white',
                collapsed && !isMobile && 'justify-center px-2',
              )
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            {(!collapsed || isMobile) && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-white/10 p-3 space-y-2 shrink-0">
        {(!collapsed || isMobile) && user && (
          <div className="px-2 py-1.5">
            <p className="text-xs font-semibold text-white truncate">{user.full_name}</p>
            <p className="text-[11px] text-slate-400 truncate mb-1.5">{user.email}</p>
            <RoleBadge role={user.role} />
          </div>
        )}
        <button
          onClick={handleLogout}
          className={cn(
            'flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-slate-300 hover:bg-white/5 hover:text-white transition-colors',
            collapsed && !isMobile && 'justify-center px-2',
          )}
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {(!collapsed || isMobile) && <span>Sign out</span>}
        </button>

        {!isMobile && (
          <button
            onClick={() => setCollapsed((v) => !v)}
            className="flex w-full items-center justify-center rounded-md py-1.5 text-slate-400 hover:bg-white/5 hover:text-white transition-colors"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop sidebar */}
      <aside
        className={cn(
          'hidden lg:block shrink-0 transition-all duration-200 border-r border-slate-200',
          collapsed ? 'w-[68px]' : 'w-60',
        )}
      >
        <div className="sticky top-0 h-screen">{sidebarContent(false)}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-64 max-w-[80vw] h-full z-10 shadow-xl">
            {sidebarContent(true)}
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar (mobile hamburger + subtle context) */}
        <header className="sticky top-0 z-30 h-14 bg-white border-b border-slate-200 px-4 lg:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-md text-slate-600 hover:bg-slate-100"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="lg:hidden">
              <BrandLogo />
            </div>
            <p className="hidden lg:block text-xs text-slate-500">
              Intelligent Procurement. Controlled Spending.
            </p>
          </div>
          {user && (
            <div className="flex items-center gap-2.5">
              <span className="hidden sm:inline text-xs font-medium text-slate-700">
                {user.full_name}
              </span>
              <RoleBadge role={user.role} />
            </div>
          )}
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
