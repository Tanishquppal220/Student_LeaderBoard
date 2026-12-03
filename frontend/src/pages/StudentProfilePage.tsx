import React, { useEffect, useState } from 'react';
import {
  User,
  CheckCircle,
  Clock,
  Edit3,
  Award,
  GraduationCap,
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
  { key: 'breakdown', label: 'Score Breakdown' },
  { key: 'platforms', label: 'Connected Platforms' },
  { key: 'badges', label: 'Badges & Honors' },
];

export const StudentProfilePage: React.FC = () => {
  const { studentProfile, refreshProfile, isLoading } = useAuth();
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isAddAchievementOpen, setIsAddAchievementOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<DashboardTab>('achievements');
  const [scoreRefreshKey, setScoreRefreshKey] = useState(0);
  const [badges, setBadges] = useState<BadgeDefinition[]>([]);
  const [isLoadingBadges, setIsLoadingBadges] = useState(false);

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
      <div className="flex min-h-[calc(100vh-3.5rem)] items-center justify-center bg-canvas-soft">
        <div className="flex items-center space-x-2 text-ink-muted">
          <div className="h-5 w-5 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
          <span className="text-sm font-medium">Loading student profile...</span>
        </div>
      </div>
    );
  }

  const earnedBadgesCount = badges.filter((b) => b.is_unlocked).length;

  return (
    <div className="min-h-[calc(100vh-3.5rem)] bg-canvas-soft py-6 sm:py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        {/* Compact Profile Header Card */}
        <div className="rounded-xl border border-hairline bg-surface p-5 sm:p-6 shadow-level-1">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-5 border-b border-hairline">
            <div className="flex items-center space-x-4 min-w-0">
              {studentProfile.github_username ? (
                <img
                  src={`https://github.com/${studentProfile.github_username}.png`}
                  alt={studentProfile.name}
                  className="h-14 w-14 shrink-0 rounded-full border border-hairline object-cover bg-canvas-soft"
                />
              ) : (
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-canvas-soft border border-hairline text-ink-muted">
                  <User className="h-7 w-7 text-primary" />
                </div>
              )}
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="text-xl sm:text-2xl font-bold tracking-heading-2 text-ink truncate">
                    {studentProfile.name}
                  </h1>
                  {studentProfile.is_verified ? (
                    <Badge variant="green" className="space-x-1">
                      <CheckCircle className="h-3 w-3 inline" />
                      <span>Verified Student</span>
                    </Badge>
                  ) : (
                    <Badge variant="orange" className="space-x-1">
                      <Clock className="h-3 w-3 inline" />
                      <span>Pending Verification</span>
                    </Badge>
                  )}
                </div>
                <p className="mt-1 text-xs text-ink-muted flex flex-wrap items-center gap-x-2 gap-y-0.5">
                  <span>
                    Reg No:{' '}
                    <span className="font-mono text-ink font-semibold">
                      {studentProfile.registration_number}
                    </span>
                  </span>
                  <span aria-hidden="true" className="text-hairline-strong">
                    •
                  </span>
                  <span className="font-medium text-ink-secondary">
                    {studentProfile.program || 'BTech'}
                  </span>
                  <span aria-hidden="true" className="text-hairline-strong">
                    •
                  </span>
                  <span>{studentProfile.branch}</span>
                  <span aria-hidden="true" className="text-hairline-strong">
                    •
                  </span>
                  <span>Batch {studentProfile.batch || '2028'}</span>
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <Button
                variant="utility"
                size="sm"
                onClick={() => setIsEditModalOpen(true)}
              >
                <Edit3 className="h-3.5 w-3.5 mr-1.5" />
                Edit Profile
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => setIsAddAchievementOpen(true)}
              >
                <Plus className="h-3.5 w-3.5 mr-1.5" />
                Add Achievement
              </Button>
            </div>
          </div>

          {/* 4 Concise Metric Highlights */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-4">
            <div className="p-3.5 rounded-lg bg-canvas-soft border border-hairline">
              <div className="flex items-center justify-between text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
                <span>Composite Score</span>
                <Award className="h-4 w-4 text-sticker-green" />
              </div>
              <p className="mt-1.5 text-2xl font-bold text-ink">
                {studentProfile.composite_score.toFixed(1)}
                <span className="text-xs font-normal text-ink-muted ml-1">pts</span>
              </p>
            </div>

            <div className="p-3.5 rounded-lg bg-canvas-soft border border-hairline">
              <div className="flex items-center justify-between text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
                <span>Cumulative GPA</span>
                <GraduationCap className="h-4 w-4 text-primary" />
              </div>
              <p className="mt-1.5 text-2xl font-bold text-ink">
                {studentProfile.cgpa.toFixed(2)}
                <span className="text-xs font-normal text-ink-muted ml-1">/ 10.00</span>
              </p>
            </div>

            <div className="p-3.5 rounded-lg bg-canvas-soft border border-hairline">
              <div className="flex items-center justify-between text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
                <span>GitHub Score</span>
                <span className="font-mono text-[11px] font-bold text-ink bg-surface px-1.5 py-0.5 rounded border border-hairline">
                  GH
                </span>
              </div>
              <div className="mt-1.5 flex items-baseline justify-between gap-2">
                <p className="text-2xl font-bold text-ink">
                  {studentProfile.github_score.toFixed(1)}
                </p>
                {studentProfile.github_username && (
                  <a
                    href={`https://github.com/${studentProfile.github_username}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-primary hover:underline font-mono truncate"
                  >
                    @{studentProfile.github_username}
                  </a>
                )}
              </div>
            </div>

            <div className="p-3.5 rounded-lg bg-canvas-soft border border-hairline">
              <div className="flex items-center justify-between text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
                <span>LeetCode Score</span>
                <span className="font-mono text-[11px] font-bold text-sticker-orange bg-surface px-1.5 py-0.5 rounded border border-hairline">
                  LC
                </span>
              </div>
              <div className="mt-1.5 flex items-baseline justify-between gap-2">
                <p className="text-2xl font-bold text-ink">
                  {(studentProfile.leetcode_score || 0).toFixed(1)}
                </p>
                {studentProfile.leetcode_username && (
                  <a
                    href={`https://leetcode.com/${studentProfile.leetcode_username}/`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-primary hover:underline font-mono truncate"
                  >
                    @{studentProfile.leetcode_username}
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>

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
                  className={`relative flex items-center gap-2 px-4 py-2.5 text-sm font-medium whitespace-nowrap shrink-0 transition-colors cursor-pointer ${
                    isSelected
                      ? 'text-primary font-semibold after:absolute after:inset-x-0 after:bottom-0 after:border-b-2 after:border-primary'
                      : 'text-ink-secondary hover:text-ink'
                  }`}
                >
                  {tab.key === 'achievements' && <Layers className="h-4 w-4" />}
                  {tab.key === 'breakdown' && <BarChart3 className="h-4 w-4" />}
                  {tab.key === 'platforms' && <Link2 className="h-4 w-4" />}
                  {tab.key === 'badges' && <Trophy className="h-4 w-4" />}
                  <span>{tab.label}</span>
                  {tab.key === 'badges' && (
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-mono font-semibold border ${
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
            <div className="rounded-xl border border-hairline bg-surface p-6 shadow-level-1">
              <div className="flex items-center gap-2.5 mb-5 pb-3 border-b border-hairline">
                <div className="p-2 rounded-xl bg-amber-500/10 text-amber-600 border border-amber-500/20">
                  <Award className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-ink">
                    Badges & Honors Collection
                  </h2>
                  <p className="text-xs text-ink-muted">
                    Milestones and honors computed in real time from verified profile
                    achievements
                  </p>
                </div>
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

        {/* Quick Add Achievement Modal (with category selector) */}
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
