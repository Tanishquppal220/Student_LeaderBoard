import React, { useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  ChevronDown,
  ChevronRight,
  FileSpreadsheet,
  Home,
  LayoutGrid,
  Link2,
  LogOut,
  PieChart,
  Shield,
  ShieldAlert,
  Sliders,
  Trophy,
  UserCircle,
  Users,
  X,
  type LucideIcon,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { BrandLogo } from './BrandLogo';

interface SidebarLeafItem {
  to: string;
  label: string;
  icon: LucideIcon;
  matchExact?: boolean;
  queryTab?: string;
}

interface SidebarGroup {
  id: 'student' | 'admin';
  label: string;
  basePath: string;
  defaultTo: string;
  icon: LucideIcon;
  children: SidebarLeafItem[];
}

interface AppSidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

/**
 * Collapsible workspace sidebar with auto-expanding active section trees
 * for student profile sub-views and admin governance views.
 */
export const AppSidebar: React.FC<AppSidebarProps> = ({
  collapsed,
  mobileOpen,
  onCloseMobile,
}) => {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const searchParams = useMemo(
    () => new URLSearchParams(location.search),
    [location.search]
  );

  const primaryLinks: SidebarLeafItem[] = useMemo(
    () => [
      { to: '/', label: 'Overview', icon: Home, matchExact: true },
      { to: '/leaderboard', label: 'Leaderboard', icon: Trophy },
    ],
    []
  );

  const groups: SidebarGroup[] = useMemo(() => {
    const items: SidebarGroup[] = [];

    if (user?.role === 'student') {
      items.push({
        id: 'student',
        label: 'My Profile',
        basePath: '/student',
        defaultTo: '/student',
        icon: UserCircle,
        children: [
          {
            to: '/student',
            label: 'Portfolio',
            icon: LayoutGrid,
            matchExact: true,
          },
          {
            to: '/student/platforms',
            label: 'Connected platforms',
            icon: Link2,
          },
          {
            to: '/student/breakdown',
            label: 'Score composition',
            icon: PieChart,
          },
        ],
      });
    }

    if (user?.role === 'admin') {
      items.push({
        id: 'admin',
        label: 'Admin',
        basePath: '/admin',
        defaultTo: '/admin?tab=directory',
        icon: Shield,
        children: [
          {
            to: '/admin?tab=directory',
            label: 'Student directory',
            icon: Users,
            queryTab: 'directory',
          },
          {
            to: '/admin?tab=scoring',
            label: 'Scoring formula',
            icon: Sliders,
            queryTab: 'scoring',
          },
          {
            to: '/admin?tab=analytics',
            label: 'Analytics & insights',
            icon: BarChart3,
            queryTab: 'analytics',
          },
          {
            to: '/admin?tab=triage',
            label: 'AI triage queue',
            icon: ShieldAlert,
            queryTab: 'triage',
          },
          {
            to: '/admin/export',
            label: 'Export CSV',
            icon: FileSpreadsheet,
          },
        ],
      });
    }

    return items;
  }, [user?.role]);

  const [expandedGroups, setExpandedGroups] = useState<Record<string, boolean>>(() => ({
    student: location.pathname.startsWith('/student'),
    admin: location.pathname.startsWith('/admin'),
  }));

  // Auto-expand whichever workspace section owns the active route.
  useEffect(() => {
    setExpandedGroups((prev) => {
      const next = { ...prev };
      if (location.pathname.startsWith('/student')) {
        next.student = true;
      }
      if (location.pathname.startsWith('/admin')) {
        next.admin = true;
      }
      return next;
    });
  }, [location.pathname]);

  // Close mobile drawer automatically on route navigation.
  useEffect(() => {
    onCloseMobile();
  }, [location.pathname, location.search, onCloseMobile]);

  const toggleGroup = (id: string) => {
    setExpandedGroups((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const isLeafActive = (item: SidebarLeafItem): boolean => {
    if (item.queryTab) {
      if (location.pathname !== '/admin') return false;
      const currentTab = searchParams.get('tab') || 'directory';
      return currentTab === item.queryTab;
    }
    if (item.matchExact) {
      return location.pathname === item.to;
    }
    return location.pathname.startsWith(item.to);
  };

  const handleLogout = () => {
    onCloseMobile();
    logout();
    navigate('/login');
  };

  const renderSidebarBody = (isRailCollapsed: boolean, showMobileClose: boolean) => (
    <div className="flex h-full flex-col bg-surface border-r border-hairline">
      {/* Brand header */}
      <div
        className={`flex h-12 shrink-0 items-center border-b border-hairline ${
          isRailCollapsed ? 'justify-center px-2' : 'justify-between px-4'
        }`}
      >
        <Link
          to="/"
          title="StudentRank Overview"
          className="rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        >
          <BrandLogo showWordmark={!isRailCollapsed} />
        </Link>

        {showMobileClose && (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close sidebar"
            className="lg:hidden inline-flex h-8 w-8 items-center justify-center rounded-md text-ink-secondary hover:bg-canvas-soft hover:text-ink transition-colors duration-150"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Scrollable Navigation Links */}
      <nav
        aria-label="Workspace navigation"
        className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4"
      >
        {/* Top-level destination links */}
        <div className="space-y-0.5">
          {primaryLinks.map((item) => {
            const Icon = item.icon;
            const active = isLeafActive(item);
            return (
              <Link
                key={item.to}
                to={item.to}
                title={isRailCollapsed ? item.label : undefined}
                aria-current={active ? 'page' : undefined}
                className={`flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] transition-colors duration-150 ${
                  isRailCollapsed ? 'justify-center px-2' : ''
                } ${
                  active
                    ? 'bg-primary/10 text-primary font-medium'
                    : 'text-ink-secondary hover:bg-canvas-soft hover:text-ink'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!isRailCollapsed && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
        </div>

        {/* Collapsible Section Groups */}
        {groups.map((group) => {
          const GroupIcon = group.icon;
          const groupActive = location.pathname.startsWith(group.basePath);
          const isOpen = Boolean(expandedGroups[group.id]);

          if (isRailCollapsed) {
            return (
              <div key={group.id} className="pt-2 border-t border-hairline">
                <Link
                  to={group.defaultTo}
                  title={group.label}
                  aria-current={groupActive ? 'page' : undefined}
                  className={`flex items-center justify-center rounded-md p-2 transition-colors duration-150 ${
                    groupActive
                      ? 'bg-primary/10 text-primary'
                      : 'text-ink-secondary hover:bg-canvas-soft hover:text-ink'
                  }`}
                >
                  <GroupIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
                </Link>
              </div>
            );
          }

          return (
            <div key={group.id} className="pt-3 border-t border-hairline">
              <div className="flex items-center justify-between gap-1">
                <Link
                  to={group.defaultTo}
                  onClick={() =>
                    setExpandedGroups((prev) => ({ ...prev, [group.id]: true }))
                  }
                  className={`flex flex-1 min-w-0 items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] font-medium transition-colors duration-150 ${
                    groupActive
                      ? 'text-ink'
                      : 'text-ink-secondary hover:bg-canvas-soft hover:text-ink'
                  }`}
                >
                  <GroupIcon
                    className={`h-4 w-4 shrink-0 ${
                      groupActive ? 'text-primary' : 'text-ink-muted'
                    }`}
                    aria-hidden="true"
                  />
                  <span className="truncate">{group.label}</span>
                </Link>

                <button
                  type="button"
                  onClick={() => toggleGroup(group.id)}
                  aria-expanded={isOpen}
                  aria-controls={`sidebar-group-${group.id}`}
                  aria-label={`${isOpen ? 'Collapse' : 'Expand'} ${group.label} section`}
                  className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-ink-muted hover:bg-canvas-soft hover:text-ink transition-colors duration-150 cursor-pointer"
                >
                  {isOpen ? (
                    <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                  ) : (
                    <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                </button>
              </div>

              {isOpen && (
                <div
                  id={`sidebar-group-${group.id}`}
                  className="mt-1 ml-3.5 pl-2.5 border-l border-hairline space-y-0.5"
                >
                  {group.children.map((child) => {
                    const ChildIcon = child.icon;
                    const active = isLeafActive(child);
                    return (
                      <Link
                        key={child.to}
                        to={child.to}
                        aria-current={active ? 'page' : undefined}
                        className={`flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] transition-colors duration-150 ${
                          active
                            ? 'bg-primary/10 text-primary font-medium'
                            : 'text-ink-secondary hover:bg-canvas-soft hover:text-ink'
                        }`}
                      >
                        <ChildIcon
                          className="h-3.5 w-3.5 shrink-0"
                          aria-hidden="true"
                        />
                        <span className="truncate">{child.label}</span>
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </nav>

      {/* Account / Auth Footer */}
      <div className="shrink-0 border-t border-hairline p-2.5">
        {user ? (
          isRailCollapsed ? (
            <div className="flex flex-col items-center gap-2">
              <button
                type="button"
                onClick={handleLogout}
                title={`Sign out (${user.email})`}
                aria-label="Sign out"
                className="inline-flex h-9 w-9 items-center justify-center rounded-md text-ink-secondary hover:bg-canvas-soft hover:text-ink transition-colors duration-150 cursor-pointer"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          ) : (
            <div className="space-y-2.5 rounded-md bg-canvas-soft border border-hairline p-2.5">
              <div className="flex items-center justify-between gap-2">
                {user.role === 'admin' ? (
                  <Badge variant="indigo">
                    <Shield className="h-3 w-3" aria-hidden="true" />
                    <span>Admin</span>
                  </Badge>
                ) : (
                  <Badge variant="sky">
                    <UserCircle className="h-3 w-3" aria-hidden="true" />
                    <span>Student</span>
                  </Badge>
                )}
              </div>
              <p className="text-xs text-ink-muted truncate" title={user.email}>
                {user.email}
              </p>
              <Button
                variant="utility"
                size="sm"
                className="w-full"
                onClick={handleLogout}
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Sign out</span>
              </Button>
            </div>
          )
        ) : isRailCollapsed ? (
          <Link
            to="/login"
            title="Sign in"
            aria-label="Sign in"
            className="flex h-9 w-full items-center justify-center rounded-md text-primary hover:bg-canvas-soft transition-colors duration-150"
          >
            <UserCircle className="h-4 w-4" aria-hidden="true" />
          </Link>
        ) : (
          <div className="space-y-1.5">
            <Link to="/login" className="block">
              <Button
                variant="utility"
                size="sm"
                className={`w-full ${
                  location.pathname === '/login'
                    ? 'border-primary/40 bg-primary/10 text-primary'
                    : ''
                }`}
              >
                Sign in
              </Button>
            </Link>
            <Link to="/register" className="block">
              <Button
                variant="primary"
                size="sm"
                className={`w-full ${
                  location.pathname === '/register' ? 'ring-2 ring-primary/25' : ''
                }`}
              >
                Create profile
              </Button>
            </Link>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sticky Sidebar */}
      <aside
        aria-label="Application sidebar"
        className={`hidden lg:block shrink-0 sticky top-0 h-screen transition-[width] duration-200 ease-out ${
          collapsed ? 'w-16' : 'w-60'
        }`}
      >
        {renderSidebarBody(collapsed, false)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden flex"
          role="dialog"
          aria-modal="true"
          aria-label="Navigation menu"
        >
          <div
            className="fixed inset-0 bg-ink/30 backdrop-blur-[1px]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-68 max-w-[85vw] h-full shadow-level-2">
            {renderSidebarBody(false, true)}
          </aside>
        </div>
      )}
    </>
  );
};
