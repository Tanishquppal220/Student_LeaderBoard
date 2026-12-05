import React, { useEffect, useState, useCallback, useMemo } from 'react';
import {
  Search,
  RotateCcw,
  SlidersHorizontal,
  Download,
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

const SPECIALIZATION_CHIPS: Array<{ label: string; value: string }> = [
  { label: 'All Branches', value: 'All Branches' },
  { label: 'AIML', value: 'AI & Machine Learning (AIML)' },
  { label: 'Cybersecurity', value: 'Cybersecurity' },
  { label: 'CSE', value: 'Computer Science & Engineering (CSE)' },
  { label: 'AI/DS', value: 'Artificial Intelligence & Data Science (AI/DS)' },
  { label: 'IT', value: 'Information Technology (IT)' },
  { label: 'ECE', value: 'Electronics & Communication (ECE)' },
];

const TOP_LIMIT_OPTIONS: Array<{ label: string; value: number }> = [
  { label: 'Top 10', value: 10 },
  { label: 'Top 20', value: 20 },
  { label: 'Top 50', value: 50 },
  { label: 'All 100', value: 100 },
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
  const { user, studentProfile } = useAuth();
  const isAdmin = user?.role === 'admin';

  const [dimension, setDimension] = useState<LeaderboardDimension>('overall');
  const [cohortMode, setCohortMode] = useState<'all' | 'my'>('all');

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

  // Inline Custom Criteria Weights
  const [isCriteriaOpen, setIsCriteriaOpen] = useState(false);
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
  const [isExporting, setIsExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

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
    setExportError(null);
    setPage(1);
  };

  const hasActiveFilters =
    program !== 'All Programs' ||
    branch !== 'All Branches' ||
    batch !== 'All Batches' ||
    search.trim() !== '' ||
    limit !== 20 ||
    minCgpa !== '' ||
    sortBy !== 'dimension' ||
    sortOrder !== 'desc' ||
    useCustomWeights;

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

  // Direct Admin CSV Export for active Top-N shortlist
  const handleExportShortlistCsv = async () => {
    try {
      setIsExporting(true);
      setExportError(null);

      const exportSortMap: Record<LeaderboardDimension, string> = {
        overall: 'composite',
        coding: 'coding',
        academics: 'academics',
        innovation: 'innovation',
      };
      const resolvedSortBy = sortBy === 'dimension' ? exportSortMap[dimension] : sortBy;

      const params: Record<string, string | number | boolean> = {
        verified_only: true,
        sort_by: resolvedSortBy,
        limit,
      };

      if (program !== 'All Programs') params.program = program;
      if (branch !== 'All Branches') params.branch = branch;
      if (batch !== 'All Batches') params.batch = parseInt(batch, 10);
      if (minCgpa) params.min_cgpa = parseFloat(minCgpa);

      const response = await apiClient.get('/export/students/csv', {
        params,
        responseType: 'blob',
      });

      const blob = new Blob([response.data], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;

      const contentDisposition = response.headers['content-disposition'];
      let filename = `studentrank_top_${limit}_shortlist.csv`;
      if (contentDisposition) {
        const match = contentDisposition.match(/filename="?([^"]+)"?/);
        if (match && match[1]) filename = match[1];
      }

      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Failed to export shortlist CSV:', err);
      setExportError('Failed to export CSV shortlist. Please retry.');
    } finally {
      setIsExporting(false);
    }
  };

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
    <div className="min-h-[calc(100vh-3.5rem)] bg-canvas-soft pb-24 pt-8">
      <div className="wrap space-y-6">
        {/* Notion Page Header */}
        <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-5 border-b border-hairline">
          <div>
            <h1 className="text-[26px] sm:text-[32px] font-bold tracking-heading-1 text-ink leading-tight">
              Verified student leaderboard
            </h1>
            <p className="text-sm text-ink-muted mt-1">
              Filter verified cohorts, adjust criteria weights, and pull placement
              shortlists.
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

        {/* Dimension Tabs */}
        <div
          role="tablist"
          aria-label="Evaluation dimensions"
          className="grid grid-cols-2 lg:grid-cols-4 gap-2"
        >
          {DIMENSIONS.map((dim) => {
            const isSelected = dimension === dim.id;
            return (
              <button
                key={dim.id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                onClick={() => {
                  setDimension(dim.id);
                  setPage(1);
                }}
                className={`rounded-lg border px-4 py-3 text-left transition-colors duration-150 cursor-pointer ${
                  isSelected
                    ? 'border-primary bg-surface text-ink'
                    : 'border-hairline bg-surface/70 text-ink-secondary hover:bg-surface hover:text-ink'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`text-sm font-semibold ${
                      isSelected ? 'text-primary' : 'text-ink'
                    }`}
                  >
                    {dim.label}
                  </span>
                </div>
                <span className="text-xs text-ink-muted block mt-0.5">
                  {dim.subtitle}
                </span>
              </button>
            );
          })}
        </div>

        {/* Specialization Chips + Shortlist Filter Workspace */}
        <section
          aria-label="Shortlist filters and criteria"
          className="rounded-lg border border-hairline bg-surface p-4 sm:p-5 space-y-4"
        >
          {/* Top bar: Specialization chips + Cohort switch + Reset */}
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[13px] font-medium text-ink-muted mr-1">
                Specialization:
              </span>
              {SPECIALIZATION_CHIPS.map((chip) => {
                const isActive = branch === chip.value;
                return (
                  <button
                    key={chip.label}
                    type="button"
                    aria-pressed={isActive}
                    onClick={() => {
                      setBranch(chip.value);
                      setCohortMode('all');
                      setPage(1);
                    }}
                    className={`px-3 py-1 rounded-full text-[13px] font-medium border transition-colors duration-150 cursor-pointer ${
                      isActive
                        ? 'border-primary bg-primary text-on-primary'
                        : 'border-hairline bg-canvas-soft text-ink-secondary hover:text-ink hover:bg-[#eceae8]'
                    }`}
                  >
                    {chip.label}
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {studentProfile && (
                <div className="inline-flex rounded-md border border-hairline bg-canvas-soft p-0.5">
                  <button
                    type="button"
                    onClick={() => handleCohortToggle('all')}
                    className={`px-2.5 py-1 rounded-xs text-xs font-medium transition-colors duration-150 cursor-pointer ${
                      cohortMode === 'all'
                        ? 'bg-surface text-ink shadow-2xs'
                        : 'text-ink-muted hover:text-ink'
                    }`}
                  >
                    All students
                  </button>
                  <button
                    type="button"
                    onClick={() => handleCohortToggle('my')}
                    className={`px-2.5 py-1 rounded-xs text-xs font-medium transition-colors duration-150 cursor-pointer ${
                      cohortMode === 'my'
                        ? 'bg-surface text-primary shadow-2xs'
                        : 'text-ink-muted hover:text-ink'
                    }`}
                  >
                    My cohort
                  </button>
                </div>
              )}

              {hasActiveFilters && (
                <Button variant="ghost" size="sm" onClick={handleResetFilters}>
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Reset filters</span>
                </Button>
              )}
            </div>
          </div>

          {/* Row 1: Search & Academic Cohort Dropdowns */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-3 border-t border-hairline">
            <div>
              <label
                htmlFor="leaderboard-search"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
              >
                Search student
              </label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-ink-muted"
                  aria-hidden="true"
                />
                <Input
                  id="leaderboard-search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Name, reg. no., or GitHub"
                  className="pl-8 h-9 text-[13px]"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="leaderboard-program"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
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
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
              >
                Branch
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
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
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

          {/* Row 2: Shortlist Controls (Top N, Min CGPA, Sort By, Sort Order) + Actions */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 pt-3 border-t border-hairline items-end">
            <div>
              <label
                htmlFor="leaderboard-limit"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
              >
                Shortlist limit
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

            <div>
              <label
                htmlFor="leaderboard-min-cgpa"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
              >
                Min CGPA cutoff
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
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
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
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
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

            <div className={isAdmin ? '' : 'lg:col-span-2'}>
              <Button
                type="button"
                variant="utility"
                size="md"
                aria-expanded={isCriteriaOpen}
                onClick={() => setIsCriteriaOpen((prev) => !prev)}
                className={`w-full h-9 justify-between text-[13px] ${
                  useCustomWeights ? 'border-primary text-primary' : ''
                }`}
              >
                <span className="inline-flex items-center gap-1.5 truncate">
                  <SlidersHorizontal
                    className="h-3.5 w-3.5 shrink-0"
                    aria-hidden="true"
                  />
                  <span>
                    Customize criteria
                    {useCustomWeights
                      ? ` (${normalizedWeights.coding}/${normalizedWeights.academics}/${normalizedWeights.innovation})`
                      : ''}
                  </span>
                </span>
                {isCriteriaOpen ? (
                  <ChevronUp className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                )}
              </Button>
            </div>

            {isAdmin && (
              <div>
                <Button
                  type="button"
                  variant="primary"
                  size="md"
                  isLoading={isExporting}
                  onClick={handleExportShortlistCsv}
                  className="w-full h-9 text-[13px]"
                >
                  <Download className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span className="tabular-nums">Export Top {limit} CSV</span>
                </Button>
              </div>
            )}
          </div>

          {exportError && (
            <p role="alert" className="text-[13px] text-[#b91c1c]">
              {exportError}
            </p>
          )}

          {/* Collapsible Inline Custom Criteria Bar */}
          {isCriteriaOpen && (
            <div className="rounded-md border border-hairline bg-canvas-soft/75 p-4 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="text-[13px] font-semibold text-ink">
                    Custom shortlist criteria weights
                  </h2>
                  <p className="text-xs text-ink-muted mt-0.5">
                    Re-rank the table using custom weights across Coding, Academics
                    (CGPA), and Innovation. Weights normalize automatically to 100%.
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
                        : 'border-hairline bg-surface text-ink-secondary hover:text-ink'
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
                            : 'border-hairline bg-surface text-ink-secondary hover:text-ink'
                        }`}
                      >
                        {preset.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <div className="flex items-center justify-between text-[13px] mb-1">
                    <label htmlFor="weight-coding" className="font-medium text-ink">
                      Coding %
                    </label>
                    <span className="text-xs text-ink-muted tabular-nums">
                      {weightCoding} raw ({normalizedWeights.coding}%)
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
                      Academics (CGPA) %
                    </label>
                    <span className="text-xs text-ink-muted tabular-nums">
                      {weightAcademics} raw ({normalizedWeights.academics}%)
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
                      Innovation %
                    </label>
                    <span className="text-xs text-ink-muted tabular-nums">
                      {weightInnovation} raw ({normalizedWeights.innovation}%)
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
            </div>
          )}
        </section>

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
