import React, { useEffect, useState } from 'react';
import { User, CheckCircle, Clock, Edit3, Plus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { ProfileEditModal } from '../components/student/ProfileEditModal';
import { AddAchievementModal } from '../components/student/AddAchievementModal';
import { AchievementSection } from '../components/student/AchievementSection';
import { ConnectedPlatformsSection } from '../components/student/ConnectedPlatformsSection';
import { ScoreBreakdownCard } from '../components/student/ScoreBreakdownCard';

export type StudentProfileSection = 'portfolio' | 'platforms' | 'breakdown';

interface StudentProfilePageProps {
  section?: StudentProfileSection;
}

export const StudentProfilePage: React.FC<StudentProfilePageProps> = ({
  section = 'portfolio',
}) => {
  const { studentProfile, profileError, refreshProfile, isLoading } = useAuth();
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isAddAchievementOpen, setIsAddAchievementOpen] = useState(false);
  const [scoreRefreshKey, setScoreRefreshKey] = useState(0);
  const [avatarFailed, setAvatarFailed] = useState(false);

  useEffect(() => {
    if (studentProfile) {
      setAvatarFailed(false);
    }
  }, [studentProfile]);

  const handleScoreUpdated = async () => {
    await refreshProfile();
    setScoreRefreshKey((prev) => prev + 1);
  };

  if (!isLoading && profileError && !studentProfile) {
    return (
      <div className="min-h-full bg-canvas-soft py-12 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-md rounded-xl border border-red-500/25 bg-surface p-6 text-center shadow-level-1">
          <p className="text-sm font-semibold text-ink">Failed to load profile</p>
          <p className="mt-1.5 text-xs text-red-700">{profileError}</p>
          <Button
            variant="primary"
            size="sm"
            className="mt-4"
            onClick={() => refreshProfile()}
          >
            Retry
          </Button>
        </div>
      </div>
    );
  }

  if (isLoading || !studentProfile) {
    return (
      <div
        className="min-h-full bg-canvas-soft py-6 sm:py-8 px-4 sm:px-6 lg:px-8"
        aria-busy="true"
        aria-label="Loading student profile"
      >
        <div className="mx-auto max-w-6xl space-y-6">
          <div className="rounded-lg border border-hairline bg-surface p-6 space-y-5">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-5 border-b border-hairline">
              <div className="flex items-center gap-4">
                <div className="h-14 w-14 rounded-full bg-canvas-soft border border-hairline animate-pulse" />
                <div className="space-y-2">
                  <div className="h-6 w-48 rounded-xs bg-canvas-soft animate-pulse" />
                  <div className="h-4 w-72 rounded-xs bg-canvas-soft animate-pulse" />
                </div>
              </div>
              <div className="flex items-center gap-2">
                <div className="h-9 w-28 rounded-md bg-canvas-soft animate-pulse" />
                <div className="h-9 w-36 rounded-full bg-canvas-soft animate-pulse" />
              </div>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[0, 1, 2, 3].map((item) => (
                <div
                  key={item}
                  className="h-20 rounded-md bg-canvas-soft border border-hairline animate-pulse"
                />
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-full bg-canvas-soft py-6 sm:py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl space-y-6">
        {/* Document-style Profile Header */}
        <section
          aria-label="Student profile summary"
          className="rounded-lg border border-hairline bg-surface p-5 sm:p-6"
        >
          <div
            className={`flex flex-col md:flex-row md:items-center justify-between gap-4 ${
              section === 'portfolio' ? 'pb-5 border-b border-hairline' : ''
            }`}
          >
            <div className="flex items-center gap-4 min-w-0">
              {studentProfile.github_username && !avatarFailed ? (
                <img
                  src={`https://github.com/${studentProfile.github_username}.png`}
                  alt={studentProfile.name}
                  onError={() => setAvatarFailed(true)}
                  className="h-14 w-14 shrink-0 rounded-full border border-hairline object-cover bg-canvas-soft"
                />
              ) : (
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-canvas-soft border border-hairline text-ink-secondary">
                  <User className="h-6 w-6" aria-hidden="true" />
                </div>
              )}

              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1 className="text-[22px] sm:text-[26px] font-bold tracking-heading-2 leading-[1.23] text-ink truncate">
                    {studentProfile.name}
                  </h1>
                  {studentProfile.is_verified ? (
                    <Badge variant="green">
                      <CheckCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Verified</span>
                    </Badge>
                  ) : (
                    <Badge variant="orange">
                      <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Pending verification</span>
                    </Badge>
                  )}
                </div>

                <p className="mt-1.5 text-[13px] text-ink-muted flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span>
                    Reg. No.{' '}
                    <span className="tabular-nums font-medium text-ink">
                      {studentProfile.registration_number}
                    </span>
                  </span>
                  <span aria-hidden="true" className="text-ink-faint">
                    ·
                  </span>
                  <span className="font-medium text-ink-secondary">
                    {studentProfile.program || 'BTech'}
                  </span>
                  <span aria-hidden="true" className="text-ink-faint">
                    ·
                  </span>
                  <span>{studentProfile.branch}</span>
                  <span aria-hidden="true" className="text-ink-faint">
                    ·
                  </span>
                  <span className="tabular-nums">
                    Batch {studentProfile.batch || 2028}
                  </span>
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 shrink-0">
              <Button
                variant="utility"
                size="md"
                onClick={() => setIsEditModalOpen(true)}
              >
                <Edit3 className="h-4 w-4" aria-hidden="true" />
                <span>Edit profile</span>
              </Button>
              <Button
                variant="primary"
                size="md"
                onClick={() => setIsAddAchievementOpen(true)}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                <span>Add achievement</span>
              </Button>
            </div>
          </div>

          {!studentProfile.is_verified && (
            <div className="mt-4 rounded-md border border-hairline bg-canvas-soft px-3.5 py-2.5 text-[13px] text-ink-secondary">
              Your profile is pending admin verification. You can keep adding
              achievements and syncing platforms now; your rank will appear on the
              public leaderboard once verified.
            </div>
          )}

          {section === 'portfolio' && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-5">
              <div className="p-4 rounded-md bg-canvas-soft border border-hairline">
                <p className="text-[13px] font-medium text-ink-muted">
                  Composite score
                </p>
                <p className="mt-1.5 text-2xl font-bold tracking-heading-3 text-ink tabular-nums">
                  {studentProfile.composite_score.toFixed(1)}
                  <span className="text-xs font-normal text-ink-muted ml-1">pts</span>
                </p>
              </div>

              <div className="p-4 rounded-md bg-canvas-soft border border-hairline">
                <p className="text-[13px] font-medium text-ink-muted">Cumulative GPA</p>
                <p className="mt-1.5 text-2xl font-bold tracking-heading-3 text-ink tabular-nums">
                  {studentProfile.cgpa.toFixed(2)}
                  <span className="text-xs font-normal text-ink-muted ml-1">
                    / 10.00
                  </span>
                </p>
              </div>

              <div className="p-4 rounded-md bg-canvas-soft border border-hairline">
                <p className="text-[13px] font-medium text-ink-muted">GitHub score</p>
                <div className="mt-1.5 flex items-baseline justify-between gap-2">
                  <p className="text-2xl font-bold tracking-heading-3 text-ink tabular-nums">
                    {studentProfile.github_score.toFixed(1)}
                  </p>
                  {studentProfile.github_username ? (
                    <a
                      href={`https://github.com/${studentProfile.github_username}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-primary hover:underline truncate"
                    >
                      @{studentProfile.github_username}
                    </a>
                  ) : (
                    <span className="text-xs text-ink-muted">Not linked</span>
                  )}
                </div>
              </div>

              <div className="p-4 rounded-md bg-canvas-soft border border-hairline">
                <p className="text-[13px] font-medium text-ink-muted">LeetCode score</p>
                <div className="mt-1.5 flex items-baseline justify-between gap-2">
                  <p className="text-2xl font-bold tracking-heading-3 text-ink tabular-nums">
                    {(studentProfile.leetcode_score || 0).toFixed(1)}
                  </p>
                  {studentProfile.leetcode_username ? (
                    <a
                      href={`https://leetcode.com/${studentProfile.leetcode_username}/`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-primary hover:underline truncate"
                    >
                      @{studentProfile.leetcode_username}
                    </a>
                  ) : (
                    <span className="text-xs text-ink-muted">Not linked</span>
                  )}
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Active Section Workspace (Full-Canvas Focus) */}
        {section === 'portfolio' && (
          <AchievementSection profile={studentProfile} onRefresh={handleScoreUpdated} />
        )}
        {section === 'platforms' && (
          <ConnectedPlatformsSection onScoreUpdated={handleScoreUpdated} />
        )}
        {section === 'breakdown' && (
          <ScoreBreakdownCard lastUpdated={scoreRefreshKey} />
        )}

        {/* Profile Edit Modal */}
        <ProfileEditModal
          isOpen={isEditModalOpen}
          onClose={() => setIsEditModalOpen(false)}
          profile={studentProfile}
          onUpdated={handleScoreUpdated}
        />

        {/* Quick Add Achievement Modal */}
        <AddAchievementModal
          isOpen={isAddAchievementOpen}
          onClose={() => setIsAddAchievementOpen(false)}
          category="projects"
          allowCategorySelect={true}
          existingProjectUrls={(studentProfile.projects || [])
            .map((p) => p.github_url || p.repo_url || '')
            .filter(Boolean)}
          onAdded={handleScoreUpdated}
        />
      </div>
    </div>
  );
};
