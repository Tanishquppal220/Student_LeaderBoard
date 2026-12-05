import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { ArrowRight, Eye, EyeOff, Shield, User as UserIcon } from 'lucide-react';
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

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const { success, error } = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [emailError, setEmailError] = useState<string | undefined>();
  const [passwordError, setPasswordError] = useState<string | undefined>();
  const [formError, setFormError] = useState<string | null>(null);
  const [touched, setTouched] = useState<{ email?: boolean; password?: boolean }>({});
  const [isLoading, setIsLoading] = useState(false);
  const [demoAccountsEnabled, setDemoAccountsEnabled] = useState<boolean>(
    getInitialDemoAccountsEnabled
  );

  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);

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

  const validateEmail = (value: string): string | undefined => {
    const trimmed = value.trim();
    if (!trimmed) return 'Enter your university email address.';
    if (!EMAIL_PATTERN.test(trimmed)) return 'Enter a valid email address.';
    return undefined;
  };

  const validatePassword = (value: string): string | undefined => {
    if (!value) return 'Enter your password.';
    return undefined;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const nextEmailError = validateEmail(email);
    const nextPasswordError = validatePassword(password);
    setEmailError(nextEmailError);
    setPasswordError(nextPasswordError);
    setTouched({ email: true, password: true });

    if (nextEmailError) {
      emailRef.current?.focus();
      return;
    }
    if (nextPasswordError) {
      passwordRef.current?.focus();
      return;
    }

    setIsLoading(true);
    try {
      const loggedInUser = await login(email.trim(), password);
      success(`Signed in as ${loggedInUser.email}.`);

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
      const message =
        axiosErr.response?.data?.detail ||
        'Sign-in failed. Check your email and password, then try again.';
      setFormError(message);
      error(message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleFillDemo = (type: 'student' | 'admin') => {
    if (!demoAccountsEnabled) return;
    setFormError(null);
    setEmailError(undefined);
    setPasswordError(undefined);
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
        <div className="mb-7 text-center">
          <h1 className="text-[26px] font-bold tracking-heading-2 leading-[1.23] text-ink">
            Sign in to StudentRank
          </h1>
          <p className="mt-1.5 text-sm text-ink-muted">
            Access your verified profile, score breakdown, and achievement records.
          </p>
        </div>

        <div className="rounded-lg border border-hairline bg-surface p-6 sm:p-8">
          {formError && (
            <div
              role="alert"
              className="mb-5 rounded-xs border border-[#fecaca] bg-[#fef2f2] px-3.5 py-2.5 text-[13px] text-[#991b1b]"
            >
              {formError}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <Input
              ref={emailRef}
              id="login-email"
              name="email"
              label="Email address"
              type="email"
              autoComplete="username"
              spellCheck={false}
              enterKeyHint="next"
              required
              placeholder="student@university.edu"
              value={email}
              error={emailError}
              onChange={(e) => {
                setEmail(e.target.value);
                if (emailError) setEmailError(undefined);
                if (formError) setFormError(null);
              }}
              onBlur={() => {
                if (touched.email || email.trim()) {
                  setEmailError(validateEmail(email));
                }
              }}
            />

            <div className="w-full">
              <label
                htmlFor="login-password"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Password
              </label>
              <div className="relative">
                <input
                  ref={passwordRef}
                  id="login-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  enterKeyHint="done"
                  required
                  placeholder="Enter your password"
                  value={password}
                  aria-invalid={passwordError ? true : undefined}
                  aria-describedby={passwordError ? 'login-password-error' : undefined}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    if (passwordError) setPasswordError(undefined);
                    if (formError) setFormError(null);
                  }}
                  onBlur={() => {
                    if (touched.password) {
                      setPasswordError(validatePassword(password));
                    }
                  }}
                  className={`w-full rounded-xs border bg-surface pl-3 pr-10 py-1.5 text-sm text-ink placeholder:text-ink-faint transition-colors duration-150 focus:outline-none focus:ring-2 ${
                    passwordError
                      ? 'border-[#dc2626] focus:border-[#dc2626] focus:ring-[#dc2626]/20'
                      : 'border-hairline hover:border-[#cfccc7] focus:border-primary focus:ring-primary/20'
                  }`}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-pressed={showPassword}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute inset-y-0 right-0 flex items-center px-2.5 text-ink-muted hover:text-ink cursor-pointer rounded-r-xs"
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Eye className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
              </div>
              {passwordError && (
                <p
                  id="login-password-error"
                  role="alert"
                  className="mt-1.5 text-xs text-[#b91c1c]"
                >
                  {passwordError}
                </p>
              )}
            </div>

            <Button
              type="submit"
              variant="primary"
              className="w-full mt-2"
              isLoading={isLoading}
            >
              <span>Sign in</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </form>

          {demoAccountsEnabled && (
            <div className="mt-6 pt-5 border-t border-hairline">
              <p className="text-[13px] font-medium text-ink-muted mb-2.5 text-center">
                Development test accounts
              </p>
              <div className="grid grid-cols-2 gap-2.5">
                <Button
                  type="button"
                  variant="utility"
                  size="sm"
                  onClick={() => handleFillDemo('student')}
                  className="w-full"
                >
                  <UserIcon
                    className="h-3.5 w-3.5 text-ink-secondary"
                    aria-hidden="true"
                  />
                  <span>Demo student</span>
                </Button>
                <Button
                  type="button"
                  variant="utility"
                  size="sm"
                  onClick={() => handleFillDemo('admin')}
                  className="w-full"
                >
                  <Shield
                    className="h-3.5 w-3.5 text-ink-secondary"
                    aria-hidden="true"
                  />
                  <span>Demo admin</span>
                </Button>
              </div>
            </div>
          )}
        </div>

        <p className="mt-6 text-center text-sm text-ink-muted">
          Don&apos;t have a profile yet?{' '}
          <Link to="/register" className="font-medium text-primary hover:underline">
            Create student profile
          </Link>
        </p>
      </div>
    </div>
  );
};
