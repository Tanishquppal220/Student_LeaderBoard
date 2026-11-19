import React, { useEffect, useState, useCallback } from 'react';
import {
  Trophy,
  Code2,
  GraduationCap,
  Sparkles,
  Search,
  RefreshCw,
  Users,
  Zap,
} from 'lucide-react';
import { apiClient } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useLeaderboardSocket } from '../hooks/useLeaderboardSocket';
import { Input } from '../components/ui/Input';
import { PodiumSection } from '../components/leaderboard/PodiumSection';
import { LeaderboardTable } from '../components/leaderboard/LeaderboardTable';
import { MyRankBar } from '../components/leaderboard/MyRankBar';
import { LiveActivityBanner } from '../components/leaderboard/LiveActivityBanner';
import { StudentShowcaseModal } from '../components/leaderboard/StudentShowcaseModal';
import type {
  LeaderboardDimension,
  LeaderboardEvent,
  LeaderboardResponse,
  LeaderboardStudentItem,
  MyRankResponse,
  PodiumResponse,
} from '../types';

const PROGRAM_OPTIONS = ['All Programs', 'BTech', 'MTech', 'BCA', 'MCA', 'BSc', 'MSc'];

const BRANCH_OPTIONS = [
  'All Branches',
  'Computer Science & Engineering (CSE)',
  'Information Technology (IT)',
  'Artificial Intelligence & Data Science (AI/DS)',
  'Electronics & Communication (ECE)',
  'Electrical & Electronics (EEE)',
  'Mechanical Engineering (MECH)',
  'Civil Engineering (CIVIL)',
];

const BATCH_OPTIONS = [
  'All Batches',
  '2024',
  '2025',
  '2026',
  '2027',
  '2028',
  '2029',
  '2030',
];

const DIMENSIONS: Array<{
  id: LeaderboardDimension;
  label: string;
  shortLabel: string;
  icon: React.ElementType;
  description: string;
}> = [
  {
    id: 'overall',
    label: 'Overall Composite',
    shortLabel: 'Overall',
    icon: Trophy,
    description:
      'Weighted 9-dimension composite score evaluating academic & technical excellence.',
  },
  {
    id: 'coding',
    label: 'Coding & Problem Solving',
    shortLabel: 'Coding',
    icon: Code2,
    description:
      'Ranked by GitHub engineering output (stars, PRs) and LeetCode algorithmic solves.',
  },
  {
    id: 'academics',
    label: 'Academics (CGPA)',
    shortLabel: 'Academics',
    icon: GraduationCap,
    description: 'Academic grade point average normalized across college departments.',
  },
  {
    id: 'innovation',
    label: 'Innovation & Building',
    shortLabel: 'Innovation',
    icon: Sparkles,
    description: 'Competitive hackathon placements and deployed technical projects.',
  },
];

export const LeaderboardPage: React.FC = () => {
  const { studentProfile } = useAuth();

  const [dimension, setDimension] = useState<LeaderboardDimension>('overall');
  const [cohortMode, setCohortMode] = useState<'all' | 'my'>('all');

  // Filters
  const [program, setProgram] = useState('All Programs');
  const [branch, setBranch] = useState('All Branches');
  const [batch, setBatch] = useState('All Batches');
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');

  // Pagination & Data
  const [page, setPage] = useState(1);
  const [leaderboardData, setLeaderboardData] = useState<LeaderboardResponse | null>(
    null
  );
  const [podiumData, setPodiumData] = useState<PodiumResponse | null>(null);
  const [myRankData, setMyRankData] = useState<MyRankResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Showcase Modal State
  const [selectedStudent, setSelectedStudent] = useState<LeaderboardStudentItem | null>(
    null
  );
  const [isShowcaseOpen, setIsShowcaseOpen] = useState(false);

  // Real-Time Interactivity State
  const [isLiveEnabled, setIsLiveEnabled] = useState(true);
  const [recentlyUpdatedId, setRecentlyUpdatedId] = useState<string | null>(null);
  const [rankDeltas, setRankDeltas] = useState<Record<string, number>>({});
  const [activeBannerEvent, setActiveBannerEvent] = useState<LeaderboardEvent | null>(
    null
  );

  // Debounce search input
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 300);
    return () => clearTimeout(handler);
  }, [search]);

  // Handle Cohort quick-switch
  const handleCohortToggle = (mode: 'all' | 'my') => {
    setCohortMode(mode);
    setPage(1);
    if (mode === 'my' && studentProfile) {
      setProgram(studentProfile.program || 'All Programs');
      setBranch(studentProfile.branch || 'All Branches');
      setBatch(studentProfile.batch ? studentProfile.batch.toString() : 'All Batches');
    } else {
      setProgram('All Programs');
      setBranch('All Branches');
      setBatch('All Batches');
    }
  };

  // Fetch Leaderboard and Podium
  const fetchLeaderboard = useCallback(async () => {
    try {
      setIsLoading(true);

      const params: Record<string, string | number> = {
        dimension,
        page,
        size: 20,
      };

      if (program !== 'All Programs') params.program = program;
      if (branch !== 'All Branches') params.branch = branch;
      if (batch !== 'All Batches') params.batch = parseInt(batch, 10);
      if (debouncedSearch.trim()) params.search = debouncedSearch.trim();

      const [boardRes, podiumRes] = await Promise.all([
        apiClient.get<LeaderboardResponse>('/leaderboard', { params }),
        apiClient.get<PodiumResponse>('/leaderboard/podium', {
          params: {
            dimension,
            program: program !== 'All Programs' ? program : undefined,
            branch: branch !== 'All Branches' ? branch : undefined,
            batch: batch !== 'All Batches' ? parseInt(batch, 10) : undefined,
          },
        }),
      ]);

      setLeaderboardData(boardRes.data);
      setPodiumData(podiumRes.data);
    } catch (err: unknown) {
      console.error('Failed to load leaderboard data:', err);
    } finally {
      setIsLoading(false);
    }
  }, [dimension, program, branch, batch, debouncedSearch, page]);

  // Fetch current user rank if logged in as student
  const fetchMyRank = useCallback(async () => {
    if (!studentProfile) return;
    try {
      const res = await apiClient.get<MyRankResponse>('/leaderboard/rank/me', {
        params: { dimension },
      });
      setMyRankData(res.data);
    } catch {
      // Graceful fallback if rank not found
      setMyRankData(null);
    }
  }, [studentProfile, dimension]);

  // Handle incoming live events from WebSocket
  const handleLiveEvent = useCallback(
    (event: LeaderboardEvent) => {
      if (event.type === 'CONNECTED' || event.type === 'PONG') return;

      setActiveBannerEvent(event);

      if (event.type === 'SCORE_UPDATED' || event.type === 'PODIUM_CHANGED') {
        if (event.student_id) {
          setRecentlyUpdatedId(event.student_id);
          setTimeout(() => {
            setRecentlyUpdatedId(null);
          }, 4000);

          if (event.rank_delta !== undefined && event.rank_delta !== 0) {
            setRankDeltas((prev) => ({
              ...prev,
              [event.student_id!]: event.rank_delta!,
            }));
          }
        }

        if (studentProfile && event.student_id === studentProfile.id) {
          fetchMyRank();
        }

        fetchLeaderboard();
      } else if (
        event.type === 'FORMULA_UPDATED' ||
        event.type === 'BATCH_RECALCULATION_COMPLETED' ||
        event.type === 'STUDENT_VERIFIED' ||
        event.type === 'STUDENT_UNVERIFIED' ||
        event.type === 'STUDENT_REMOVED'
      ) {
        fetchLeaderboard();
        fetchMyRank();
      }
    },
    [studentProfile, fetchMyRank, fetchLeaderboard]
  );

  const { connectionStatus } = useLeaderboardSocket({
    enabled: isLiveEnabled,
    onEvent: handleLiveEvent,
  });

  useEffect(() => {
    fetchLeaderboard();
  }, [fetchLeaderboard]);

  useEffect(() => {
    fetchMyRank();
  }, [fetchMyRank]);

  // Jump to my row in the table
  const handleJumpToRow = () => {
    if (!studentProfile) return;
    const element = document.getElementById(`student-row-${studentProfile.id}`);
    if (element) {
      element.scrollIntoView({ behavior: 'smooth', block: 'center' });
      element.classList.add('ring-2', 'ring-primary');
      setTimeout(() => {
        element.classList.remove('ring-2', 'ring-primary');
      }, 2000);
    } else {
      // If student is on a different page or cohort filter, switch to my cohort
      handleCohortToggle('my');
    }
  };

  const handleOpenShowcase = (student: LeaderboardStudentItem) => {
    setSelectedStudent(student);
    setIsShowcaseOpen(true);
  };

  const activeDimObj = DIMENSIONS.find((d) => d.id === dimension) || DIMENSIONS[0];

  return (
    <div className="min-h-[calc(100vh-3.5rem)] bg-canvas-soft pb-24 pt-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        {/* Page Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-hairline">
          <div>
            <div className="flex items-center space-x-2">
              <span className="p-2 rounded-xl bg-primary/10 text-primary border border-primary/20">
                <Trophy className="h-6 w-6" />
              </span>
              <div>
                <h1 className="text-2xl sm:text-3xl font-bold tracking-heading-1 text-ink">
                  Student Hall of Fame
                </h1>
                <p className="text-xs text-ink-muted mt-0.5">
                  Real-time multi-dimensional leaderboard evaluating verified
                  achievements.
                </p>
              </div>
            </div>
          </div>

          {/* Status Controls */}
          <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
            {/* Live Sync Status Indicator */}
            {isLiveEnabled && connectionStatus === 'connected' ? (
              <div
                title="Connected to real-time event stream"
                className="inline-flex items-center gap-2 h-8 px-3 rounded-full bg-surface border border-hairline shadow-level-1 text-xs"
              >
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                </span>
                <span className="font-medium text-ink">Live Sync</span>
              </div>
            ) : isLiveEnabled && connectionStatus === 'connecting' ? (
              <div
                title="Reconnecting to real-time event stream..."
                className="inline-flex items-center gap-2 h-8 px-3 rounded-full bg-surface border border-hairline shadow-level-1 text-xs"
              >
                <span className="h-2 w-2 rounded-full bg-amber-500 animate-pulse"></span>
                <span className="font-medium text-ink">Connecting...</span>
              </div>
            ) : (
              <div
                title={
                  !isLiveEnabled
                    ? 'Live updates paused'
                    : 'Real-time live sync disconnected'
                }
                className="inline-flex items-center gap-2 h-8 px-3 rounded-full bg-surface border border-hairline shadow-level-1 text-xs"
              >
                <span className="h-2 w-2 rounded-full bg-ink-faint"></span>
                <span className="font-medium text-ink-muted">
                  {!isLiveEnabled ? 'Stream Paused' : 'Offline'}
                </span>
              </div>
            )}

            {/* Live Toggle */}
            <button
              type="button"
              onClick={() => setIsLiveEnabled(!isLiveEnabled)}
              title={
                isLiveEnabled
                  ? 'Click to pause live updates'
                  : 'Click to resume live updates'
              }
              className="inline-flex items-center gap-1.5 h-8 px-3 rounded-full bg-surface border border-hairline shadow-level-1 text-xs font-medium transition-all hover:bg-canvas-soft hover:border-ink-faint/30 cursor-pointer"
            >
              <Zap
                className={`h-3.5 w-3.5 transition-colors ${
                  isLiveEnabled ? 'fill-emerald-500 text-emerald-600' : 'text-ink-faint'
                }`}
              />
              <span
                className={isLiveEnabled ? 'font-semibold text-ink' : 'text-ink-muted'}
              >
                {isLiveEnabled ? 'Live On' : 'Paused'}
              </span>
            </button>

            {/* College Total Verified Count */}
            {leaderboardData && (
              <div className="inline-flex items-center gap-1.5 h-8 px-3 rounded-full bg-surface border border-hairline shadow-level-1 text-xs">
                <Users className="h-3.5 w-3.5 text-primary" />
                <span className="font-semibold text-ink">{leaderboardData.total}</span>
                <span className="text-ink-muted">Verified</span>
              </div>
            )}
          </div>
        </div>

        {/* Dimension Tabs */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mt-6">
          {DIMENSIONS.map((dim) => {
            const Icon = dim.icon;
            const isSelected = dimension === dim.id;
            return (
              <button
                key={dim.id}
                onClick={() => {
                  setDimension(dim.id);
                  setPage(1);
                }}
                className={`flex items-center space-x-2.5 p-3 rounded-xl border text-left transition-all ${
                  isSelected
                    ? 'border-primary bg-surface shadow-level-1 text-primary'
                    : 'border-hairline bg-surface/50 text-ink-muted hover:bg-surface hover:text-ink'
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    isSelected ? 'text-primary' : 'text-ink-muted'
                  }`}
                />
                <div className="min-w-0">
                  <span className="font-bold text-xs block truncate">
                    {dim.shortLabel}
                  </span>
                  <span className="text-[10px] text-ink-muted truncate block">
                    {dim.id === 'overall'
                      ? 'Composite'
                      : dim.id === 'coding'
                        ? 'GH + LeetCode'
                        : dim.id === 'academics'
                          ? 'CGPA'
                          : 'Hacks & Projects'}
                  </span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Cohort Quick-Switch & Filter Section */}
        <div className="mt-6 rounded-xl border border-hairline bg-surface p-4 sm:p-5 shadow-level-1 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            {/* Quick Cohort Pills */}
            <div className="flex items-center space-x-2">
              <span className="text-xs uppercase font-bold tracking-eyebrow text-ink-muted mr-1">
                View:
              </span>
              <button
                onClick={() => handleCohortToggle('all')}
                className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition-all ${
                  cohortMode === 'all'
                    ? 'border-primary bg-primary text-white shadow-xs'
                    : 'border-hairline bg-canvas-soft text-ink-muted hover:text-ink'
                }`}
              >
                All College Directory
              </button>
              {studentProfile && (
                <button
                  onClick={() => handleCohortToggle('my')}
                  className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition-all ${
                    cohortMode === 'my'
                      ? 'border-primary bg-primary text-white shadow-xs'
                      : 'border-hairline bg-canvas-soft text-ink-muted hover:text-ink'
                  }`}
                >
                  My Cohort ({studentProfile.program} {studentProfile.branch}{' '}
                  {studentProfile.batch})
                </button>
              )}
            </div>

            {/* Clear Filters Reset */}
            {(program !== 'All Programs' ||
              branch !== 'All Branches' ||
              batch !== 'All Batches' ||
              search.trim() !== '') && (
              <button
                onClick={() => {
                  setProgram('All Programs');
                  setBranch('All Branches');
                  setBatch('All Batches');
                  setSearch('');
                  setCohortMode('all');
                  setPage(1);
                }}
                className="text-xs text-primary hover:underline font-medium inline-flex items-center gap-1 self-start sm:self-auto"
              >
                <RefreshCw className="h-3 w-3" /> Reset Filters
              </button>
            )}
          </div>

          {/* Filter Dropdowns & Search */}
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 pt-3 border-t border-hairline">
            {/* Search Input */}
            <div>
              <label className="block text-[11px] font-semibold text-ink-muted uppercase tracking-eyebrow mb-1">
                Search Student
              </label>
              <div className="relative">
                <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-ink-muted" />
                <Input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Name or Reg No..."
                  className="pl-8 text-xs py-1.5 h-8"
                />
              </div>
            </div>

            {/* Program Filter */}
            <div>
              <label className="block text-[11px] font-semibold text-ink-muted uppercase tracking-eyebrow mb-1">
                Program
              </label>
              <select
                value={program}
                onChange={(e) => {
                  setProgram(e.target.value);
                  setCohortMode('all');
                  setPage(1);
                }}
                className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary h-8"
              >
                {PROGRAM_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            {/* Branch Filter */}
            <div>
              <label className="block text-[11px] font-semibold text-ink-muted uppercase tracking-eyebrow mb-1">
                Branch
              </label>
              <select
                value={branch}
                onChange={(e) => {
                  setBranch(e.target.value);
                  setCohortMode('all');
                  setPage(1);
                }}
                className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary h-8 truncate"
              >
                {BRANCH_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            {/* Batch Filter */}
            <div>
              <label className="block text-[11px] font-semibold text-ink-muted uppercase tracking-eyebrow mb-1">
                Passing Batch
              </label>
              <select
                value={batch}
                onChange={(e) => {
                  setBatch(e.target.value);
                  setCohortMode('all');
                  setPage(1);
                }}
                className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary h-8"
              >
                {BATCH_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* Real-Time Live Activity Notification Banner */}
        <div className="mt-4">
          <LiveActivityBanner
            event={activeBannerEvent}
            onDismiss={() => setActiveBannerEvent(null)}
          />
        </div>

        {/* Grand Podium Section (Top 3) */}
        <div className="mt-6">
          <PodiumSection
            podium={podiumData}
            dimensionName={activeDimObj.shortLabel}
            onSelectStudent={handleOpenShowcase}
          />
        </div>

        {/* Leaderboard Table (Ranks 1 to N) */}
        <div className="mt-6">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm uppercase font-bold tracking-eyebrow text-ink-muted">
              Rankings Directory ({leaderboardData?.total || 0})
            </h2>
            <span className="text-xs text-ink-muted">
              Click any student row to view verified portfolio
            </span>
          </div>

          <LeaderboardTable
            students={leaderboardData?.items || []}
            isLoading={isLoading}
            page={page}
            pages={leaderboardData?.pages || 1}
            total={leaderboardData?.total || 0}
            dimensionName={activeDimObj.shortLabel}
            currentStudentId={studentProfile?.id}
            rankDeltas={rankDeltas}
            recentlyUpdatedId={recentlyUpdatedId}
            onPageChange={(p) => setPage(p)}
            onSelectStudent={handleOpenShowcase}
          />
        </div>
      </div>

      {/* Sticky Bottom "My Rank" Bar */}
      <MyRankBar
        rankData={myRankData}
        dimensionName={activeDimObj.shortLabel}
        onJumpToRow={handleJumpToRow}
      />

      {/* Verified Student Showcase Modal */}
      <StudentShowcaseModal
        studentId={selectedStudent?.id || null}
        isOpen={isShowcaseOpen}
        onClose={() => {
          setIsShowcaseOpen(false);
          setSelectedStudent(null);
        }}
      />
    </div>
  );
};
