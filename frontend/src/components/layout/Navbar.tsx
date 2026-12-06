import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { LogOut, Menu, Shield, UserCircle, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { BrandLogo } from './BrandLogo';

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const handleLogout = () => {
    setMobileMenuOpen(false);
    logout();
    navigate('/login');
  };

  const navLinks: Array<{ to: string; label: string }> = [
    { to: '/', label: 'Overview' },
    { to: '/leaderboard', label: 'Leaderboard' },
    ...(user?.role === 'student' ? [{ to: '/student', label: 'My Profile' }] : []),
    ...(user?.role === 'admin'
      ? [
          { to: '/admin', label: 'Admin' },
          { to: '/admin/export', label: 'Export' },
        ]
      : []),
  ];

  const isActive = (path: string) =>
    path === '/' || path === '/admin'
      ? location.pathname === path
      : location.pathname.startsWith(path);

  return (
    <nav
      aria-label="Primary navigation"
      className="sticky top-0 z-40 w-full bg-surface border-b border-hairline"
    >
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
        {/* Left: Brand */}
        <Link
          to="/"
          className="rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        >
          <BrandLogo />
        </Link>

        {/* Center: Desktop Navigation Links */}
        <div className="hidden md:flex items-center gap-6 text-sm">
          {navLinks.map((item) => {
            const active = isActive(item.to);
            return (
              <Link
                key={item.to}
                to={item.to}
                aria-current={active ? 'page' : undefined}
                className={`py-1 transition-colors duration-150 ${
                  active
                    ? 'font-medium text-primary'
                    : 'text-ink-secondary hover:text-ink'
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </div>

        {/* Right: Desktop Auth Actions & Mobile Menu Toggle */}
        <div className="flex items-center gap-2.5">
          {user ? (
            <div className="hidden md:flex items-center gap-2.5">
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
              <span className="hidden lg:inline text-[13px] text-ink-muted max-w-[160px] truncate">
                {user.email}
              </span>
              <Button
                variant="ghost"
                size="sm"
                onClick={handleLogout}
                aria-label="Sign out"
                title="Sign out"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                <span className="sr-only sm:not-sr-only">Sign out</span>
              </Button>
            </div>
          ) : (
            <div className="hidden md:flex items-center gap-2">
              <Link to="/login">
                <Button variant="utility" size="sm">
                  Sign in
                </Button>
              </Link>
              <Link to="/register">
                <Button variant="primary" size="sm">
                  Create profile
                </Button>
              </Link>
            </div>
          )}

          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-nav-menu"
            aria-label={
              mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'
            }
            className="md:hidden inline-flex h-9 w-9 items-center justify-center rounded-md border border-hairline bg-surface text-ink-secondary hover:text-ink hover:bg-canvas-soft transition-colors duration-150"
          >
            {mobileMenuOpen ? (
              <X className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Menu className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div
          id="mobile-nav-menu"
          className="md:hidden border-t border-hairline bg-surface px-4 py-3 space-y-3"
        >
          <div className="flex flex-col space-y-1">
            {navLinks.map((item) => {
              const active = isActive(item.to);
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  aria-current={active ? 'page' : undefined}
                  onClick={() => setMobileMenuOpen(false)}
                  className={`rounded-md px-3 py-2 text-sm transition-colors duration-150 ${
                    active
                      ? 'bg-canvas-soft font-medium text-primary'
                      : 'text-ink-secondary hover:bg-canvas-soft hover:text-ink'
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>

          <div className="border-t border-hairline pt-3">
            {user ? (
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 min-w-0">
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
                  <span className="text-[13px] text-ink-muted truncate">
                    {user.email}
                  </span>
                </div>
                <Button variant="utility" size="sm" onClick={handleLogout}>
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Sign out</span>
                </Button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  to="/login"
                  className="flex-1"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  <Button variant="utility" size="md" className="w-full">
                    Sign in
                  </Button>
                </Link>
                <Link
                  to="/register"
                  className="flex-1"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  <Button variant="primary" size="md" className="w-full">
                    Create profile
                  </Button>
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </nav>
  );
};
