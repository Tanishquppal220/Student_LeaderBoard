import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Check, RotateCcw } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

type PreviewBranch = 'AIML' | 'Cybersecurity' | 'CSE';
type PreviewSortKey = 'overall' | 'coding' | 'cgpa';

interface PreviewStudent {
  id: string;
  name: string;
  regNo: string;
  branch: PreviewBranch;
  batch: number;
  cgpa: number;
  codingScore: number;
  innovationScore: number;
  overallScore: number;
}

const PREVIEW_BRANCHES: PreviewBranch[] = ['AIML', 'Cybersecurity', 'CSE'];

const PREVIEW_STUDENTS: Record<PreviewBranch, PreviewStudent[]> = {
  AIML: [
    {
      id: 'aiml-1',
      name: 'Rohan Kulkarni',
      regNo: '22AIML014',
      branch: 'AIML',
      batch: 2026,
      cgpa: 9.24,
      codingScore: 91.2,
      innovationScore: 88.5,
      overallScore: 89.4,
    },
    {
      id: 'aiml-2',
      name: 'Ananya Deshmukh',
      regNo: '22AIML007',
      branch: 'AIML',
      batch: 2026,
      cgpa: 9.08,
      codingScore: 86.4,
      innovationScore: 90.0,
      overallScore: 87.9,
    },
    {
      id: 'aiml-3',
      name: 'Siddharth Menon',
      regNo: '22AIML031',
      branch: 'AIML',
      batch: 2026,
      cgpa: 8.62,
      codingScore: 89.6,
      innovationScore: 82.4,
      overallScore: 85.1,
    },
    {
      id: 'aiml-4',
      name: 'Kavya Subramanian',
      regNo: '22AIML042',
      branch: 'AIML',
      batch: 2026,
      cgpa: 7.84,
      codingScore: 92.5,
      innovationScore: 84.0,
      overallScore: 83.7,
    },
    {
      id: 'aiml-5',
      name: 'Vikramaditya Joshi',
      regNo: '22AIML019',
      branch: 'AIML',
      batch: 2026,
      cgpa: 8.38,
      codingScore: 80.1,
      innovationScore: 79.2,
      overallScore: 81.2,
    },
    {
      id: 'aiml-6',
      name: 'Meera Krishnan',
      regNo: '22AIML055',
      branch: 'AIML',
      batch: 2026,
      cgpa: 7.62,
      codingScore: 84.3,
      innovationScore: 76.5,
      overallScore: 78.4,
    },
  ],
  Cybersecurity: [
    {
      id: 'cys-1',
      name: 'Arjun Nambiar',
      regNo: '22CYS009',
      branch: 'Cybersecurity',
      batch: 2026,
      cgpa: 8.95,
      codingScore: 90.4,
      innovationScore: 91.0,
      overallScore: 88.9,
    },
    {
      id: 'cys-2',
      name: 'Neha Chatterjee',
      regNo: '22CYS022',
      branch: 'Cybersecurity',
      batch: 2026,
      cgpa: 9.16,
      codingScore: 84.8,
      innovationScore: 86.2,
      overallScore: 86.7,
    },
    {
      id: 'cys-3',
      name: 'Karthikeya Reddy',
      regNo: '22CYS015',
      branch: 'Cybersecurity',
      batch: 2026,
      cgpa: 8.44,
      codingScore: 88.9,
      innovationScore: 84.5,
      overallScore: 84.8,
    },
    {
      id: 'cys-4',
      name: 'Tanvi Gokhale',
      regNo: '22CYS038',
      branch: 'Cybersecurity',
      batch: 2026,
      cgpa: 7.91,
      codingScore: 91.0,
      innovationScore: 82.0,
      overallScore: 83.1,
    },
    {
      id: 'cys-5',
      name: 'Devansh Agarwal',
      regNo: '22CYS047',
      branch: 'Cybersecurity',
      batch: 2026,
      cgpa: 8.21,
      codingScore: 79.4,
      innovationScore: 77.8,
      overallScore: 79.9,
    },
    {
      id: 'cys-6',
      name: 'Shruti Iyer',
      regNo: '22CYS051',
      branch: 'Cybersecurity',
      batch: 2026,
      cgpa: 7.58,
      codingScore: 82.6,
      innovationScore: 75.4,
      overallScore: 77.2,
    },
  ],
  CSE: [
    {
      id: 'cse-1',
      name: 'Aditya Bhat',
      regNo: '22CSE003',
      branch: 'CSE',
      batch: 2026,
      cgpa: 9.41,
      codingScore: 93.0,
      innovationScore: 89.2,
      overallScore: 91.2,
    },
    {
      id: 'cse-2',
      name: 'Ishita Banerjee',
      regNo: '22CSE018',
      branch: 'CSE',
      batch: 2026,
      cgpa: 9.12,
      codingScore: 88.1,
      innovationScore: 90.8,
      overallScore: 88.6,
    },
    {
      id: 'cse-3',
      name: 'Pranav Kulkarni',
      regNo: '22CSE041',
      branch: 'CSE',
      batch: 2026,
      cgpa: 8.76,
      codingScore: 90.5,
      innovationScore: 84.1,
      overallScore: 86.3,
    },
    {
      id: 'cse-4',
      name: 'Sneha Deshpande',
      regNo: '22CSE064',
      branch: 'CSE',
      batch: 2026,
      cgpa: 7.88,
      codingScore: 91.8,
      innovationScore: 85.0,
      overallScore: 84.4,
    },
    {
      id: 'cse-5',
      name: 'Harshvardhan Rao',
      regNo: '22CSE077',
      branch: 'CSE',
      batch: 2026,
      cgpa: 8.34,
      codingScore: 81.2,
      innovationScore: 80.5,
      overallScore: 81.8,
    },
    {
      id: 'cse-6',
      name: 'Nandini Verma',
      regNo: '22CSE092',
      branch: 'CSE',
      batch: 2026,
      cgpa: 7.69,
      codingScore: 83.7,
      innovationScore: 76.9,
      overallScore: 78.9,
    },
  ],
};

const EVALUATION_PARAMETERS = [
  {
    parameter: 'Academic Performance (CGPA)',
    weight: '25%',
    rule: 'Linear scale (CGPA / 10) × 100',
    gate: 'Admin-verified student profile',
  },
  {
    parameter: 'Technical Projects',
    weight: '15%',
    rule: 'Rank decay γ = 0.70, saturation K = 60',
    gate: 'Repository & evidence review',
  },
  {
    parameter: 'Competitive Hackathons',
    weight: '15%',
    rule: 'Tiered placement points, saturation K = 70',
    gate: 'Admin triage approval',
  },
  {
    parameter: 'Industry Certifications',
    weight: '10%',
    rule: 'Accredited issuer tiers, saturation K = 50',
    gate: 'Certificate document audit',
  },
  {
    parameter: 'Internships & Experience',
    weight: '10%',
    rule: 'Duration & stipend weight, saturation K = 60',
    gate: 'Offer or completion check',
  },
  {
    parameter: 'GitHub Engineering',
    weight: '8%',
    rule: 'Commits, repos & PRs, saturation K = 150',
    gate: 'OAuth / handle sync',
  },
  {
    parameter: 'LeetCode Problem Solving',
    weight: '7%',
    rule: 'Difficulty tiers & rating, saturation K = 300',
    gate: 'Profile API sync',
  },
  {
    parameter: 'Academic Publications',
    weight: '5%',
    rule: 'Venue & DOI citation check, saturation K = 50',
    gate: 'CrossRef / paper review',
  },
  {
    parameter: 'MOOCs, Workshops & Leadership',
    weight: '5%',
    rule: 'Combined track, saturation K = 45',
    gate: 'Admin verification',
  },
];

const STATEMENT_TOKENS: Array<{ text: string; accent?: boolean }> = [
  { text: 'Raw' },
  { text: 'counts' },
  { text: 'reward' },
  { text: 'volume' },
  { text: 'spam.' },
  { text: 'Ten' },
  { text: 'trivial' },
  { text: 'repositories' },
  { text: 'cannot' },
  { text: 'outrank' },
  { text: 'one' },
  { text: 'shipped' },
  { text: 'system,' },
  { text: 'and' },
  { text: 'unverified' },
  { text: 'claims' },
  { text: 'stay' },
  { text: 'off' },
  { text: 'recruiter' },
  { text: 'shortlists.' },
  { text: 'StudentRank' },
  { text: 'applies' },
  { text: 'S(x) = 100(1 - e^(-x/K))', accent: true },
  { text: 'across' },
  { text: 'diminishing-returns' },
  { text: 'curves,' },
  { text: 'decays' },
  { text: 'secondary' },
  { text: 'projects' },
  { text: 'by' },
  { text: 'γ = 0.70,', accent: true },
  { text: 'and' },
  { text: 'holds' },
  { text: 'new' },
  { text: 'submissions' },
  { text: 'in' },
  { text: 'admin quarantine', accent: true },
  { text: 'until' },
  { text: 'approved.' },
];

const CRITERIA_CANDIDATES = [
  {
    id: 'crit-1',
    name: 'Rohan Kulkarni',
    branch: 'AIML',
    cgpa: 9.24,
    coding: 91.2,
    innovation: 88.5,
  },
  {
    id: 'crit-2',
    name: 'Kavya Subramanian',
    branch: 'AIML',
    cgpa: 7.84,
    coding: 95.4,
    innovation: 92.1,
  },
  {
    id: 'crit-3',
    name: 'Neha Chatterjee',
    branch: 'Cybersecurity',
    cgpa: 9.52,
    coding: 81.6,
    innovation: 84.0,
  },
  {
    id: 'crit-4',
    name: 'Arjun Nambiar',
    branch: 'Cybersecurity',
    cgpa: 8.85,
    coding: 89.4,
    innovation: 93.8,
  },
];

export const LandingPage: React.FC = () => {
  const { user } = useAuth();

  // Interactive Hero Teacher Shortlist state
  const [activeBranch, setActiveBranch] = useState<PreviewBranch>('AIML');
  const [top20Only, setTop20Only] = useState<boolean>(true);
  const [minCgpa8, setMinCgpa8] = useState<boolean>(true);
  const [sortKey, setSortKey] = useState<PreviewSortKey>('overall');

  // Scroll-driven statement progress (0..1)
  const statementRef = useRef<HTMLElement | null>(null);
  const [statementProgress, setStatementProgress] = useState<number>(() => {
    if (
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      return 1;
    }
    return 0.28;
  });

  // Custom criteria preview weights
  const [codingWeight, setCodingWeight] = useState<number>(40);
  const [academicsWeight, setAcademicsWeight] = useState<number>(35);
  const [innovationWeight, setInnovationWeight] = useState<number>(25);

  useEffect(() => {
    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (mediaQuery.matches) {
      setStatementProgress(1);
      return;
    }

    let rafId = 0;

    const updateProgress = () => {
      const el = statementRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const vh = window.innerHeight || 800;
      const startY = vh * 0.88;
      const endY = vh * 0.25;
      const raw = (startY - rect.top) / Math.max(1, startY - endY);
      const clamped = Math.min(1, Math.max(0.25, raw));
      setStatementProgress(clamped);
    };

    const handleScroll = () => {
      if (rafId) return;
      rafId = window.requestAnimationFrame(() => {
        rafId = 0;
        updateProgress();
      });
    };

    updateProgress();
    window.addEventListener('scroll', handleScroll, { passive: true });
    window.addEventListener('resize', handleScroll, { passive: true });

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener('scroll', handleScroll);
      window.removeEventListener('resize', handleScroll);
    };
  }, []);

  const branchRows = PREVIEW_STUDENTS[activeBranch];

  const filteredPreviewRows = useMemo(() => {
    const cgpaFiltered = minCgpa8
      ? branchRows.filter((student) => student.cgpa >= 8.0)
      : branchRows;

    const sorted = [...cgpaFiltered].sort((a, b) => {
      if (sortKey === 'coding') return b.codingScore - a.codingScore;
      if (sortKey === 'cgpa') return b.cgpa - a.cgpa;
      return b.overallScore - a.overallScore;
    });

    return top20Only ? sorted.slice(0, 4) : sorted;
  }, [branchRows, minCgpa8, sortKey, top20Only]);

  const weightTotal = codingWeight + academicsWeight + innovationWeight;
  const normalizedWeights = useMemo(() => {
    if (weightTotal <= 0) {
      return { coding: 34, academics: 33, innovation: 33 };
    }
    const coding = Math.round((codingWeight / weightTotal) * 100);
    const academics = Math.round((academicsWeight / weightTotal) * 100);
    const innovation = Math.max(0, 100 - coding - academics);
    return { coding, academics, innovation };
  }, [codingWeight, academicsWeight, weightTotal]);

  const rankedCriteriaCandidates = useMemo(() => {
    const total = weightTotal > 0 ? weightTotal : 1;
    return [...CRITERIA_CANDIDATES]
      .map((candidate) => {
        const academicsScaled = candidate.cgpa * 10;
        const driveScore =
          (candidate.coding * codingWeight +
            academicsScaled * academicsWeight +
            candidate.innovation * innovationWeight) /
          total;
        return {
          ...candidate,
          driveScore: Number(driveScore.toFixed(1)),
        };
      })
      .sort((a, b) => b.driveScore - a.driveScore);
  }, [codingWeight, academicsWeight, innovationWeight, weightTotal]);

  const secondaryHeroTarget =
    user?.role === 'admin'
      ? '/admin'
      : user?.role === 'student'
        ? '/student'
        : '/register';
  const secondaryHeroLabel =
    user?.role === 'admin' ? 'Open admin console' : 'Update student profile';

  const applyPreset = (coding: number, academics: number, innovation: number) => {
    setCodingWeight(coding);
    setAcademicsWeight(academics);
    setInnovationWeight(innovation);
  };

  const handleBranchTabKeyDown = (
    event: React.KeyboardEvent<HTMLButtonElement>,
    index: number
  ) => {
    let nextIndex = index;
    if (event.key === 'ArrowRight') {
      nextIndex = (index + 1) % PREVIEW_BRANCHES.length;
    } else if (event.key === 'ArrowLeft') {
      nextIndex = (index - 1 + PREVIEW_BRANCHES.length) % PREVIEW_BRANCHES.length;
    } else if (event.key === 'Home') {
      nextIndex = 0;
    } else if (event.key === 'End') {
      nextIndex = PREVIEW_BRANCHES.length - 1;
    } else {
      return;
    }
    event.preventDefault();
    const nextBranch = PREVIEW_BRANCHES[nextIndex];
    setActiveBranch(nextBranch);
    const nextTab = document.getElementById(`preview-tab-${nextBranch}`);
    nextTab?.focus();
  };

  return (
    <div className="bg-canvas-soft text-ink">
      {/* 1. First Viewport: Split Hero */}
      <section className="pt-10 pb-14 sm:pt-14 sm:pb-20">
        <div className="wrap">
          <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] gap-10 lg:gap-12 items-start">
            {/* Left Column: Plain Category H1 + Sub-line + Fact + Two Actions */}
            <div className="pt-2 lg:pt-4">
              <h1 className="text-[2.25rem] sm:text-[2.875rem] lg:text-[3.25rem] font-bold leading-[1.06] tracking-[-0.03em] text-ink text-balance">
                Verified student rankings for college placements
              </h1>

              <p className="mt-5 text-[16px] leading-[1.55] text-ink-secondary max-w-[46ch]">
                Students keep portfolios and verified achievements updated in one
                record. Teachers and placement teams pull filtered Top-20 branch
                shortlists in seconds.
              </p>

              <p className="mt-4 text-[14px] leading-5 text-ink-muted tabular-nums">
                9 weighted evaluation parameters · Admin verification gate before public
                ranking
              </p>

              <div className="mt-7 flex flex-wrap items-center gap-3">
                <Link
                  to="/leaderboard"
                  className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full bg-primary px-6 py-2.5 text-[15px] font-medium text-on-primary transition-colors duration-150 hover:bg-primary-active active:bg-primary-active focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                >
                  <span>View leaderboard</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>

                <Link
                  to={secondaryHeroTarget}
                  className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full border border-hairline bg-surface px-6 py-2.5 text-[15px] font-medium text-ink transition-colors duration-150 hover:bg-canvas-soft active:bg-[#eceae8] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                >
                  <span>{secondaryHeroLabel}</span>
                </Link>
              </div>
            </div>

            {/* Right Column: Interactive Notion-style Teacher Shortlist Preview */}
            <div
              className="rounded-lg border border-hairline bg-surface overflow-hidden"
              aria-label="Interactive teacher shortlist preview"
            >
              {/* Frame Header */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline px-4 py-3 sm:px-5">
                <div className="flex items-center gap-2">
                  <span
                    className="h-2 w-2 rounded-full bg-primary"
                    aria-hidden="true"
                  />
                  <span className="text-[13px] font-semibold text-ink">
                    Branch shortlist workspace
                  </span>
                </div>
                <span className="rounded-xs border border-hairline bg-canvas-soft px-2 py-0.5 text-xs text-ink-muted">
                  Illustrative preview data
                </span>
              </div>

              {/* Branch Tabs & Shortlist Controls */}
              <div className="border-b border-hairline bg-canvas-soft/60 px-4 pt-2.5 pb-3 sm:px-5 space-y-3">
                {/* Single-row accessible branch tabs */}
                <div
                  role="tablist"
                  aria-label="Filter preview by specialization branch"
                  className="flex items-center gap-5 overflow-x-auto border-b border-hairline"
                >
                  {PREVIEW_BRANCHES.map((branch, index) => {
                    const selected = activeBranch === branch;
                    return (
                      <button
                        key={branch}
                        type="button"
                        role="tab"
                        id={`preview-tab-${branch}`}
                        aria-selected={selected}
                        tabIndex={selected ? 0 : -1}
                        onClick={() => setActiveBranch(branch)}
                        onKeyDown={(e) => handleBranchTabKeyDown(e, index)}
                        className={`relative shrink-0 pb-2.5 text-[13px] font-medium transition-colors duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary ${
                          selected
                            ? 'text-primary-active after:absolute after:inset-x-0 after:bottom-0 after:h-[2px] after:bg-primary'
                            : 'text-ink-muted hover:text-ink'
                        }`}
                      >
                        {branch}
                      </button>
                    );
                  })}
                </div>

                {/* Filter toggles + Sort selector */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      aria-pressed={top20Only}
                      onClick={() => setTop20Only((prev) => !prev)}
                      className={`inline-flex min-h-[32px] items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors duration-150 cursor-pointer ${
                        top20Only
                          ? 'border-primary/40 bg-primary/10 text-primary-active'
                          : 'border-hairline bg-surface text-ink-secondary hover:text-ink'
                      }`}
                    >
                      {top20Only && (
                        <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      <span>Top 20</span>
                    </button>

                    <button
                      type="button"
                      aria-pressed={minCgpa8}
                      onClick={() => setMinCgpa8((prev) => !prev)}
                      className={`inline-flex min-h-[32px] items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium tabular-nums transition-colors duration-150 cursor-pointer ${
                        minCgpa8
                          ? 'border-primary/40 bg-primary/10 text-primary-active'
                          : 'border-hairline bg-surface text-ink-secondary hover:text-ink'
                      }`}
                    >
                      {minCgpa8 && <Check className="h-3.5 w-3.5" aria-hidden="true" />}
                      <span>CGPA &gt;= 8.0</span>
                    </button>
                  </div>

                  <div
                    role="group"
                    aria-label="Sort shortlist preview"
                    className="inline-flex items-center rounded-md border border-hairline bg-surface p-0.5"
                  >
                    {(
                      [
                        { id: 'overall', label: 'Overall' },
                        { id: 'coding', label: 'Coding' },
                        { id: 'cgpa', label: 'CGPA' },
                      ] as const
                    ).map((option) => {
                      const active = sortKey === option.id;
                      return (
                        <button
                          key={option.id}
                          type="button"
                          aria-pressed={active}
                          onClick={() => setSortKey(option.id)}
                          className={`rounded-xs px-2.5 py-1 text-xs font-medium transition-colors duration-150 cursor-pointer ${
                            active
                              ? 'bg-canvas-soft text-ink'
                              : 'text-ink-muted hover:text-ink'
                          }`}
                        >
                          {option.label}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* Preview Table */}
              <div
                role="tabpanel"
                aria-labelledby={`preview-tab-${activeBranch}`}
                className="overflow-x-auto"
              >
                <table className="w-full border-collapse text-left text-[13px] tabular-nums">
                  <thead>
                    <tr className="border-b border-hairline bg-canvas-soft/40 text-xs text-ink-muted">
                      <th scope="col" className="py-2.5 pl-4 pr-2 font-medium sm:pl-5">
                        Rank
                      </th>
                      <th scope="col" className="py-2.5 px-2 font-medium">
                        Student
                      </th>
                      <th scope="col" className="py-2.5 px-2 font-medium text-right">
                        CGPA
                      </th>
                      <th scope="col" className="py-2.5 px-2 font-medium text-right">
                        Coding
                      </th>
                      <th scope="col" className="py-2.5 px-2 font-medium text-right">
                        Overall
                      </th>
                      <th
                        scope="col"
                        className="py-2.5 pl-2 pr-4 font-medium text-right sm:pr-5"
                      >
                        Status
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-hairline">
                    {filteredPreviewRows.map((student, index) => (
                      <tr
                        key={student.id}
                        className="transition-colors duration-150 hover:bg-canvas-soft/50"
                      >
                        <td className="py-2.5 pl-4 pr-2 font-medium text-ink-muted sm:pl-5">
                          #{index + 1}
                        </td>
                        <td className="py-2.5 px-2">
                          <div className="font-medium text-ink leading-snug">
                            {student.name}
                          </div>
                          <div className="text-xs text-ink-muted">
                            {student.regNo} · {student.batch}
                          </div>
                        </td>
                        <td className="py-2.5 px-2 text-right text-ink-secondary">
                          {student.cgpa.toFixed(2)}
                        </td>
                        <td className="py-2.5 px-2 text-right text-ink-secondary">
                          {student.codingScore.toFixed(1)}
                        </td>
                        <td className="py-2.5 px-2 text-right font-semibold text-ink">
                          {student.overallScore.toFixed(1)}
                        </td>
                        <td className="py-2.5 pl-2 pr-4 text-right sm:pr-5">
                          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[#0d6820]">
                            <span
                              className="h-1.5 w-1.5 rounded-full bg-sticker-green"
                              aria-hidden="true"
                            />
                            Verified
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Frame Footer */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-hairline bg-surface px-4 py-2.5 text-xs text-ink-muted tabular-nums sm:px-5">
                <span>
                  {filteredPreviewRows.length} shown · {activeBranch}
                  {top20Only ? ' · Top 20 slice' : ' · Full preview'}
                  {minCgpa8 ? ' · CGPA >= 8.0' : ''}
                </span>
                <Link
                  to="/leaderboard"
                  className="inline-flex items-center gap-1 font-medium text-primary hover:text-primary-active"
                >
                  <span>Open live shortlist</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 2. Workflow & Evaluation Matrix */}
      <section
        id="workflows"
        className="border-t border-hairline bg-canvas-soft py-16 sm:py-20"
      >
        <div className="wrap">
          <div className="max-w-[62ch]">
            <h2 className="text-[1.75rem] sm:text-[2.25rem] font-bold leading-[1.14] tracking-[-0.025em] text-ink">
              Student portfolios and placement shortlists
            </h2>
            <p className="mt-3 text-[16px] leading-[1.55] text-ink-secondary">
              Students keep academic records and platform links current in one profile.
              Faculty and placement coordinators filter cohorts, verify evidence, and
              export shortlists as CSV.
            </p>
          </div>

          {/* Two-sided Notion Workflow */}
          <div className="mt-10 grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="rounded-lg border border-hairline bg-surface p-6">
              <div className="flex items-center justify-between border-b border-hairline pb-3">
                <h3 className="text-[18px] font-semibold tracking-[-0.015em] text-ink">
                  For students
                </h3>
                <span className="text-xs font-medium text-ink-muted">
                  Profile &amp; sync
                </span>
              </div>
              <ol className="divide-y divide-hairline">
                <li className="py-3.5">
                  <div className="text-[14px] font-medium text-ink">
                    Academic record and coding handles
                  </div>
                  <p className="mt-1 text-[14px] leading-[1.45] text-ink-muted">
                    Update CGPA, program, branch, and passing batch, then connect GitHub
                    and LeetCode for metric sync.
                  </p>
                </li>
                <li className="py-3.5">
                  <div className="text-[14px] font-medium text-ink">
                    Eight verified achievement categories
                  </div>
                  <p className="mt-1 text-[14px] leading-[1.45] text-ink-muted">
                    Record certifications, MOOCs, hackathons, projects, publications,
                    internships, workshops, and leadership roles.
                  </p>
                </li>
                <li className="py-3.5">
                  <div className="text-[14px] font-medium text-ink">
                    Admin verification review
                  </div>
                  <p className="mt-1 text-[14px] leading-[1.45] text-ink-muted">
                    New profiles and uploaded documents move through administrator audit
                    before entering public rankings.
                  </p>
                </li>
                <li className="pt-3.5">
                  <div className="text-[14px] font-medium text-ink">
                    Dimension score breakdown
                  </div>
                  <p className="mt-1 text-[14px] leading-[1.45] text-ink-muted">
                    Track points earned per parameter, cohort rank, and overall standing
                    from the student portal.
                  </p>
                </li>
              </ol>
            </div>

            <div className="rounded-lg border border-hairline bg-surface p-6">
              <div className="flex items-center justify-between border-b border-hairline pb-3">
                <h3 className="text-[18px] font-semibold tracking-[-0.015em] text-ink">
                  For teachers and placement teams
                </h3>
                <span className="text-xs font-medium text-ink-muted">
                  Filter &amp; export
                </span>
              </div>
              <ol className="divide-y divide-hairline">
                <li className="py-3.5">
                  <div className="text-[14px] font-medium text-ink">
                    Program, branch, and batch filters
                  </div>
                  <p className="mt-1 text-[14px] leading-[1.45] text-ink-muted">
                    Isolate BTech, MTech, BCA, MCA, BSc, or MSc cohorts across CSE,
                    AIML, Cybersecurity, AI/DS, IT, and ECE.
                  </p>
                </li>
                <li className="py-3.5">
                  <div className="text-[14px] font-medium text-ink">
                    CGPA cutoffs and Top-N limits
                  </div>
                  <p className="mt-1 text-[14px] leading-[1.45] text-ink-muted">
                    Apply minimum CGPA thresholds from 7.0+ to 9.0+ and restrict results
                    to Top 10, Top 20, or Top 50 candidates.
                  </p>
                </li>
                <li className="py-3.5">
                  <div className="text-[14px] font-medium text-ink">
                    Custom recruiting criteria
                  </div>
                  <p className="mt-1 text-[14px] leading-[1.45] text-ink-muted">
                    Adjust Coding, Academics, and Innovation weights or sort directly by
                    CGPA, GitHub, or LeetCode scores.
                  </p>
                </li>
                <li className="pt-3.5">
                  <div className="text-[14px] font-medium text-ink">
                    Triage approval and CSV export
                  </div>
                  <p className="mt-1 text-[14px] leading-[1.45] text-ink-muted">
                    Approve or clarify flagged student evidence in the admin queue and
                    download filtered shortlists as CSV.
                  </p>
                </li>
              </ol>
            </div>
          </div>

          {/* 9-Parameter Evaluation Matrix */}
          <div className="mt-8 rounded-lg border border-hairline bg-surface overflow-hidden">
            <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-hairline px-5 py-4">
              <h3
                id="evaluation-matrix-title"
                className="text-[16px] font-semibold text-ink"
              >
                Nine weighted evaluation parameters
              </h3>
              <span className="text-xs text-ink-muted tabular-nums">
                Default institutional weights total 100%
              </span>
            </div>

            <div
              tabIndex={0}
              role="region"
              aria-labelledby="evaluation-matrix-title"
              className="overflow-x-auto"
            >
              <table className="w-full min-w-[640px] border-collapse text-left text-[14px] tabular-nums">
                <thead>
                  <tr className="border-b border-hairline bg-canvas-soft/60 text-xs text-ink-muted">
                    <th scope="col" className="py-2.5 pl-5 pr-3 font-medium">
                      Parameter
                    </th>
                    <th scope="col" className="py-2.5 px-3 font-medium text-right">
                      Default weight
                    </th>
                    <th scope="col" className="py-2.5 px-3 font-medium">
                      Scoring rule
                    </th>
                    <th scope="col" className="py-2.5 pl-3 pr-5 font-medium">
                      Verification gate
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  {EVALUATION_PARAMETERS.map((row) => (
                    <tr key={row.parameter} className="hover:bg-canvas-soft/40">
                      <th scope="row" className="py-3 pl-5 pr-3 font-medium text-ink">
                        {row.parameter}
                      </th>
                      <td className="py-3 px-3 text-right font-semibold text-ink">
                        {row.weight}
                      </td>
                      <td className="py-3 px-3 text-ink-secondary">{row.rule}</td>
                      <td className="py-3 pl-3 pr-5 text-ink-muted">{row.gate}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr className="border-t border-hairline bg-canvas-soft/60 text-[13px] font-semibold text-ink">
                    <td className="py-3 pl-5 pr-3">Composite total</td>
                    <td className="py-3 px-3 text-right">100%</td>
                    <td className="py-3 px-3 font-normal text-ink-secondary">
                      Normalized 0.00–100.00 scale
                    </td>
                    <td className="py-3 pl-3 pr-5 font-normal text-ink-muted">
                      Verified profiles only
                    </td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </div>
        </div>
      </section>

      {/* 3. Scroll-driven Statement & Anti-Gaming Mechanism */}
      <section
        id="scoring"
        ref={statementRef}
        className="border-t border-hairline bg-surface py-16 sm:py-24"
      >
        <div className="wrap">
          <h2 className="text-[1.75rem] sm:text-[2.25rem] font-bold leading-[1.14] tracking-[-0.025em] text-ink">
            Saturation math stops score inflation
          </h2>

          <p className="mt-7 max-w-[44ch] text-[1.375rem] sm:text-[1.75rem] font-semibold leading-[1.38] tracking-[-0.02em]">
            {STATEMENT_TOKENS.map((token, index) => {
              const threshold = (index + 1) / STATEMENT_TOKENS.length;
              const isLit = statementProgress >= threshold;
              return (
                <React.Fragment key={`${token.text}-${index}`}>
                  <span
                    data-lit={isLit ? 'true' : 'false'}
                    className={`statement-word ${isLit ? 'is-lit' : ''} ${
                      token.accent ? 'is-accent' : ''
                    }`}
                    style={!isLit ? { color: '#615d59' } : undefined}
                  >
                    {token.text}
                  </span>
                  {index < STATEMENT_TOKENS.length - 1 ? ' ' : ''}
                </React.Fragment>
              );
            })}
          </p>

          <div className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-5">
            <div className="rounded-lg border border-hairline bg-canvas-soft/50 p-5">
              <div className="text-xs font-medium text-primary-active tabular-nums">
                S(x) = 100(1 - e^(-x/K))
              </div>
              <h3 className="mt-2 text-[16px] font-semibold text-ink">
                Diminishing returns curve
              </h3>
              <p className="mt-1.5 text-[14px] leading-[1.5] text-ink-secondary">
                Early verified achievements carry full impact while repetitive
                submissions converge smoothly below 100 across calibrated K constants.
              </p>
            </div>

            <div className="rounded-lg border border-hairline bg-canvas-soft/50 p-5">
              <div className="text-xs font-medium text-primary-active tabular-nums">
                Rank decay γ = 0.70
              </div>
              <h3 className="mt-2 text-[16px] font-semibold text-ink">
                Flagship project protection
              </h3>
              <p className="mt-1.5 text-[14px] leading-[1.5] text-ink-secondary">
                Verified projects sort descending: rank 1 keeps 100% weight, rank 2
                keeps 70%, and rank 3 keeps 49% so small demos never dilute top builds.
              </p>
            </div>

            <div className="rounded-lg border border-hairline bg-canvas-soft/50 p-5">
              <div className="text-xs font-medium text-primary-active tabular-nums">
                Policy: is_verified = true
              </div>
              <h3 className="mt-2 text-[16px] font-semibold text-ink">
                Admin verification quarantine
              </h3>
              <p className="mt-1.5 text-[14px] leading-[1.5] text-ink-secondary">
                Unverified accounts edit portfolios privately. Only
                administrator-approved profiles and verified items enter public rankings
                and CSV exports.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 4. Custom Criteria & Placement Export (#ffffff on #f6f5f4) */}
      <section
        id="shortlists"
        className="border-t border-hairline bg-canvas-soft py-16 sm:py-20"
      >
        <div className="wrap">
          <div className="max-w-[60ch]">
            <h2 className="text-[1.75rem] sm:text-[2.25rem] font-bold leading-[1.14] tracking-[-0.025em] text-ink">
              Custom placement criteria for each drive
            </h2>
            <p className="mt-3 text-[16px] leading-[1.55] text-ink-secondary">
              Re-weight Coding, Academics, and Innovation percentages for a recruiting
              role and preview how shortlist order updates before opening the live
              leaderboard.
            </p>
          </div>

          <div className="mt-8 rounded-lg border border-hairline bg-surface p-6 sm:p-8">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
              {/* Sliders & Presets */}
              <div className="lg:col-span-5 space-y-5">
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => applyPreset(40, 35, 25)}
                    className="rounded-md border border-hairline bg-canvas-soft px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-[#eceae8] cursor-pointer"
                  >
                    Balanced (40 / 35 / 25)
                  </button>
                  <button
                    type="button"
                    onClick={() => applyPreset(60, 25, 15)}
                    className="rounded-md border border-hairline bg-canvas-soft px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-[#eceae8] cursor-pointer"
                  >
                    Coding-first (60 / 25 / 15)
                  </button>
                  <button
                    type="button"
                    onClick={() => applyPreset(25, 55, 20)}
                    className="rounded-md border border-hairline bg-canvas-soft px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-[#eceae8] cursor-pointer"
                  >
                    Academic honors (25 / 55 / 20)
                  </button>
                </div>

                <div className="space-y-4">
                  <div>
                    <div className="flex items-center justify-between text-[13px] mb-1.5">
                      <label htmlFor="criteria-coding" className="font-medium text-ink">
                        Coding (GitHub + LeetCode)
                      </label>
                      <span className="font-semibold text-ink tabular-nums">
                        {normalizedWeights.coding}%
                      </span>
                    </div>
                    <input
                      id="criteria-coding"
                      type="range"
                      min={0}
                      max={100}
                      value={codingWeight}
                      onChange={(e) => setCodingWeight(Number(e.target.value))}
                      className="w-full accent-primary cursor-pointer"
                    />
                  </div>

                  <div>
                    <div className="flex items-center justify-between text-[13px] mb-1.5">
                      <label
                        htmlFor="criteria-academics"
                        className="font-medium text-ink"
                      >
                        Academics (CGPA)
                      </label>
                      <span className="font-semibold text-ink tabular-nums">
                        {normalizedWeights.academics}%
                      </span>
                    </div>
                    <input
                      id="criteria-academics"
                      type="range"
                      min={0}
                      max={100}
                      value={academicsWeight}
                      onChange={(e) => setAcademicsWeight(Number(e.target.value))}
                      className="w-full accent-primary cursor-pointer"
                    />
                  </div>

                  <div>
                    <div className="flex items-center justify-between text-[13px] mb-1.5">
                      <label
                        htmlFor="criteria-innovation"
                        className="font-medium text-ink"
                      >
                        Innovation (Projects + Hackathons)
                      </label>
                      <span className="font-semibold text-ink tabular-nums">
                        {normalizedWeights.innovation}%
                      </span>
                    </div>
                    <input
                      id="criteria-innovation"
                      type="range"
                      min={0}
                      max={100}
                      value={innovationWeight}
                      onChange={(e) => setInnovationWeight(Number(e.target.value))}
                      className="w-full accent-primary cursor-pointer"
                    />
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <Link
                    to="/leaderboard"
                    className="inline-flex min-h-[40px] items-center justify-center gap-2 rounded-full bg-primary px-5 py-2 text-sm font-medium text-on-primary transition-colors duration-150 hover:bg-primary-active focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                  >
                    <span>Open live leaderboard</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>

                  <button
                    type="button"
                    onClick={() => applyPreset(40, 35, 25)}
                    className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border border-hairline bg-surface px-3.5 py-2 text-sm font-medium text-ink transition-colors duration-150 hover:bg-canvas-soft cursor-pointer"
                  >
                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Reset weights</span>
                  </button>
                </div>
              </div>

              {/* Live Re-ranked Candidate Table */}
              <div className="lg:col-span-7 rounded-md border border-hairline overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline bg-canvas-soft/60 px-4 py-2.5">
                  <span className="text-[13px] font-semibold text-ink">
                    Drive shortlist ranking
                  </span>
                  <span className="text-xs text-ink-muted">
                    Illustrative preview data
                  </span>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-[13px] tabular-nums">
                    <thead>
                      <tr className="border-b border-hairline bg-canvas-soft/30 text-xs text-ink-muted">
                        <th scope="col" className="py-2.5 pl-4 pr-2 font-medium">
                          Rank
                        </th>
                        <th scope="col" className="py-2.5 px-2 font-medium">
                          Student
                        </th>
                        <th scope="col" className="py-2.5 px-2 font-medium text-right">
                          Coding
                        </th>
                        <th scope="col" className="py-2.5 px-2 font-medium text-right">
                          CGPA
                        </th>
                        <th scope="col" className="py-2.5 px-2 font-medium text-right">
                          Innovation
                        </th>
                        <th
                          scope="col"
                          className="py-2.5 pl-2 pr-4 font-medium text-right"
                        >
                          Drive score
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-hairline">
                      {rankedCriteriaCandidates.map((student, idx) => (
                        <tr key={student.id} className="hover:bg-canvas-soft/40">
                          <td className="py-2.5 pl-4 pr-2 font-medium text-ink-muted">
                            #{idx + 1}
                          </td>
                          <td className="py-2.5 px-2">
                            <div className="font-medium text-ink">{student.name}</div>
                            <div className="text-xs text-ink-muted">
                              {student.branch}
                            </div>
                          </td>
                          <td className="py-2.5 px-2 text-right text-ink-secondary">
                            {student.coding.toFixed(1)}
                          </td>
                          <td className="py-2.5 px-2 text-right text-ink-secondary">
                            {student.cgpa.toFixed(2)}
                          </td>
                          <td className="py-2.5 px-2 text-right text-ink-secondary">
                            {student.innovation.toFixed(1)}
                          </td>
                          <td className="py-2.5 pl-2 pr-4 text-right font-semibold text-primary-active">
                            {student.driveScore.toFixed(1)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 5. Closing Band & Factual Minimal Footer */}
      <section className="border-t border-hairline bg-surface py-16">
        <div className="wrap">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
            <div>
              <div className="inline-flex items-center gap-2.5">
                <svg
                  width="24"
                  height="24"
                  viewBox="0 0 24 24"
                  fill="none"
                  aria-hidden="true"
                  className="shrink-0"
                >
                  <rect
                    x="1.25"
                    y="1.25"
                    width="21.5"
                    height="21.5"
                    rx="5"
                    fill="#ffffff"
                    stroke="#e6e6e6"
                    strokeWidth="1.5"
                  />
                  <rect
                    x="5.5"
                    y="6.75"
                    width="13"
                    height="2.25"
                    rx="1.125"
                    fill="#0075de"
                  />
                  <rect
                    x="5.5"
                    y="10.875"
                    width="9.5"
                    height="2.25"
                    rx="1.125"
                    fill="#000000"
                  />
                  <rect
                    x="5.5"
                    y="15"
                    width="6.25"
                    height="2.25"
                    rx="1.125"
                    fill="#615d59"
                  />
                </svg>
                <span className="text-[15px] font-semibold tracking-tight text-ink">
                  StudentRank
                </span>
              </div>
              <h2 className="mt-3 text-[1.5rem] sm:text-[1.75rem] font-bold leading-[1.2] tracking-[-0.02em] text-ink">
                Open verified branch shortlists or update a student profile
              </h2>
              <p className="mt-2 text-[15px] text-ink-secondary">
                Public leaderboards include only administrator-verified student
                accounts.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <Link
                to="/leaderboard"
                className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full bg-primary px-6 py-2.5 text-[15px] font-medium text-on-primary transition-colors duration-150 hover:bg-primary-active focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
              >
                <span>View leaderboard</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to={secondaryHeroTarget}
                className="inline-flex min-h-[44px] items-center justify-center rounded-full border border-hairline bg-surface px-6 py-2.5 text-[15px] font-medium text-ink transition-colors duration-150 hover:bg-canvas-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
              >
                {user ? secondaryHeroLabel : 'Create student profile'}
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-hairline bg-canvas-soft py-8">
        <div className="wrap flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 text-[13px] text-ink-secondary">
          <p>© 2026 StudentRank</p>
          <nav
            aria-label="Footer navigation"
            className="flex flex-wrap items-center gap-x-5 gap-y-2"
          >
            <Link
              to="/leaderboard"
              className="hover:text-ink transition-colors duration-150"
            >
              Leaderboard
            </Link>
            <Link
              to="/student"
              className="hover:text-ink transition-colors duration-150"
            >
              Student Portal
            </Link>
            <Link to="/admin" className="hover:text-ink transition-colors duration-150">
              Admin Console
            </Link>
            <Link to="/login" className="hover:text-ink transition-colors duration-150">
              Sign In
            </Link>
            <Link
              to="/register"
              className="hover:text-ink transition-colors duration-150"
            >
              Register
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
};
