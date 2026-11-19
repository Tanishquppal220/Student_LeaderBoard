import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { Award, LogOut, UserCircle, Shield, Activity, Trophy } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { checkHealth } from '../../api/client';

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [isApiAlive, setIsApiAlive] = useState<boolean | null>(null);

  useEffect(() => {
    checkHealth()
      .then(() => setIsApiAlive(true))
      .catch(() => setIsApiAlive(false));
  }, [location.pathname]);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <nav className="sticky top-0 z-40 w-full border-b border-hairline bg-surface/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8 h-14">
        {/* Left: Brand */}
        <Link to="/" className="flex items-center space-x-2.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-canvas-soft border border-hairline text-ink">
            <Award className="h-4 w-4 text-primary" />
          </div>
          <span className="font-bold text-base tracking-tight text-ink">
            Student<span className="text-primary font-normal">Rank</span>
          </span>
        </Link>

        {/* Center: Navigation Links */}
        <div className="hidden md:flex items-center space-x-6 text-sm">
          <Link
            to="/"
            className={`transition-colors ${
              location.pathname === '/'
                ? 'font-semibold text-primary'
                : 'text-ink-secondary hover:text-ink'
            }`}
          >
            Overview
          </Link>
          <Link
            to="/leaderboard"
            className={`flex items-center space-x-1 transition-colors ${
              location.pathname === '/leaderboard'
                ? 'font-semibold text-primary'
                : 'text-ink-secondary hover:text-ink'
            }`}
          >
            <Trophy className="h-3.5 w-3.5 text-amber-500" />
            <span>Leaderboard</span>
          </Link>
          {user?.role === 'student' && (
            <Link
              to="/student"
              className={`transition-colors ${
                location.pathname === '/student'
                  ? 'font-semibold text-primary'
                  : 'text-ink-secondary hover:text-ink'
              }`}
            >
              My Profile & Achievements
            </Link>
          )}
          {user?.role === 'admin' && (
            <Link
              to="/admin"
              className={`transition-colors ${
                location.pathname === '/admin'
                  ? 'font-semibold text-primary'
                  : 'text-ink-secondary hover:text-ink'
              }`}
            >
              Admin Governance
            </Link>
          )}
        </div>

        {/* Right: Status & User Info / CTAs */}
        <div className="flex items-center space-x-3">
          {/* Live API Health indicator */}
          <div
            title={
              isApiAlive === true
                ? 'Backend Connected'
                : isApiAlive === false
                  ? 'Backend Offline'
                  : 'Connecting...'
            }
            className="hidden sm:flex items-center space-x-1 px-2 py-0.5 rounded-full bg-canvas-soft border border-hairline text-xs"
          >
            <Activity
              className={`h-3 w-3 ${isApiAlive ? 'text-sticker-green animate-pulse' : 'text-red-500'}`}
            />
            <span className="text-ink-muted text-[11px]">
              {isApiAlive ? 'Live API' : isApiAlive === false ? 'Offline' : 'Checking'}
            </span>
          </div>

          {user ? (
            <div className="flex items-center space-x-2.5">
              <div className="flex items-center space-x-1.5 pl-2">
                {user.role === 'admin' ? (
                  <Badge variant="indigo" className="space-x-1">
                    <Shield className="h-3 w-3 inline" />
                    <span>Admin</span>
                  </Badge>
                ) : (
                  <Badge variant="sky" className="space-x-1">
                    <UserCircle className="h-3 w-3 inline" />
                    <span>Student</span>
                  </Badge>
                )}
                <span className="hidden lg:inline text-xs font-medium text-ink-secondary max-w-[140px] truncate">
                  {user.email}
                </span>
              </div>
              <Button variant="ghost" size="sm" onClick={handleLogout} title="Sign Out">
                <LogOut className="h-4 w-4 text-ink-muted hover:text-ink" />
              </Button>
            </div>
          ) : (
            <div className="flex items-center space-x-2">
              <Link to="/login">
                <Button variant="utility" size="sm">
                  Sign In
                </Button>
              </Link>
              <Link to="/register">
                <Button variant="primary" size="sm">
                  Register
                </Button>
              </Link>
            </div>
          )}
        </div>
      </div>
    </nav>
  );
};
