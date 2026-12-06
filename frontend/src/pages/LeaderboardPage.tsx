import React, { useEffect, useState, useCallback, useMemo } from 'react';
import {
  Search,
  RotateCcw,
  SlidersHorizontal,
  Scale,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { apiClient } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useLeaderboardSocket } from '../hooks/useLeaderboardSocket';
import { Input } from '../components/ui/Input';
import { Button } from '../components/ui/Button';
import { PodiumSection } from '../components/leaderboard/PodiumSection';
import { LeaderboardTable } from '../components/leaderboard/LeaderboardTable';
import { MyRankBar } from '../components/leaderboard/MyRankBar';
import { LiveActivityBanner } from '../components/leaderboard/LiveActivityBanner';
import { StudentShowcaseModal } from '../components/leaderboard/StudentShowcaseModal';
import { PROGRAM_OPTIONS, BRANCH_OPTIONS, BATCH_OPTIONS } from '../constants/academics';
import type {
  LeaderboardDimension,
  LeaderboardEvent,
  LeaderboardResponse,
  LeaderboardSortBy,
  LeaderboardStudentItem,
  MyRankResponse,
  PodiumResponse,
  SortOrder,
} from '../types';

const DIMENSIONS: Array<{
  id: LeaderboardDimension;
  label: string;
  shortLabel: string;
  subtitle: string;
}> = [
  {
    id: 'overall',
    label: 'Overall composite',
    shortLabel: 'Overall',
    subtitle: '9-parameter score',
  },
  {
    id: 'coding',
    label: 'Coding & problem solving',
    shortLabel: 'Coding',
    subtitle: 'GitHub & LeetCode',
  },
  {
    id: 'academics',
    label: 'Academics (CGPA)',
    shortLabel: 'Academics',
    subtitle: 'Normalized CGPA',
  },
  {
    id: 'innovation',
    label: 'Innovation & building',
    shortLabel: 'Innovation',
    subtitle: 'Projects & hackathons',
  },
];

const TOP_LIMIT_OPTIONS: Array<{ label: string; value: number }> = [
  { label: '10 rows', value: 10 },
  { label: '20 rows', value: 20 },
  { label: '50 rows', value: 50 },
  { label: '100 rows', value: 100 },
];

const MIN_CGPA_OPTIONS: Array<{ label: string; value: string }> = [
  { label: 'Any CGPA', value: '' },
  { label: '7.0+ CGPA', value: '7.0' },
  { label: '7.5+ CGPA', value: '7.5' },
  { label: '8.0+ CGPA', value: '8.0' },
  { label: '8.5+ CGPA', value: '8.5' },
  { label: '9.0+ CGPA', value: '9.0' },
];

const SORT_BY_OPTIONS: Array<{ label: string; value: LeaderboardSortBy }> = [
  { label: 'Dimension Score', value: 'dimension' },
  { label: 'Composite Score', value: 'composite' },
  { label: 'CGPA', value: 'cgpa' },
  { label: 'GitHub', value: 'github' },
  { label: 'LeetCode', value: 'leetcode' },
  { label: 'Innovation', value: 'innovation' },
];

const CRITERIA_PRESETS: Array<{
  label: string;
  coding: number;
  academics: number;
  innovation: number;
}> = [
  { label: 'Balanced', coding: 40, academics: 35, innovation: 25 },
  { label: 'Coding-first', coding: 65, academics: 15, innovation: 20 },
  { label: 'Academic honors', coding: 20, academics: 65, innovation: 15 },
];

export const LeaderboardPage: React.FC = () => {
  const { studentProfile } = useAuth();

  const [dimension, setDimension] = useState<LeaderboardDimension>('overall');
  const [cohortMode, setCohortMode] = useState<'all' | 'my'>('all');
  const [activePanel, setActivePanel] = useState<'none' | 'filters' | 'weights'>(
    'none'
  );

  // Filters & Shortlist Controls
  const [program, setProgram] = useState('All Programs');
  const [branch, setBranch] = useState('All Branches');
  const [batch, setBatch] = useState('All Batches');
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [limit, setLimit] = useState<number>(20);
  const [minCgpa, setMinCgpa] = useState<string>('');
  const [sortBy, setSortBy] = useState<LeaderboardSortBy>('dimension');
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc');

  // Inline Custom Criteria Weights (inside Advanced panel)
  const [useCustomWeights, setUseCustomWeights] = useState(false);
  const [weightCoding, setWeightCoding] = useState<number>(40);
  const [weightAcademics, setWeightAcademics] = useState<number>(35);
  const [weightInnovation, setWeightInnovation] = useState<number>(25);
  const [debouncedWeights, setDebouncedWeights] = useState<{
    enabled: boolean;
    coding: number;
    academics: number;
    innovation: number;
  }>({
    enabled: false,
    coding: 40,
    academics: 35,
    innovation: 25,
  });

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

  // Debounce custom criteria weights so slider adjustments feel smooth
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedWeights({
        enabled: useCustomWeights,
        coding: weightCoding,
        academics: weightAcademics,
        innovation: weightInnovation,
      });
      setPage(1);
    }, 180);
    return () => clearTimeout(handler);
  }, [useCustomWeights, weightCoding, weightAcademics, weightInnovation]);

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

  const handleResetFilters = () => {
    setProgram('All Programs');
    setBranch('All Branches');
    setBatch('All Batches');
    setSearch('');
    setDebouncedSearch('');
    setLimit(20);
    setMinCgpa('');
    setSortBy('dimension');
    setSortOrder('desc');
    setUseCustomWeights(false);
    setWeightCoding(40);
    setWeightAcademics(35);
    setWeightInnovation(25);
    setCohortMode('all');
    setPage(1);
  };

  const filterOverrideCount = [
    program !== 'All Programs',
    branch !== 'All Branches',
    batch !== 'All Batches',
    limit !== 20,
    minCgpa !== '',
    sortBy !== 'dimension',
    sortOrder !== 'desc',
  ].filter(Boolean).length;

  const hasActiveFilters =
    search.trim() !== '' || filterOverrideCount > 0 || useCustomWeights;

  // Fetch Leaderboard and Podium
  const fetchLeaderboard = useCallback(async () => {
    try {
      setIsLoading(true);

      const parsedMinCgpa = minCgpa ? parseFloat(minCgpa) : undefined;
      const params: Record<string, string | number> = {
        dimension,
        page,
        size: limit,
        sort_order: sortOrder,
      };

      if (program !== 'All Programs') params.program = program;
      if (branch !== 'All Branches') params.branch = branch;
      if (batch !== 'All Batches') params.batch = parseInt(batch, 10);
      if (debouncedSearch.trim()) params.search = debouncedSearch.trim();
      if (parsedMinCgpa !== undefined && !Number.isNaN(parsedMinCgpa)) {
        params.min_cgpa = parsedMinCgpa;
      }
      if (sortBy !== 'dimension') {
        params.sort_by = sortBy;
      }

      const totalCustomWeight =
        debouncedWeights.coding +
        debouncedWeights.academics +
        debouncedWeights.innovation;
      if (debouncedWeights.enabled && totalCustomWeight > 0) {
        params.w_coding = debouncedWeights.coding;
        params.w_academics = debouncedWeights.academics;
        params.w_innovation = debouncedWeights.innovation;
      }

      const [boardRes, podiumRes] = await Promise.all([
        apiClient.get<LeaderboardResponse>('/leaderboard', { params }),
        apiClient.get<PodiumResponse>('/leaderboard/podium', {
          params: {
            dimension,
            program: program !== 'All Programs' ? program : undefined,
            branch: branch !== 'All Branches' ? branch : undefined,
            batch: batch !== 'All Batches' ? parseInt(batch, 10) : undefined,
            min_cgpa:
              parsedMinCgpa !== undefined && !Number.isNaN(parsedMinCgpa)
                ? parsedMinCgpa
                : undefined,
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
  }, [
    dimension,
    program,
    branch,
    batch,
    debouncedSearch,
    limit,
    minCgpa,
    sortBy,
    sortOrder,
    debouncedWeights,
    page,
  ]);

  // Fetch current user rank if logged in as student
  const fetchMyRank = useCallback(async () => {
    if (!studentProfile) return;
    try {
      const res = await apiClient.get<MyRankResponse>('/leaderboard/rank/me', {
        params: { dimension },
      });
      setMyRankData(res.data);
    } catch {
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
      element.focus();
    } else {
      handleCohortToggle('my');
    }
  };

  const handleOpenShowcase = (student: LeaderboardStudentItem) => {
    setSelectedStudent(student);
    setIsShowcaseOpen(true);
  };

  const handleCloseShowcase = useCallback(() => {
    setIsShowcaseOpen(false);
    setSelectedStudent(null);
  }, []);

  const activeDimObj = DIMENSIONS.find((d) => d.id === dimension) || DIMENSIONS[0];

  const weightSum = weightCoding + weightAcademics + weightInnovation;
  const normalizedWeights = useMemo(() => {
    if (weightSum <= 0) {
      return { coding: 0, academics: 0, innovation: 0 };
    }
    return {
      coding: Math.round((weightCoding / weightSum) * 100),
      academics: Math.round((weightAcademics / weightSum) * 100),
      innovation: Math.round((weightInnovation / weightSum) * 100),
    };
  }, [weightCoding, weightAcademics, weightInnovation, weightSum]);

  const liveDotClass =
    isLiveEnabled && connectionStatus === 'connected'
      ? 'bg-sticker-green'
      : isLiveEnabled && connectionStatus === 'connecting'
        ? 'bg-sticker-orange'
        : 'bg-ink-faint';

  const liveStatusLabel =
    isLiveEnabled && connectionStatus === 'connected'
      ? 'Live sync on'
      : isLiveEnabled && connectionStatus === 'connecting'
        ? 'Connecting'
        : !isLiveEnabled
          ? 'Live sync paused'
          : 'Live sync offline';

  return (
    <div className="min-h-full bg-canvas-soft pb-24 pt-8">
      <div className="wrap space-y-6">
        {/* Minimal Page Header */}
        <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-hairline">
          <div>
            <h1 className="text-[26px] sm:text-[30px] font-bold tracking-heading-1 text-ink leading-tight">
              Leaderboard
            </h1>
            <p className="text-sm text-ink-muted mt-0.5">
              Verified student rankings across academic and technical milestones.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
            {leaderboardData && (
              <span className="inline-flex items-center h-8 px-3 rounded-md border border-hairline bg-surface text-[13px] text-ink-secondary tabular-nums">
                <strong className="font-semibold text-ink mr-1">
                  {leaderboardData.total}
                </strong>
                verified
              </span>
            )}

            <button
              type="button"
              onClick={() => setIsLiveEnabled((prev) => !prev)}
              aria-pressed={isLiveEnabled}
              title={
                isLiveEnabled ? 'Pause live leaderboard updates' : 'Resume live updates'
              }
              className="inline-flex items-center gap-2 h-8 px-3 rounded-md border border-hairline bg-surface text-[13px] font-medium text-ink transition-colors duration-150 hover:bg-canvas-soft cursor-pointer"
            >
              <span
                className={`h-2 w-2 rounded-full ${liveDotClass}`}
                aria-hidden="true"
              />
              <span>{liveStatusLabel}</span>
            </button>
          </div>
        </header>

        {/* Compact Dimension Switcher + Minimal Toolbar */}
        <div className="space-y-3">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            {/* Compact Segmented Dimension Tabs */}
            <div
              role="tablist"
              aria-label="Evaluation dimensions"
              className="inline-flex flex-wrap items-center rounded-lg border border-hairline bg-surface p-1 gap-1 self-start"
            >
              {DIMENSIONS.map((dim) => {
                const isSelected = dimension === dim.id;
                return (
                  <button
                    key={dim.id}
                    type="button"
                    role="tab"
                    aria-selected={isSelected}
                    title={dim.subtitle}
                    onClick={() => {
                      setDimension(dim.id);
                      setPage(1);
                    }}
                    className={`px-3 py-1.5 rounded-md text-[13px] font-medium transition-colors duration-150 cursor-pointer ${
                      isSelected
                        ? 'bg-primary text-on-primary shadow-2xs'
                        : 'text-ink-secondary hover:text-ink hover:bg-canvas-soft'
                    }`}
                  >
                    {dim.shortLabel}
                  </button>
                );
              })}
            </div>

            {/* Minimal Single-Row Controls: Search + Cohort Toggle + Advanced Toggle */}
            <div className="flex flex-wrap items-center gap-2 flex-1 md:justify-end">
              <div className="relative flex-1 min-w-[200px] md:max-w-xs">
                <Search
                  className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-ink-muted"
                  aria-hidden="true"
                />
                <Input
                  id="leaderboard-search"
                  aria-label="Search student"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search name, reg. no., or GitHub"
                  className="pl-8 h-9 text-[13px] bg-surface"
                />
              </div>

              {studentProfile && (
                <div className="inline-flex rounded-md border border-hairline bg-surface p-0.5 h-9 items-center">
                  <button
                    type="button"
                    onClick={() => handleCohortToggle('all')}
                    className={`px-2.5 py-1 rounded-xs text-xs font-medium transition-colors duration-150 cursor-pointer ${
                      cohortMode === 'all'
                        ? 'bg-canvas-soft text-ink'
                        : 'text-ink-muted hover:text-ink'
                    }`}
                  >
                    All
                  </button>
                  <button
                    type="button"
                    onClick={() => handleCohortToggle('my')}
                    className={`px-2.5 py-1 rounded-xs text-xs font-medium transition-colors duration-150 cursor-pointer ${
                      cohortMode === 'my'
                        ? 'bg-primary/10 text-primary'
                        : 'text-ink-muted hover:text-ink'
                    }`}
                  >
                    My cohort
                  </button>
                </div>
              )}

              <Button
                type="button"
                variant="utility"
                size="sm"
                aria-expanded={activePanel === 'filters'}
                onClick={() =>
                  setActivePanel((prev) => (prev === 'filters' ? 'none' : 'filters'))
                }
                className={`h-9 px-3 text-[13px] ${
                  filterOverrideCount > 0 ? 'border-primary text-primary' : ''
                }`}
              >
                <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  Filters
                  {filterOverrideCount > 0 ? ` (${filterOverrideCount})` : ''}
                </span>
                {activePanel === 'filters' ? (
                  <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                )}
              </Button>

              <Button
                type="button"
                variant="utility"
                size="sm"
                aria-expanded={activePanel === 'weights'}
                onClick={() =>
                  setActivePanel((prev) => (prev === 'weights' ? 'none' : 'weights'))
                }
                className={`h-9 px-3 text-[13px] ${
                  useCustomWeights ? 'border-primary text-primary' : ''
                }`}
              >
                <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  Weights
                  {useCustomWeights
                    ? ` (${normalizedWeights.coding}/${normalizedWeights.academics}/${normalizedWeights.innovation})`
                    : ''}
                </span>
                {activePanel === 'weights' ? (
                  <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                )}
              </Button>

              {hasActiveFilters && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={handleResetFilters}
                  className="h-9"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Reset</span>
                </Button>
              )}
            </div>
          </div>

          {/* Collapsible Panel 1: Cohort & Sorting Filters */}
          {activePanel === 'filters' && (
            <section
              aria-label="Cohort and sorting filters"
              className="rounded-lg border border-hairline bg-surface p-4 sm:p-5 space-y-4"
            >
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-eyebrow text-ink-muted mb-2.5">
                  Academic cohort
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div>
                    <label
                      htmlFor="leaderboard-program"
                      className="block text-xs font-medium text-ink-secondary mb-1"
                    >
                      Program
                    </label>
                    <select
                      id="leaderboard-program"
                      value={program}
                      onChange={(e) => {
                        setProgram(e.target.value);
                        setCohortMode('all');
                        setPage(1);
                      }}
                      className="w-full h-9 rounded-xs border border-hairline bg-surface px-2.5 text-[13px] text-ink hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="All Programs">All Programs</option>
                      {PROGRAM_OPTIONS.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="leaderboard-branch"
                      className="block text-xs font-medium text-ink-secondary mb-1"
                    >
                      Branch / specialization
                    </label>
                    <select
                      id="leaderboard-branch"
                      value={branch}
                      onChange={(e) => {
                        setBranch(e.target.value);
                        setCohortMode('all');
                        setPage(1);
                      }}
                      className="w-full h-9 rounded-xs border border-hairline bg-surface px-2.5 text-[13px] text-ink hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 truncate"
                    >
                      <option value="All Branches">All Branches</option>
                      {BRANCH_OPTIONS.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="leaderboard-batch"
                      className="block text-xs font-medium text-ink-secondary mb-1"
                    >
                      Passing batch
                    </label>
                    <select
                      id="leaderboard-batch"
                      value={batch}
                      onChange={(e) => {
                        setBatch(e.target.value);
                        setCohortMode('all');
                        setPage(1);
                      }}
                      className="w-full h-9 rounded-xs border border-hairline bg-surface px-2.5 text-[13px] text-ink hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="All Batches">All Batches</option>
                      {BATCH_OPTIONS.map((opt) => (
                        <option key={opt} value={opt.toString()}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>

              <div className="pt-3 border-t border-hairline">
                <p className="text-[11px] font-semibold uppercase tracking-eyebrow text-ink-muted mb-2.5">
                  Thresholds &amp; ordering
                </p>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div>
                    <label
                      htmlFor="leaderboard-min-cgpa"
                      className="block text-xs font-medium text-ink-secondary mb-1"
                    >
                      Min CGPA
                    </label>
                    <select
                      id="leaderboard-min-cgpa"
                      value={minCgpa}
                      onChange={(e) => {
                        setMinCgpa(e.target.value);
                        setPage(1);
                      }}
                      className="w-full h-9 rounded-xs border border-hairline bg-surface px-2.5 text-[13px] text-ink tabular-nums hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      {MIN_CGPA_OPTIONS.map((opt) => (
                        <option key={opt.label} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="leaderboard-sort-by"
                      className="block text-xs font-medium text-ink-secondary mb-1"
                    >
                      Sort by
                    </label>
                    <select
                      id="leaderboard-sort-by"
                      value={sortBy}
                      onChange={(e) => {
                        setSortBy(e.target.value as LeaderboardSortBy);
                        setPage(1);
                      }}
                      className="w-full h-9 rounded-xs border border-hairline bg-surface px-2.5 text-[13px] text-ink hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      {SORT_BY_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="leaderboard-sort-order"
                      className="block text-xs font-medium text-ink-secondary mb-1"
                    >
                      Order
                    </label>
                    <select
                      id="leaderboard-sort-order"
                      value={sortOrder}
                      onChange={(e) => {
                        setSortOrder(e.target.value as SortOrder);
                        setPage(1);
                      }}
                      className="w-full h-9 rounded-xs border border-hairline bg-surface px-2.5 text-[13px] text-ink hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="desc">Descending</option>
                      <option value="asc">Ascending</option>
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="leaderboard-limit"
                      className="block text-xs font-medium text-ink-secondary mb-1"
                    >
                      Page size
                    </label>
                    <select
                      id="leaderboard-limit"
                      value={limit}
                      onChange={(e) => {
                        setLimit(parseInt(e.target.value, 10));
                        setPage(1);
                      }}
                      className="w-full h-9 rounded-xs border border-hairline bg-surface px-2.5 text-[13px] text-ink tabular-nums hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      {TOP_LIMIT_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>
            </section>
          )}

          {/* Collapsible Panel 2: Custom Criteria Weights */}
          {activePanel === 'weights' && (
            <section
              aria-label="Custom scoring weights"
              className="rounded-lg border border-hairline bg-surface p-4 sm:p-5 space-y-4"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="text-[13px] font-semibold text-ink">
                    Custom criteria weights
                  </h2>
                  <p className="text-xs text-ink-muted mt-0.5">
                    Temporarily re-rank the leaderboard across Coding, Academics (CGPA),
                    and Innovation (auto-normalized to 100%).
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setUseCustomWeights(false);
                      setPage(1);
                    }}
                    className={`px-2.5 py-1 rounded-xs text-xs font-medium border transition-colors duration-150 cursor-pointer ${
                      !useCustomWeights
                        ? 'border-primary bg-primary text-on-primary'
                        : 'border-hairline bg-canvas-soft text-ink-secondary hover:text-ink'
                    }`}
                  >
                    Default formula
                  </button>
                  {CRITERIA_PRESETS.map((preset) => {
                    const isPresetActive =
                      useCustomWeights &&
                      weightCoding === preset.coding &&
                      weightAcademics === preset.academics &&
                      weightInnovation === preset.innovation;
                    return (
                      <button
                        key={preset.label}
                        type="button"
                        onClick={() => {
                          setUseCustomWeights(true);
                          setWeightCoding(preset.coding);
                          setWeightAcademics(preset.academics);
                          setWeightInnovation(preset.innovation);
                          if (sortBy !== 'dimension') {
                            setSortBy('dimension');
                          }
                          setPage(1);
                        }}
                        className={`px-2.5 py-1 rounded-xs text-xs font-medium border transition-colors duration-150 cursor-pointer ${
                          isPresetActive
                            ? 'border-primary bg-primary text-on-primary'
                            : 'border-hairline bg-canvas-soft text-ink-secondary hover:text-ink'
                        }`}
                      >
                        {preset.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-hairline">
                <div>
                  <div className="flex items-center justify-between text-[13px] mb-1">
                    <label htmlFor="weight-coding" className="font-medium text-ink">
                      Coding
                    </label>
                    <span className="text-xs text-ink-muted tabular-nums">
                      {normalizedWeights.coding}%
                    </span>
                  </div>
                  <input
                    id="weight-coding"
                    type="range"
                    min={0}
                    max={100}
                    step={5}
                    value={weightCoding}
                    onChange={(e) => {
                      setUseCustomWeights(true);
                      setWeightCoding(parseInt(e.target.value, 10));
                      if (sortBy !== 'dimension') setSortBy('dimension');
                    }}
                    className="w-full accent-primary cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between text-[13px] mb-1">
                    <label htmlFor="weight-academics" className="font-medium text-ink">
                      Academics (CGPA)
                    </label>
                    <span className="text-xs text-ink-muted tabular-nums">
                      {normalizedWeights.academics}%
                    </span>
                  </div>
                  <input
                    id="weight-academics"
                    type="range"
                    min={0}
                    max={100}
                    step={5}
                    value={weightAcademics}
                    onChange={(e) => {
                      setUseCustomWeights(true);
                      setWeightAcademics(parseInt(e.target.value, 10));
                      if (sortBy !== 'dimension') setSortBy('dimension');
                    }}
                    className="w-full accent-primary cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between text-[13px] mb-1">
                    <label htmlFor="weight-innovation" className="font-medium text-ink">
                      Innovation
                    </label>
                    <span className="text-xs text-ink-muted tabular-nums">
                      {normalizedWeights.innovation}%
                    </span>
                  </div>
                  <input
                    id="weight-innovation"
                    type="range"
                    min={0}
                    max={100}
                    step={5}
                    value={weightInnovation}
                    onChange={(e) => {
                      setUseCustomWeights(true);
                      setWeightInnovation(parseInt(e.target.value, 10));
                      if (sortBy !== 'dimension') setSortBy('dimension');
                    }}
                    className="w-full accent-primary cursor-pointer"
                  />
                </div>
              </div>

              {useCustomWeights && weightSum === 0 && (
                <p className="text-xs text-[#9e3a00]">
                  Set at least one weight above 0% to compute a custom ranking.
                </p>
              )}
            </section>
          )}
        </div>

        {/* Live Activity Notification */}
        <LiveActivityBanner
          event={activeBannerEvent}
          onDismiss={() => setActiveBannerEvent(null)}
        />

        {/* Top 3 Summary Strip */}
        <PodiumSection
          podium={podiumData}
          dimensionName={activeDimObj.shortLabel}
          onSelectStudent={handleOpenShowcase}
        />

        {/* Main Rankings Directory */}
        <section aria-label="Student rankings table">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 mb-2.5">
            <h2 className="text-sm font-semibold text-ink tabular-nums">
              Rankings directory ({leaderboardData?.total ?? 0})
            </h2>
            <span className="text-[13px] text-ink-muted">
              {useCustomWeights && weightSum > 0
                ? `Sorted by custom criteria (${normalizedWeights.coding}% coding · ${normalizedWeights.academics}% CGPA · ${normalizedWeights.innovation}% innovation)`
                : 'Select any row to inspect the verified student portfolio'}
            </span>
          </div>

          <LeaderboardTable
            students={leaderboardData?.items || []}
            isLoading={isLoading}
            page={page}
            pageSize={limit}
            pages={leaderboardData?.pages || 1}
            total={leaderboardData?.total || 0}
            dimensionName={activeDimObj.shortLabel}
            sortBy={sortBy}
            isCustomCriteria={useCustomWeights && weightSum > 0}
            currentStudentId={studentProfile?.id}
            rankDeltas={rankDeltas}
            recentlyUpdatedId={recentlyUpdatedId}
            onPageChange={(p) => setPage(p)}
            onSelectStudent={handleOpenShowcase}
            onResetFilters={hasActiveFilters ? handleResetFilters : undefined}
          />
        </section>
      </div>

      {/* Sticky Bottom "My Rank" Bar */}
      <MyRankBar
        rankData={myRankData}
        dimensionName={activeDimObj.shortLabel}
        onJumpToRow={handleJumpToRow}
      />

      {/* Verified Student Portfolio Modal */}
      <StudentShowcaseModal
        studentId={selectedStudent?.id || null}
        isOpen={isShowcaseOpen}
        onClose={handleCloseShowcase}
      />
    </div>
  );
};
