import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Menu, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { AppSidebar } from './AppSidebar';

const STORAGE_KEY = 'studentrank_sidebar_collapsed';

const ADMIN_TAB_LABELS: Record<string, string> = {
  directory: 'Student directory',
  scoring: 'Scoring formula',
  analytics: 'Analytics & insights',
  triage: 'AI triage queue',
};

function getWorkspaceBreadcrumb(pathname: string, search: string): string[] {
  if (pathname === '/') {
    return ['Overview'];
  }
  if (pathname === '/login') {
    return ['Sign in'];
  }
  if (pathname === '/register') {
    return ['Create profile'];
  }
  if (pathname.startsWith('/auth/callback/github')) {
    return ['My Profile', 'GitHub connect'];
  }
  if (pathname.startsWith('/leaderboard')) {
    return ['Leaderboard'];
  }
  if (pathname === '/student/platforms') {
    return ['My Profile', 'Connected platforms'];
  }
  if (pathname === '/student/breakdown') {
    return ['My Profile', 'Score composition'];
  }
  if (pathname.startsWith('/student')) {
    return ['My Profile', 'Portfolio'];
  }
  if (pathname.startsWith('/admin/export')) {
    return ['Admin', 'Export CSV'];
  }
  if (pathname.startsWith('/admin')) {
    const tab = new URLSearchParams(search).get('tab') || 'directory';
    return ['Admin', ADMIN_TAB_LABELS[tab] || 'Student directory'];
  }
  return ['Workspace'];
}

interface AppShellProps {
  children: React.ReactNode;
}

/**
 * Workspace shell providing the collapsible left sidebar, slim top breadcrumb bar,
 * and full-height scrollable content area.
 */
export const AppShell: React.FC<AppShellProps> = ({ children }) => {
  const location = useLocation();
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleToggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(STORAGE_KEY, String(next));
      } catch {
        // Ignore storage errors in restricted environments.
      }
      return next;
    });
  };

  const handleCloseMobile = useCallback(() => {
    setMobileOpen(false);
  }, []);

  useEffect(() => {
    if (!mobileOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMobileOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [mobileOpen]);

  const breadcrumb = useMemo(
    () => getWorkspaceBreadcrumb(location.pathname, location.search),
    [location.pathname, location.search]
  );

  return (
    <div className="min-h-screen bg-canvas-soft flex font-sans">
      <AppSidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onCloseMobile={handleCloseMobile}
      />

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 flex h-12 shrink-0 items-center justify-between gap-3 border-b border-hairline bg-surface/95 px-4 sm:px-6 backdrop-blur">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={handleToggleCollapsed}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-pressed={collapsed}
              title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              className="hidden lg:inline-flex h-8 w-8 items-center justify-center rounded-md border border-hairline bg-surface text-ink-secondary hover:bg-canvas-soft hover:text-ink transition-colors duration-150 cursor-pointer"
            >
              {collapsed ? (
                <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
              ) : (
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
              )}
            </button>

            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={mobileOpen}
              className="lg:hidden inline-flex h-8 w-8 items-center justify-center rounded-md border border-hairline bg-surface text-ink-secondary hover:bg-canvas-soft hover:text-ink transition-colors duration-150"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>

            <nav
              aria-label="Breadcrumb"
              className="flex items-center gap-1.5 text-sm min-w-0"
            >
              {breadcrumb.map((part, idx) => {
                const isLast = idx === breadcrumb.length - 1;
                return (
                  <React.Fragment key={part}>
                    {idx > 0 && (
                      <span aria-hidden="true" className="text-ink-faint">
                        /
                      </span>
                    )}
                    <span
                      className={`truncate ${
                        isLast ? 'font-medium text-ink' : 'text-ink-muted'
                      }`}
                    >
                      {part}
                    </span>
                  </React.Fragment>
                );
              })}
            </nav>
          </div>
        </header>

        <main className="flex-1 min-w-0">{children}</main>
      </div>
    </div>
  );
};
