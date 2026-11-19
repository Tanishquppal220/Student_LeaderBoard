import React, { useEffect, useState } from 'react';
import { User, CheckCircle, Clock, Edit3, Award, GraduationCap } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiClient } from '../api/client';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { ProfileEditModal } from '../components/student/ProfileEditModal';
import { AchievementSection } from '../components/student/AchievementSection';
import { ConnectedPlatformsSection } from '../components/student/ConnectedPlatformsSection';
import { ScoreBreakdownCard } from '../components/student/ScoreBreakdownCard';
import { BadgeGallery } from '../components/badges/BadgeGallery';
import type { BadgeDefinition, StudentBadgesResponse } from '../types';

export const StudentProfilePage: React.FC = () => {
  const { studentProfile, refreshProfile, isLoading } = useAuth();
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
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

  return (
    <div className="min-h-[calc(100vh-3.5rem)] bg-canvas-soft py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        {/* Profile Card */}
        <div className="rounded-xl border border-hairline bg-surface p-6 sm:p-8 shadow-level-1">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-6 border-b border-hairline">
            <div className="flex items-center space-x-4">
              {studentProfile.github_username ? (
                <img
                  src={`https://github.com/${studentProfile.github_username}.png`}
                  alt={studentProfile.name}
                  className="h-16 w-16 rounded-full border border-hairline object-cover"
                />
              ) : (
                <div className="flex h-16 w-16 items-center justify-center rounded-full bg-canvas-soft border border-hairline text-ink-muted">
                  <User className="h-8 w-8 text-primary" />
                </div>
              )}
              <div>
                <div className="flex items-center space-x-3">
                  <h1 className="text-2xl font-bold tracking-heading-2 text-ink">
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
                <div className="flex flex-wrap items-center gap-2 mt-1.5 text-xs text-ink-muted">
                  <span>
                    Registration No:{' '}
                    <span className="font-mono text-ink font-semibold">
                      {studentProfile.registration_number}
                    </span>
                  </span>
                  <span className="text-hairline">•</span>
                  <Badge variant="sky">{studentProfile.program || 'BTech'}</Badge>
                  <Badge variant="default">{studentProfile.branch}</Badge>
                  <Badge variant="purple">Batch {studentProfile.batch || '2028'}</Badge>
                </div>
              </div>
            </div>

            <Button
              variant="utility"
              size="sm"
              onClick={() => setIsEditModalOpen(true)}
            >
              <Edit3 className="h-3.5 w-3.5 mr-1.5" />
              Edit CGPA & GitHub
            </Button>
          </div>

          {/* Metric Highlights */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-6">
            <div className="p-4 rounded-lg bg-canvas-soft border border-hairline">
              <div className="flex items-center justify-between text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
                <span>Cumulative GPA</span>
                <GraduationCap className="h-4 w-4 text-primary" />
              </div>
              <p className="mt-2 text-2xl font-bold text-ink">
                {studentProfile.cgpa.toFixed(2)}
                <span className="text-xs font-normal text-ink-muted ml-1">/ 10.00</span>
              </p>
            </div>

            <div className="p-4 rounded-lg bg-canvas-soft border border-hairline">
              <div className="flex items-center justify-between text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
                <span>Composite Score</span>
                <Award className="h-4 w-4 text-sticker-green" />
              </div>
              <p className="mt-2 text-2xl font-bold text-ink">
                {studentProfile.composite_score.toFixed(1)}
                <span className="text-xs font-normal text-ink-muted ml-1">pts</span>
              </p>
            </div>

            <div className="p-4 rounded-lg bg-canvas-soft border border-hairline">
              <div className="flex items-center justify-between text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
                <span>GitHub Score</span>
                <span className="font-mono text-[11px] font-bold text-ink bg-surface px-1.5 py-0.5 rounded border border-hairline">
                  GH
                </span>
              </div>
              <div className="mt-2 flex items-baseline justify-between">
                <p className="text-2xl font-bold text-ink">
                  {studentProfile.github_score.toFixed(1)}
                </p>
                {studentProfile.github_username && (
                  <a
                    href={`https://github.com/${studentProfile.github_username}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-primary hover:underline font-mono"
                  >
                    @{studentProfile.github_username}
                  </a>
                )}
              </div>
            </div>

            <div className="p-4 rounded-lg bg-canvas-soft border border-hairline">
              <div className="flex items-center justify-between text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
                <span>LeetCode Score</span>
                <span className="font-mono text-[11px] font-bold text-sticker-orange bg-surface px-1.5 py-0.5 rounded border border-hairline">
                  LC
                </span>
              </div>
              <div className="mt-2 flex items-baseline justify-between">
                <p className="text-2xl font-bold text-ink">
                  {(studentProfile.leetcode_score || 0).toFixed(1)}
                </p>
                {studentProfile.leetcode_username && (
                  <a
                    href={`https://leetcode.com/${studentProfile.leetcode_username}/`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-primary hover:underline font-mono"
                  >
                    @{studentProfile.leetcode_username}
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Score Breakdown Visualizer */}
        <ScoreBreakdownCard lastUpdated={scoreRefreshKey} />

        {/* Connected External Coding Platforms */}
        <ConnectedPlatformsSection onScoreUpdated={handleScoreUpdated} />

        {/* Badges & University Honors Gallery */}
        <div className="mt-8 rounded-xl border border-hairline bg-surface p-6 shadow-level-1">
          <div className="flex items-center gap-2.5 mb-5 pb-3 border-b border-hairline">
            <div className="p-2 rounded-xl bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20">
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

        {/* 8-Dimension Achievement Portfolio */}
        <AchievementSection profile={studentProfile} onRefresh={handleScoreUpdated} />

        {/* Profile Edit Modal */}
        <ProfileEditModal
          isOpen={isEditModalOpen}
          onClose={() => setIsEditModalOpen(false)}
          profile={studentProfile}
          onUpdated={handleScoreUpdated}
        />
      </div>
    </div>
  );
};
