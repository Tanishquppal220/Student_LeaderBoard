import React, { useState } from 'react';
import { X, Save } from 'lucide-react';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';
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
  const [cgpa, setCgpa] = useState<string>(profile.cgpa.toString());
  const [githubUsername, setGithubUsername] = useState<string>(
    profile.github_username || ''
  );
  const [isLoading, setIsLoading] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    const parsedCgpa = parseFloat(cgpa);
    if (isNaN(parsedCgpa) || parsedCgpa < 0 || parsedCgpa > 10) {
      error('CGPA must be a valid number between 0.00 and 10.00.');
      return;
    }

    setIsLoading(true);
    try {
      await apiClient.put('/students/me', {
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs animate-in fade-in">
      <div className="w-full max-w-md rounded-xl border border-hairline bg-surface p-6 shadow-level-2">
        <div className="flex items-center justify-between pb-4 border-b border-hairline">
          <h3 className="text-lg font-bold tracking-heading-3 text-ink">
            Edit Academic & GitHub Details
          </h3>
          <button onClick={onClose} className="text-ink-muted hover:text-ink">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <Input
            label="Cumulative GPA (0.00 - 10.00)"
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
