import React, { useEffect, useState } from 'react';
import {
  User,
  CheckCircle,
  Clock,
  Edit3,
  Plus,
  BarChart3,
  Link2,
  Trophy,
  Layers,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiClient } from '../api/client';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { ProfileEditModal } from '../components/student/ProfileEditModal';
import { AddAchievementModal } from '../components/student/AddAchievementModal';
import { AchievementSection } from '../components/student/AchievementSection';
import { ConnectedPlatformsSection } from '../components/student/ConnectedPlatformsSection';
import { ScoreBreakdownCard } from '../components/student/ScoreBreakdownCard';
import { BadgeGallery } from '../components/badges/BadgeGallery';
import type { BadgeDefinition, StudentBadgesResponse } from '../types';

type DashboardTab = 'achievements' | 'breakdown' | 'platforms' | 'badges';

const DASHBOARD_TABS: Array<{ key: DashboardTab; label: string }> = [
  { key: 'achievements', label: 'Achievements' },
  { key: 'breakdown', label: 'Score breakdown' },
  { key: 'platforms', label: 'Connected platforms' },
  { key: 'badges', label: 'Badges & honors' },
];

export const StudentProfilePage: React.FC = () => {
  const { studentProfile, refreshProfile, isLoading } = useAuth();
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isAddAchievementOpen, setIsAddAchievementOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<DashboardTab>('achievements');
  const [scoreRefreshKey, setScoreRefreshKey] = useState(0);
  const [badges, setBadges] = useState<BadgeDefinition[]>([]);
  const [isLoadingBadges, setIsLoadingBadges] = useState(false);
  const [avatarFailed, setAvatarFailed] = useState(false);

  const fetchBadges = async () => {
    try {
      setIsLoadingBadges(true);
      const res = await apiClient.get<StudentBadgesResponse>('/badges/me');
      setBadges(res.data.all_badges);
    } catch {
      // Fallback
    } finally {
      setIsLoadingBadges(false);
    }
  };

  useEffect(() => {
    if (studentProfile) {
      fetchBadges();
      setAvatarFailed(false);
    }
  }, [studentProfile, scoreRefreshKey]);

  const handleScoreUpdated = async () => {
    await refreshProfile();
    setScoreRefreshKey((prev) => prev + 1);
  };

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const keys = DASHBOARD_TABS.map((t) => t.key);
    const currentIndex = keys.indexOf(activeTab);
    let nextIndex = -1;

    if (e.key === 'ArrowRight') {
      nextIndex = (currentIndex + 1) % keys.length;
    } else if (e.key === 'ArrowLeft') {
      nextIndex = (currentIndex - 1 + keys.length) % keys.length;
    } else if (e.key === 'Home') {
      nextIndex = 0;
    } else if (e.key === 'End') {
      nextIndex = keys.length - 1;
    }

    if (nextIndex !== -1) {
      e.preventDefault();
      const nextKey = keys[nextIndex];
      setActiveTab(nextKey);
      const nextButton = document.getElementById(`student-tab-${nextKey}`);
      nextButton?.focus();
      nextButton?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    }
  };

  if (isLoading || !studentProfile) {
    return (
      <div
        className="min-h-[calc(100vh-3.5rem)] bg-canvas-soft py-6 sm:py-8 px-4 sm:px-6 lg:px-8"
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

  const earnedBadgesCount = badges.filter((b) => b.is_unlocked).length;

  return (
    <div className="min-h-[calc(100vh-3.5rem)] bg-canvas-soft py-6 sm:py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        {/* Document-style Profile Header */}
        <section
          aria-label="Student profile summary"
          className="rounded-lg border border-hairline bg-surface p-5 sm:p-7"
        >
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-5 border-b border-hairline">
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

          {/* Metric Row */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-5">
            <div className="p-4 rounded-md bg-canvas-soft border border-hairline">
              <p className="text-[13px] font-medium text-ink-muted">Composite score</p>
              <p className="mt-1.5 text-2xl font-bold tracking-heading-3 text-ink tabular-nums">
                {studentProfile.composite_score.toFixed(1)}
                <span className="text-xs font-normal text-ink-muted ml-1">pts</span>
              </p>
            </div>

            <div className="p-4 rounded-md bg-canvas-soft border border-hairline">
              <p className="text-[13px] font-medium text-ink-muted">Cumulative GPA</p>
              <p className="mt-1.5 text-2xl font-bold tracking-heading-3 text-ink tabular-nums">
                {studentProfile.cgpa.toFixed(2)}
                <span className="text-xs font-normal text-ink-muted ml-1">/ 10.00</span>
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
        </section>

        {/* Tabbed Student Workspace */}
        <div className="mt-6">
          <div
            role="tablist"
            aria-label="Student dashboard sections"
            onKeyDown={handleTabKeyDown}
            className="flex items-center gap-1 overflow-x-auto border-b border-hairline"
          >
            {DASHBOARD_TABS.map((tab) => {
              const isSelected = activeTab === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  id={`student-tab-${tab.key}`}
                  aria-selected={isSelected}
                  tabIndex={isSelected ? 0 : -1}
                  onClick={() => setActiveTab(tab.key)}
                  className={`relative flex items-center gap-2 px-4 py-2.5 text-sm font-medium whitespace-nowrap shrink-0 transition-colors duration-150 cursor-pointer ${
                    isSelected
                      ? 'text-primary font-semibold after:absolute after:inset-x-0 after:bottom-0 after:border-b-2 after:border-primary'
                      : 'text-ink-secondary hover:text-ink'
                  }`}
                >
                  {tab.key === 'achievements' && (
                    <Layers className="h-4 w-4" aria-hidden="true" />
                  )}
                  {tab.key === 'breakdown' && (
                    <BarChart3 className="h-4 w-4" aria-hidden="true" />
                  )}
                  {tab.key === 'platforms' && (
                    <Link2 className="h-4 w-4" aria-hidden="true" />
                  )}
                  {tab.key === 'badges' && (
                    <Trophy className="h-4 w-4" aria-hidden="true" />
                  )}
                  <span>{tab.label}</span>
                  {tab.key === 'badges' && (
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-medium tabular-nums border ${
                        isSelected
                          ? 'bg-primary/10 text-primary border-primary/25'
                          : 'bg-surface text-ink-muted border-hairline'
                      }`}
                    >
                      {earnedBadgesCount}/{badges.length}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <div
            role="tabpanel"
            id="student-panel-achievements"
            aria-labelledby="student-tab-achievements"
            hidden={activeTab !== 'achievements'}
            className="pt-5"
          >
            <AchievementSection
              profile={studentProfile}
              onRefresh={handleScoreUpdated}
            />
          </div>

          <div
            role="tabpanel"
            id="student-panel-breakdown"
            aria-labelledby="student-tab-breakdown"
            hidden={activeTab !== 'breakdown'}
            className="pt-5"
          >
            <ScoreBreakdownCard lastUpdated={scoreRefreshKey} />
          </div>

          <div
            role="tabpanel"
            id="student-panel-platforms"
            aria-labelledby="student-tab-platforms"
            hidden={activeTab !== 'platforms'}
            className="pt-5"
          >
            <ConnectedPlatformsSection onScoreUpdated={handleScoreUpdated} />
          </div>

          <div
            role="tabpanel"
            id="student-panel-badges"
            aria-labelledby="student-tab-badges"
            hidden={activeTab !== 'badges'}
            className="pt-5"
          >
            <div className="rounded-lg border border-hairline bg-surface p-6">
              <div className="mb-5 pb-4 border-b border-hairline">
                <h2 className="text-lg font-semibold text-ink">Badges & honors</h2>
                <p className="mt-1 text-[13px] text-ink-muted">
                  Milestones computed from verified academic and technical records.
                </p>
              </div>
              <BadgeGallery badges={badges} isLoading={isLoadingBadges} />
            </div>
          </div>
        </div>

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
          category="certifications"
          allowCategorySelect={true}
          onAdded={handleScoreUpdated}
        />
      </div>
    </div>
  );
};
