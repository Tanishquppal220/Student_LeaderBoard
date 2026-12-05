import React, { useEffect, useRef, useState } from 'react';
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
  const [avatarFailed, setAvatarFailed] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const dialogRef = useRef<HTMLDialogElement>(null);
  const pressedOutsideRef = useRef(false);

  useEffect(() => {
    if (isOpen) {
      setName(profile.name || '');
      setProgram(profile.program || PROGRAM_OPTIONS[0]);
      setBranch(profile.branch || BRANCH_OPTIONS[0]);
      setBatch(profile.batch || 2028);
      setCgpa(profile.cgpa.toString());
      setGithubUsername(profile.github_username || '');
      setAvatarFailed(false);
      setFormError(null);
    }
  }, [profile, isOpen]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (isOpen && !dialog.open) {
      dialog.showModal();
    } else if (!isOpen && dialog.open) {
      dialog.close();
    }
  }, [isOpen]);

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

  const isPointerOutside = (e: React.PointerEvent<HTMLDialogElement>) => {
    const dialog = dialogRef.current;
    if (!dialog) return false;
    const rect = dialog.getBoundingClientRect();
    return (
      e.clientX < rect.left ||
      e.clientX > rect.right ||
      e.clientY < rect.top ||
      e.clientY > rect.bottom
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const trimmedName = name.trim();
    if (!trimmedName) {
      const msg = 'Full name cannot be empty.';
      setFormError(msg);
      error(msg);
      return;
    }

    const parsedCgpa = parseFloat(cgpa);
    if (Number.isNaN(parsedCgpa) || parsedCgpa < 0 || parsedCgpa > 10) {
      const msg = 'CGPA must be between 0.00 and 10.00.';
      setFormError(msg);
      error(msg);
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

      success('Profile updated.');
      onUpdated();
      onClose();
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      const msg = axiosErr.response?.data?.detail || 'Failed to update profile.';
      setFormError(msg);
      error(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const selectClassName =
    'w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-sm text-ink transition-colors duration-150 hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20';

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="edit-student-profile-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!isLoading) onClose();
      }}
      onPointerDown={(e) => {
        pressedOutsideRef.current = isPointerOutside(e);
      }}
      onPointerUp={(e) => {
        if (pressedOutsideRef.current && isPointerOutside(e) && !isLoading) {
          onClose();
        }
        pressedOutsideRef.current = false;
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-lg rounded-xl border border-hairline bg-surface p-0 text-ink shadow-level-2 overscroll-contain backdrop:bg-black/35 backdrop:overflow-hidden"
    >
      <div className="p-6 max-h-[90vh] overflow-y-auto overscroll-contain">
        <div className="flex items-center justify-between pb-4 border-b border-hairline">
          <h1
            id="edit-student-profile-title"
            className="text-lg font-semibold tracking-title text-ink"
          >
            Edit student profile
          </h1>
          <button
            type="button"
            onClick={onClose}
            disabled={isLoading}
            className="rounded-md p-1.5 text-ink-muted hover:text-ink hover:bg-canvas-soft transition-colors cursor-pointer"
            aria-label="Close dialog"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {formError && (
          <div
            role="alert"
            className="mt-4 rounded-xs border border-[#fecaca] bg-[#fef2f2] px-3.5 py-2.5 text-[13px] text-[#991b1b]"
          >
            {formError}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <Input
            id="edit-profile-name"
            label="Full name"
            name="name"
            type="text"
            autoComplete="name"
            required
            placeholder="Aarav Mehta"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label
                htmlFor="edit-profile-program"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Program
              </label>
              <select
                id="edit-profile-program"
                name="program"
                value={program}
                onChange={(e) => setProgram(e.target.value)}
                className={selectClassName}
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
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Branch
              </label>
              <select
                id="edit-profile-branch"
                name="branch"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className={`${selectClassName} truncate`}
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
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Batch
              </label>
              <select
                id="edit-profile-batch"
                name="batch"
                value={batch}
                onChange={(e) => setBatch(parseInt(e.target.value, 10))}
                className={`${selectClassName} tabular-nums`}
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
            id="edit-profile-cgpa"
            label="Cumulative GPA (0.00 - 10.00)"
            name="cgpa"
            type="number"
            step="0.01"
            min="0"
            max="10"
            required
            className="tabular-nums"
            value={cgpa}
            onChange={(e) => setCgpa(e.target.value)}
            helperText="Official university grade point average"
          />

          <div>
            <Input
              id="edit-profile-github"
              label="GitHub username"
              name="github_username"
              type="text"
              spellCheck={false}
              autoCapitalize="none"
              autoCorrect="off"
              placeholder="e.g. torvalds"
              value={githubUsername}
              onChange={(e) => {
                setGithubUsername(e.target.value);
                setAvatarFailed(false);
              }}
              helperText="Used to sync public repositories and commit metrics"
            />
            {githubUsername.trim() && !avatarFailed && (
              <div className="mt-2 flex items-center gap-2 text-xs text-ink-muted">
                <span>Avatar preview:</span>
                <img
                  src={`https://github.com/${githubUsername.trim()}.png`}
                  alt="GitHub avatar preview"
                  className="h-6 w-6 rounded-full border border-hairline"
                  onError={() => setAvatarFailed(true)}
                />
              </div>
            )}
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-4 border-t border-hairline">
            <Button
              type="button"
              variant="ghost"
              onClick={onClose}
              disabled={isLoading}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={isLoading}>
              <Save className="h-4 w-4" aria-hidden="true" />
              <span>Save changes</span>
            </Button>
          </div>
        </form>
      </div>
    </dialog>
  );
};
