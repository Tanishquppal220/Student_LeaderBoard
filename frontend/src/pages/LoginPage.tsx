import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { Award, ArrowRight, Shield, User as UserIcon } from 'lucide-react';
import { getAuthConfig } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';

const getInitialDemoAccountsEnabled = (): boolean => {
  const buildEnv = (import.meta.env.VITE_ENVIRONMENT || '').trim().toLowerCase();
  if (buildEnv === 'production') {
    return false;
  }
  return buildEnv === 'development';
};

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const { success, error } = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [demoAccountsEnabled, setDemoAccountsEnabled] = useState<boolean>(
    getInitialDemoAccountsEnabled
  );

  useEffect(() => {
    let isMounted = true;
    getAuthConfig()
      .then((config) => {
        if (!isMounted) return;
        setDemoAccountsEnabled(
          Boolean(config.demo_accounts_enabled && !config.is_production)
        );
      })
      .catch(() => {
        if (!isMounted) return;
        setDemoAccountsEnabled(getInitialDemoAccountsEnabled());
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) {
      error('Please enter both email and password.');
      return;
    }

    setIsLoading(true);
    try {
      const loggedInUser = await login(email, password);
      success(`Welcome back, ${loggedInUser.email}!`);

      const from = (location.state as { from?: { pathname: string } })?.from?.pathname;
      if (from) {
        navigate(from, { replace: true });
      } else if (loggedInUser.role === 'admin') {
        navigate('/admin', { replace: true });
      } else {
        navigate('/student', { replace: true });
      }
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      error(axiosErr.response?.data?.detail || 'Invalid email or password.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleFillDemo = (type: 'student' | 'admin') => {
    if (!demoAccountsEnabled) return;
    if (type === 'student') {
      setEmail('demo_student@university.edu');
      setPassword('SecurePassword123!');
    } else {
      setEmail('admin@university.edu');
      setPassword('AdminSecretPassword123!');
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-3.5rem)] items-center justify-center py-12 px-4 sm:px-6 lg:px-8 bg-canvas-soft">
      <div className="w-full max-w-md">
        {/* Header Icon */}
        <div className="text-center mb-8">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-surface border border-hairline shadow-level-1">
            <Award className="h-6 w-6 text-primary" />
          </div>
          <h2 className="mt-4 text-2xl font-bold tracking-heading-2 text-ink">
            Sign in to StudentRank
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Access your profile, rank metrics, and achievement portfolio.
          </p>
        </div>

        {/* Login Card */}
        <div className="rounded-xl border border-hairline bg-surface p-8 shadow-level-1">
          <form onSubmit={handleSubmit} className="space-y-4">
            <Input
              label="Email address"
              type="email"
              autoComplete="email"
              required
              placeholder="student@university.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />

            <Input
              label="Password"
              type="password"
              autoComplete="current-password"
              required
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />

            <Button
              type="submit"
              variant="primary"
              className="w-full mt-2"
              isLoading={isLoading}
            >
              Sign In
              <ArrowRight className="ml-1.5 h-4 w-4" />
            </Button>
          </form>

          {/* Quick Demo Credentials (development only) */}
          {demoAccountsEnabled && (
            <div className="mt-6 pt-5 border-t border-hairline">
              <p className="text-xs font-semibold text-ink-muted uppercase tracking-eyebrow mb-2.5 text-center">
                Quick Test Credentials
              </p>
              <div className="grid grid-cols-2 gap-2">
                <Button
                  type="button"
                  variant="utility"
                  size="sm"
                  onClick={() => handleFillDemo('student')}
                  className="w-full space-x-1"
                >
                  <UserIcon className="h-3 w-3 text-sticker-sky" />
                  <span>Demo Student</span>
                </Button>
                <Button
                  type="button"
                  variant="utility"
                  size="sm"
                  onClick={() => handleFillDemo('admin')}
                  className="w-full space-x-1"
                >
                  <Shield className="h-3 w-3 text-secondary" />
                  <span>Demo Admin</span>
                </Button>
              </div>
            </div>
          )}
        </div>

        {/* Footer Link */}
        <p className="mt-6 text-center text-sm text-ink-muted">
          Don&apos;t have an account yet?{' '}
          <Link to="/register" className="font-semibold text-primary hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
};
