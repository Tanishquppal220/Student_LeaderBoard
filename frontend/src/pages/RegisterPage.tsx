import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Award, UserPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';

const PROGRAM_OPTIONS = ['BTech', 'MTech', 'BCA', 'MCA', 'BSc', 'MSc'];

const BRANCH_OPTIONS = [
  'Computer Science & Engineering (CSE)',
  'Information Technology (IT)',
  'Artificial Intelligence & Data Science (AI/DS)',
  'Electronics & Communication (ECE)',
  'Electrical & Electronics (EEE)',
  'Mechanical Engineering (MECH)',
  'Civil Engineering (CIVIL)',
];

const BATCH_OPTIONS = [2024, 2025, 2026, 2027, 2028, 2029, 2030];

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const { success, error } = useToast();
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    name: '',
    registration_number: '',
    program: 'BTech',
    branch: 'Computer Science & Engineering (CSE)',
    batch: 2028,
    email: '',
    password: '',
    confirmPassword: '',
  });
  const [isLoading, setIsLoading] = useState(false);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    if (name === 'registration_number') {
      // Strictly enforce digits only (numeric validation)
      const digitsOnly = value.replace(/\D/g, '');
      setFormData((prev) => ({ ...prev, registration_number: digitsOnly }));
      return;
    }

    setFormData((prev) => ({
      ...prev,
      [name]: name === 'batch' ? parseInt(value, 10) : value,
    }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.registration_number || !/^\d+$/.test(formData.registration_number)) {
      error('Registration Number must contain numeric digits only.');
      return;
    }

    if (formData.password.length < 8) {
      error('Password must be at least 8 characters long.');
      return;
    }

    if (formData.password !== formData.confirmPassword) {
      error('Passwords do not match.');
      return;
    }

    setIsLoading(true);
    try {
      await register({
        email: formData.email,
        password: formData.password,
        role: 'student',
        name: formData.name,
        registration_number: formData.registration_number.trim(),
        program: formData.program,
        branch: formData.branch,
        batch: formData.batch,
      });

      success('Account created successfully! Please sign in.');
      navigate('/login');
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      error(
        axiosErr.response?.data?.detail ||
          'Registration failed. Email or Registration Number may already exist.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-3.5rem)] items-center justify-center py-12 px-4 sm:px-6 lg:px-8 bg-canvas-soft">
      <div className="w-full max-w-lg">
        {/* Header Icon */}
        <div className="text-center mb-6">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-surface border border-hairline shadow-level-1">
            <Award className="h-6 w-6 text-primary" />
          </div>
          <h2 className="mt-4 text-2xl font-bold tracking-heading-2 text-ink">
            Create Student Profile
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Join the student leaderboard, record verified achievements, and track
            rankings.
          </p>
        </div>

        {/* Register Card */}
        <div className="rounded-xl border border-hairline bg-surface p-8 shadow-level-1">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Full Name"
                name="name"
                required
                placeholder="Jane Doe"
                value={formData.name}
                onChange={handleChange}
              />

              <div>
                <Input
                  label="Registration Number"
                  name="registration_number"
                  required
                  inputMode="numeric"
                  pattern="[0-9]*"
                  placeholder="e.g. 20260042 (digits only)"
                  value={formData.registration_number}
                  onChange={handleChange}
                />
                <span className="text-[10px] text-ink-muted mt-0.5 block">
                  Numeric college registration number (digits only)
                </span>
              </div>
            </div>

            {/* Separate Academic Columns: Program, Branch, Batch */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow">
                  Program
                </label>
                <select
                  name="program"
                  value={formData.program}
                  onChange={handleChange}
                  className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  {PROGRAM_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow">
                  Branch
                </label>
                <select
                  name="branch"
                  value={formData.branch}
                  onChange={handleChange}
                  className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary truncate"
                >
                  {BRANCH_OPTIONS.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow">
                  Batch (Passing Year)
                </label>
                <select
                  name="batch"
                  value={formData.batch}
                  onChange={handleChange}
                  className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  {BATCH_OPTIONS.map((yr) => (
                    <option key={yr} value={yr}>
                      {yr}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <Input
              label="Email Address"
              type="email"
              name="email"
              required
              placeholder="jane.doe@university.edu"
              value={formData.email}
              onChange={handleChange}
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Password"
                type="password"
                name="password"
                required
                placeholder="Min 8 characters"
                value={formData.password}
                onChange={handleChange}
              />

              <Input
                label="Confirm Password"
                type="password"
                name="confirmPassword"
                required
                placeholder="Repeat password"
                value={formData.confirmPassword}
                onChange={handleChange}
              />
            </div>

            <Button
              type="submit"
              variant="primary"
              className="w-full mt-3"
              isLoading={isLoading}
            >
              <UserPlus className="mr-1.5 h-4 w-4" />
              Register Profile
            </Button>
          </form>
        </div>

        {/* Footer Link */}
        <p className="mt-6 text-center text-sm text-ink-muted">
          Already registered?{' '}
          <Link to="/login" className="font-medium text-primary hover:underline">
            Sign in to your account
          </Link>
        </p>
      </div>
    </div>
  );
};
