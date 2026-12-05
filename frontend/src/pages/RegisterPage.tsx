import React, { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, UserPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { PROGRAM_OPTIONS, BRANCH_OPTIONS, BATCH_OPTIONS } from '../constants/academics';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type RegisterField =
  'name' | 'registration_number' | 'email' | 'password' | 'confirmPassword';

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const { success, error } = useToast();
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    name: '',
    registration_number: '',
    program: PROGRAM_OPTIONS[0],
    branch: BRANCH_OPTIONS[0],
    batch: 2028,
    email: '',
    password: '',
    confirmPassword: '',
  });
  const [fieldErrors, setFieldErrors] = useState<
    Partial<Record<RegisterField, string>>
  >({});
  const [formError, setFormError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const nameRef = useRef<HTMLInputElement>(null);
  const regNoRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const confirmPasswordRef = useRef<HTMLInputElement>(null);

  const validateField = (
    field: RegisterField,
    data: typeof formData
  ): string | undefined => {
    switch (field) {
      case 'name':
        if (!data.name.trim()) return 'Enter your full name.';
        return undefined;
      case 'registration_number':
        if (!data.registration_number || !/^\d+$/.test(data.registration_number)) {
          return 'Enter a numeric registration number (digits only).';
        }
        return undefined;
      case 'email':
        if (!data.email.trim()) return 'Enter your university email address.';
        if (!EMAIL_PATTERN.test(data.email.trim())) {
          return 'Enter a valid email address.';
        }
        return undefined;
      case 'password':
        if (data.password.length < 8) {
          return 'Password must be at least 8 characters.';
        }
        return undefined;
      case 'confirmPassword':
        if (!data.confirmPassword) return 'Re-enter your password to confirm.';
        if (data.password !== data.confirmPassword) {
          return 'Passwords do not match.';
        }
        return undefined;
    }
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    const nextValue =
      name === 'registration_number'
        ? value.replace(/\D/g, '')
        : name === 'batch'
          ? parseInt(value, 10)
          : value;

    setFormData((prev) => ({
      ...prev,
      [name]: nextValue,
    }));

    if (formError) setFormError(null);
    if (name in fieldErrors) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[name as RegisterField];
        return next;
      });
    }
  };

  const handleBlur = (field: RegisterField) => {
    const hasValue = Boolean(formData[field]);
    if (!hasValue && !fieldErrors[field]) return;
    const errMsg = validateField(field, formData);
    setFieldErrors((prev) => ({ ...prev, [field]: errMsg }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const orderedFields: Array<{
      key: RegisterField;
      ref: React.RefObject<HTMLInputElement | null>;
    }> = [
      { key: 'name', ref: nameRef },
      { key: 'registration_number', ref: regNoRef },
      { key: 'email', ref: emailRef },
      { key: 'password', ref: passwordRef },
      { key: 'confirmPassword', ref: confirmPasswordRef },
    ];

    const nextErrors: Partial<Record<RegisterField, string>> = {};
    let firstInvalidRef: React.RefObject<HTMLInputElement | null> | null = null;

    for (const item of orderedFields) {
      const msg = validateField(item.key, formData);
      if (msg) {
        nextErrors[item.key] = msg;
        if (!firstInvalidRef) firstInvalidRef = item.ref;
      }
    }

    setFieldErrors(nextErrors);

    if (firstInvalidRef) {
      firstInvalidRef.current?.focus();
      return;
    }

    setIsLoading(true);
    try {
      await register({
        email: formData.email.trim(),
        password: formData.password,
        role: 'student',
        name: formData.name.trim(),
        registration_number: formData.registration_number.trim(),
        program: formData.program,
        branch: formData.branch,
        batch: formData.batch,
      });

      success('Student profile created. Please sign in.');
      navigate('/login');
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      const message =
        axiosErr.response?.data?.detail ||
        'Registration failed. Email or registration number may already exist.';
      setFormError(message);
      error(message);
    } finally {
      setIsLoading(false);
    }
  };

  const selectClassName =
    'w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-sm text-ink transition-colors duration-150 hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20';

  return (
    <div className="flex min-h-[calc(100vh-3.5rem)] items-center justify-center py-12 px-4 sm:px-6 lg:px-8 bg-canvas-soft">
      <div className="w-full max-w-lg">
        <div className="mb-7 text-center">
          <h1 className="text-[26px] font-bold tracking-heading-2 leading-[1.23] text-ink">
            Create student profile
          </h1>
          <p className="mt-1.5 text-sm text-ink-muted">
            Register your academic cohort, record verified achievements, and track your
            standing.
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
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                ref={nameRef}
                id="register-name"
                label="Full name"
                name="name"
                autoComplete="name"
                enterKeyHint="next"
                required
                placeholder="Aarav Mehta"
                value={formData.name}
                error={fieldErrors.name}
                onChange={handleChange}
                onBlur={() => handleBlur('name')}
              />

              <Input
                ref={regNoRef}
                id="register-regno"
                label="Registration number"
                name="registration_number"
                required
                inputMode="numeric"
                pattern="[0-9]*"
                spellCheck={false}
                enterKeyHint="next"
                placeholder="20260042"
                helperText="Digits only (college roll or reg. number)"
                value={formData.registration_number}
                error={fieldErrors.registration_number}
                className="tabular-nums"
                onChange={handleChange}
                onBlur={() => handleBlur('registration_number')}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label
                  htmlFor="register-program"
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                >
                  Program
                </label>
                <select
                  id="register-program"
                  name="program"
                  value={formData.program}
                  onChange={handleChange}
                  className={selectClassName}
                >
                  {PROGRAM_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="register-batch"
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                >
                  Batch (passing year)
                </label>
                <select
                  id="register-batch"
                  name="batch"
                  value={formData.batch}
                  onChange={handleChange}
                  className={`${selectClassName} tabular-nums`}
                >
                  {BATCH_OPTIONS.map((yr) => (
                    <option key={yr} value={yr}>
                      {yr}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label
                htmlFor="register-branch"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Branch
              </label>
              <select
                id="register-branch"
                name="branch"
                value={formData.branch}
                onChange={handleChange}
                className={selectClassName}
              >
                {BRANCH_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            <Input
              ref={emailRef}
              id="register-email"
              label="Email address"
              type="email"
              name="email"
              autoComplete="username"
              spellCheck={false}
              enterKeyHint="next"
              required
              placeholder="student@university.edu"
              value={formData.email}
              error={fieldErrors.email}
              onChange={handleChange}
              onBlur={() => handleBlur('email')}
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="w-full">
                <label
                  htmlFor="register-password"
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                >
                  Password
                </label>
                <div className="relative">
                  <input
                    ref={passwordRef}
                    id="register-password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    minLength={8}
                    enterKeyHint="next"
                    required
                    placeholder="Minimum 8 characters"
                    value={formData.password}
                    aria-invalid={fieldErrors.password ? true : undefined}
                    aria-describedby={
                      fieldErrors.password ? 'register-password-error' : undefined
                    }
                    onChange={handleChange}
                    onBlur={() => handleBlur('password')}
                    className={`w-full rounded-xs border bg-surface pl-3 pr-10 py-1.5 text-sm text-ink placeholder:text-ink-faint transition-colors duration-150 focus:outline-none focus:ring-2 ${
                      fieldErrors.password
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
                {fieldErrors.password && (
                  <p
                    id="register-password-error"
                    role="alert"
                    className="mt-1.5 text-xs text-[#b91c1c]"
                  >
                    {fieldErrors.password}
                  </p>
                )}
              </div>

              <div className="w-full">
                <label
                  htmlFor="register-confirm-password"
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                >
                  Confirm password
                </label>
                <div className="relative">
                  <input
                    ref={confirmPasswordRef}
                    id="register-confirm-password"
                    name="confirmPassword"
                    type={showConfirmPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    enterKeyHint="done"
                    required
                    placeholder="Repeat password"
                    value={formData.confirmPassword}
                    aria-invalid={fieldErrors.confirmPassword ? true : undefined}
                    aria-describedby={
                      fieldErrors.confirmPassword
                        ? 'register-confirm-password-error'
                        : undefined
                    }
                    onChange={handleChange}
                    onBlur={() => handleBlur('confirmPassword')}
                    className={`w-full rounded-xs border bg-surface pl-3 pr-10 py-1.5 text-sm text-ink placeholder:text-ink-faint transition-colors duration-150 focus:outline-none focus:ring-2 ${
                      fieldErrors.confirmPassword
                        ? 'border-[#dc2626] focus:border-[#dc2626] focus:ring-[#dc2626]/20'
                        : 'border-hairline hover:border-[#cfccc7] focus:border-primary focus:ring-primary/20'
                    }`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowConfirmPassword((prev) => !prev)}
                    aria-pressed={showConfirmPassword}
                    aria-label={
                      showConfirmPassword
                        ? 'Hide confirm password'
                        : 'Show confirm password'
                    }
                    className="absolute inset-y-0 right-0 flex items-center px-2.5 text-ink-muted hover:text-ink cursor-pointer rounded-r-xs"
                  >
                    {showConfirmPassword ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
                {fieldErrors.confirmPassword && (
                  <p
                    id="register-confirm-password-error"
                    role="alert"
                    className="mt-1.5 text-xs text-[#b91c1c]"
                  >
                    {fieldErrors.confirmPassword}
                  </p>
                )}
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              className="w-full mt-3"
              isLoading={isLoading}
            >
              <UserPlus className="h-4 w-4" aria-hidden="true" />
              <span>Create student profile</span>
            </Button>
          </form>
        </div>

        <p className="mt-6 text-center text-sm text-ink-muted">
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-primary hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
};
