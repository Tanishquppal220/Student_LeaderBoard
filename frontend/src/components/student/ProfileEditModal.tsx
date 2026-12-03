import React, { useEffect, useState } from 'react';
import { X, Save } from 'lucide-react';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import {
  PROGRAM_OPTIONS,
  BRANCH_OPTIONS,
  BATCH_OPTIONS,
} from '../../constants/academics';
import type { StudentProfile } from '../../types';

interface ProfileEditModalProps {
  isOpen: boolean;
  onClose: () => void;
  profile: StudentProfile;
  onUpdated: () => void;
}

export const ProfileEditModal: React.FC<ProfileEditModalProps> = ({
  isOpen,
  onClose,
  profile,
  onUpdated,
}) => {
  const { success, error } = useToast();
  const [name, setName] = useState<string>(profile.name || '');
  const [program, setProgram] = useState<string>(profile.program || PROGRAM_OPTIONS[0]);
  const [branch, setBranch] = useState<string>(profile.branch || BRANCH_OPTIONS[0]);
  const [batch, setBatch] = useState<number>(profile.batch || 2028);
  const [cgpa, setCgpa] = useState<string>(profile.cgpa.toString());
  const [githubUsername, setGithubUsername] = useState<string>(
    profile.github_username || ''
  );
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setName(profile.name || '');
      setProgram(profile.program || PROGRAM_OPTIONS[0]);
      setBranch(profile.branch || BRANCH_OPTIONS[0]);
      setBatch(profile.batch || 2028);
      setCgpa(profile.cgpa.toString());
      setGithubUsername(profile.github_username || '');
    }
  }, [profile, isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isLoading) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, isLoading, onClose]);

  if (!isOpen) return null;

  const programOptions = PROGRAM_OPTIONS.includes(program)
    ? PROGRAM_OPTIONS
    : [program, ...PROGRAM_OPTIONS].filter(Boolean);
  const branchOptions = BRANCH_OPTIONS.includes(branch)
    ? BRANCH_OPTIONS
    : [branch, ...BRANCH_OPTIONS].filter(Boolean);
  const batchOptions = BATCH_OPTIONS.includes(batch)
    ? BATCH_OPTIONS
    : [batch, ...BATCH_OPTIONS].sort((a, b) => a - b);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    const trimmedName = name.trim();
    if (!trimmedName) {
      error('Full name cannot be empty.');
      return;
    }

    const parsedCgpa = parseFloat(cgpa);
    if (isNaN(parsedCgpa) || parsedCgpa < 0 || parsedCgpa > 10) {
      error('CGPA must be a valid number between 0.00 and 10.00.');
      return;
    }

    setIsLoading(true);
    try {
      await apiClient.put('/students/me', {
        name: trimmedName,
        program,
        branch,
        batch: Number(batch),
        cgpa: Math.round(parsedCgpa * 100) / 100,
        github_username: githubUsername.trim() || null,
      });

      success('Profile updated successfully!');
      onUpdated();
      onClose();
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      error(axiosErr.response?.data?.detail || 'Failed to update profile.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleBackdropClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (e.target === e.currentTarget && !isLoading) {
      onClose();
    }
  };

  return (
    <div
      onClick={handleBackdropClick}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs overscroll-contain animate-in fade-in"
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-student-profile-title"
    >
      <div
        className="w-full max-w-lg rounded-xl border border-hairline bg-surface p-6 shadow-level-2 max-h-[90vh] overflow-y-auto overscroll-contain"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between pb-4 border-b border-hairline">
          <h3
            id="edit-student-profile-title"
            className="text-lg font-bold tracking-heading-3 text-ink"
          >
            Edit Student Profile
          </h3>
          <button
            type="button"
            onClick={onClose}
            disabled={isLoading}
            className="text-ink-muted hover:text-ink cursor-pointer"
            aria-label="Close dialog"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <Input
            label="Full Name"
            name="name"
            type="text"
            required
            placeholder="Jane Doe"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label
                htmlFor="edit-profile-program"
                className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow"
              >
                Program
              </label>
              <select
                id="edit-profile-program"
                name="program"
                value={program}
                onChange={(e) => setProgram(e.target.value)}
                className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-sm text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              >
                {programOptions.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="edit-profile-branch"
                className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow"
              >
                Branch
              </label>
              <select
                id="edit-profile-branch"
                name="branch"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-sm text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary truncate"
              >
                {branchOptions.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="edit-profile-batch"
                className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow"
              >
                Batch
              </label>
              <select
                id="edit-profile-batch"
                name="batch"
                value={batch}
                onChange={(e) => setBatch(parseInt(e.target.value, 10))}
                className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-sm text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              >
                {batchOptions.map((yr) => (
                  <option key={yr} value={yr}>
                    {yr}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <Input
            label="Cumulative GPA (0.00 - 10.00)"
            name="cgpa"
            type="number"
            step="0.01"
            min="0"
            max="10"
            required
            value={cgpa}
            onChange={(e) => setCgpa(e.target.value)}
            helperText="Official university grade point average"
          />

          <div>
            <Input
              label="GitHub Username"
              name="github_username"
              type="text"
              placeholder="e.g. torvalds"
              value={githubUsername}
              onChange={(e) => setGithubUsername(e.target.value)}
              helperText="Used to sync public repositories and commit stats"
            />
            {githubUsername.trim() && (
              <div className="mt-2 flex items-center space-x-2 text-xs text-ink-muted">
                <span>Avatar preview:</span>
                <img
                  src={`https://github.com/${githubUsername.trim()}.png`}
                  alt="avatar preview"
                  className="h-6 w-6 rounded-full border border-hairline"
                  onError={(e) => {
                    (e.target as HTMLElement).style.display = 'none';
                  }}
                />
              </div>
            )}
          </div>

          <div className="flex items-center justify-end space-x-2.5 pt-4 border-t border-hairline">
            <Button
              type="button"
              variant="ghost"
              onClick={onClose}
              disabled={isLoading}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={isLoading}>
              <Save className="h-4 w-4 mr-1.5" />
              Save Changes
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
};
