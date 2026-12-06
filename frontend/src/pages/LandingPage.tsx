import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Award,
  BookOpen,
  Briefcase,
  Check,
  CheckCircle2,
  Code2,
  Cpu,
  FileText,
  Filter,
  FolderGit2,
  GitBranch,
  GraduationCap,
  Layers,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Trophy,
  type LucideIcon,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { BrandLogo } from '../components/layout/BrandLogo';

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

interface EvaluationAreaCard {
  parameter: string;
  focus: string;
  gate: string;
  icon: LucideIcon;
  badgeStyle: string;
  borderAccent: string;
}

const EVALUATION_PARAMETERS: EvaluationAreaCard[] = [
  {
    parameter: 'Academic Performance',
    focus: 'Cumulative GPA and steady semester consistency',
    gate: 'Admin-verified record',
    icon: GraduationCap,
    badgeStyle: 'bg-primary/10 text-primary',
    borderAccent: 'border-t-primary',
  },
  {
    parameter: 'Technical Projects',
    focus: 'Original builds, architecture, and shipped demos',
    gate: 'Repository check',
    icon: FolderGit2,
    badgeStyle: 'bg-sticker-teal/15 text-sticker-teal',
    borderAccent: 'border-t-sticker-teal',
  },
  {
    parameter: 'Competitive Hackathons',
    focus: 'Competition results and rapid engineering impact',
    gate: 'Admin triage audit',
    icon: Trophy,
    badgeStyle: 'bg-sticker-orange/15 text-sticker-orange',
    borderAccent: 'border-t-sticker-orange',
  },
  {
    parameter: 'Industry Certifications',
    focus: 'Recognized cloud, security, and core credentials',
    gate: 'Certificate check',
    icon: Award,
    badgeStyle: 'bg-sticker-sky/20 text-primary-active',
    borderAccent: 'border-t-sticker-sky',
  },
  {
    parameter: 'Internships & Experience',
    focus: 'Verified industry roles and production tenure',
    gate: 'Offer or completion',
    icon: Briefcase,
    badgeStyle: 'bg-secondary/10 text-secondary',
    borderAccent: 'border-t-secondary',
  },
  {
    parameter: 'GitHub Engineering',
    focus: 'Open-source repositories, PRs, and commit cadence',
    gate: 'OAuth / profile sync',
    icon: GitBranch,
    badgeStyle: 'bg-ink/8 text-ink',
    borderAccent: 'border-t-ink',
  },
  {
    parameter: 'LeetCode Problem Solving',
    focus: 'Algorithmic depth across problem difficulties',
    gate: 'Handle API sync',
    icon: Cpu,
    badgeStyle: 'bg-sticker-orange/15 text-sticker-orange-deep',
    borderAccent: 'border-t-sticker-orange',
  },
  {
    parameter: 'Academic Publications',
    focus: 'Peer-reviewed papers and research citations',
    gate: 'Venue & DOI audit',
    icon: FileText,
    badgeStyle: 'bg-sticker-purple/35 text-sticker-purple-deep',
    borderAccent: 'border-t-sticker-purple-deep',
  },
  {
    parameter: 'MOOCs, Workshops & Leadership',
    focus: 'Continuous learning tracks and campus leadership',
    gate: 'Admin verification',
    icon: BookOpen,
    badgeStyle: 'bg-sticker-green/15 text-[#0d6820]',
    borderAccent: 'border-t-sticker-green',
  },
];

const BRANCH_META: Record<
  PreviewBranch,
  { dotClass: string; badgeClass: string; barClass: string }
> = {
  AIML: {
    dotClass: 'bg-primary',
    badgeClass: 'bg-primary/10 text-primary border-primary/25',
    barClass: 'bg-primary',
  },
  Cybersecurity: {
    dotClass: 'bg-sticker-purple-deep',
    badgeClass:
      'bg-sticker-purple/30 text-sticker-purple-deep border-sticker-purple-deep/20',
    barClass: 'bg-sticker-purple-deep',
  },
  CSE: {
    dotClass: 'bg-sticker-teal',
    badgeClass: 'bg-sticker-teal/15 text-sticker-teal border-sticker-teal/30',
    barClass: 'bg-sticker-teal',
  },
};

function getRankBadgeClass(index: number): string {
  if (index === 0)
    return 'bg-sticker-orange/15 text-sticker-orange border-sticker-orange/30';
  if (index === 1) return 'bg-sticker-sky/20 text-primary-active border-sticker-sky/40';
  if (index === 2) return 'bg-sticker-teal/15 text-sticker-teal border-sticker-teal/30';
  return 'bg-canvas-soft text-ink-muted border-hairline';
}

function useRevealOnce<T extends HTMLElement>() {
  const ref = useRef<T | null>(null);
  const [visible, setVisible] = useState<boolean>(() => {
    if (
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      return true;
    }
    return false;
  });

  useEffect(() => {
    const el = ref.current;
    if (!el || visible) return;

    if (typeof IntersectionObserver === 'undefined') {
      setVisible(true);
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { threshold: 0.12, rootMargin: '0px 0px -48px 0px' }
    );

    observer.observe(el);
    return () => observer.disconnect();
  }, [visible]);

  return [ref, visible] as const;
}

const STATEMENT_TOKENS: Array<{ text: string; accent?: boolean }> = [
  { text: 'Raw' },
  { text: 'counts' },
  { text: 'reward' },
  { text: 'volume' },
  { text: 'over' },
  { text: 'depth.' },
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
  { text: 'scores' },
  { text: 'quality before quantity,', accent: true },
  { text: 'prioritizes' },
  { text: 'flagship work,', accent: true },
  { text: 'and' },
  { text: 'holds' },
  { text: 'new' },
  { text: 'submissions' },
  { text: 'under review' },
  { text: 'until verified.', accent: true },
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

  // One-shot marketing section reveals
  const [workflowsRef, workflowsVisible] = useRevealOnce<HTMLDivElement>();
  const [scoringRef, scoringVisible] = useRevealOnce<HTMLDivElement>();
  const [shortlistRef, shortlistVisible] = useRevealOnce<HTMLDivElement>();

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

  const activeBranchMeta = BRANCH_META[activeBranch];

  return (
    <div className="bg-canvas-soft text-ink">
      {/* 1. First Viewport: Split Hero */}
      <section className="relative overflow-hidden pt-8 pb-14 sm:pt-10 sm:pb-16">
        {/* Subtle Notion-paper ambient color glow behind the hero preview */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 right-[-6rem] h-[420px] w-[420px] rounded-full bg-sticker-sky/12 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-28 right-40 h-[300px] w-[300px] rounded-full bg-sticker-purple/18 blur-3xl"
        />

        <div className="wrap relative">
          <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] gap-10 xl:gap-12 items-start">
            {/* Left Column: Sticker Pill + H1 + Sub-line + Visual Proof + Two Actions */}
            <div className="pt-1 xl:pt-2">
              <div className="hero-enter inline-flex items-center gap-2 rounded-full border border-hairline bg-surface px-3 py-1 text-xs font-medium text-ink-secondary shadow-level-1">
                <span
                  className="h-2 w-2 rounded-full bg-sticker-green"
                  aria-hidden="true"
                />
                <span>Campus placement intelligence &amp; verified portfolios</span>
              </div>

              <h1 className="hero-enter hero-enter-delay-1 mt-4 text-[2.25rem] sm:text-[2.875rem] lg:text-[3.15rem] font-bold leading-[1.06] tracking-[-0.03em] text-ink text-balance">
                Verified student rankings for{' '}
                <span className="text-primary">college placements</span>
              </h1>

              <p className="hero-enter hero-enter-delay-2 mt-5 text-[16px] leading-[1.55] text-ink-secondary max-w-[46ch]">
                Students maintain verified portfolios and live coding profiles in one
                hub. Placement teams filter cohorts and export recruiter-ready
                shortlists in seconds.
              </p>

              {/* Visual capability chips instead of a flat monochrome footnote */}
              <div className="hero-enter hero-enter-delay-2 mt-5 flex flex-wrap gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-2.5 py-1 text-xs font-medium text-ink-secondary">
                  <ShieldCheck
                    className="h-3.5 w-3.5 text-sticker-teal"
                    aria-hidden="true"
                  />
                  Admin-verified cohorts
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-2.5 py-1 text-xs font-medium text-ink-secondary">
                  <Code2 className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                  GitHub &amp; LeetCode sync
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-2.5 py-1 text-xs font-medium text-ink-secondary">
                  <Sparkles
                    className="h-3.5 w-3.5 text-sticker-orange"
                    aria-hidden="true"
                  />
                  Role-weighted shortlists
                </span>
              </div>

              <div className="hero-enter hero-enter-delay-3 mt-7 flex flex-wrap items-center gap-3">
                <Link
                  to="/leaderboard"
                  className="btn-press inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full bg-primary px-6 py-2.5 text-[15px] font-medium text-on-primary hover:bg-primary-active active:bg-primary-active focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                >
                  <span>View leaderboard</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>

                <Link
                  to={secondaryHeroTarget}
                  className="btn-press inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full border border-hairline bg-surface px-6 py-2.5 text-[15px] font-medium text-ink hover:bg-canvas-soft active:bg-[#eceae8] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                >
                  <span>{secondaryHeroLabel}</span>
                </Link>
              </div>
            </div>

            {/* Right Column: Interactive Notion-style Teacher Shortlist Preview */}
            <div
              className="hero-enter hero-enter-delay-2 rounded-xl border border-hairline bg-surface shadow-level-1 overflow-hidden"
              aria-label="Interactive teacher shortlist preview"
            >
              {/* Subtle top color bar */}
              <div className="grid grid-cols-4 h-1">
                <span className="bg-primary" />
                <span className="bg-sticker-teal" />
                <span className="bg-sticker-orange" />
                <span className="bg-sticker-purple" />
              </div>

              {/* Frame Header */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline px-4 py-3 sm:px-5">
                <div className="flex items-center gap-2">
                  <span
                    className={`h-2.5 w-2.5 rounded-full transition-colors duration-200 ${activeBranchMeta.dotClass}`}
                    aria-hidden="true"
                  />
                  <span className="text-[13px] font-semibold text-ink">
                    Branch shortlist workspace
                  </span>
                </div>
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors duration-200 ${activeBranchMeta.badgeClass}`}
                >
                  {activeBranch} Cohort · Preview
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
                    const branchDot = BRANCH_META[branch].dotClass;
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
                        className={`relative inline-flex items-center gap-1.5 shrink-0 pb-2.5 text-[13px] font-medium transition-colors duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary ${
                          selected
                            ? 'text-primary-active after:absolute after:inset-x-0 after:bottom-0 after:h-[2px] after:bg-primary'
                            : 'text-ink-muted hover:text-ink'
                        }`}
                      >
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${branchDot}`}
                          aria-hidden="true"
                        />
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
                      className={`btn-press inline-flex min-h-[32px] items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium cursor-pointer ${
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
                      className={`btn-press inline-flex min-h-[32px] items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium tabular-nums cursor-pointer ${
                        minCgpa8
                          ? 'border-sticker-teal/40 bg-sticker-teal/15 text-sticker-teal'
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
                              ? 'bg-primary/10 text-primary-active'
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
                        className="transition-colors duration-150 hover:bg-canvas-soft/60"
                      >
                        <td className="py-2.5 pl-4 pr-2 sm:pl-5">
                          <span
                            className={`inline-flex h-6 min-w-[28px] items-center justify-center rounded-md border px-1.5 text-xs font-semibold ${getRankBadgeClass(
                              index
                            )}`}
                          >
                            #{index + 1}
                          </span>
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
                        <td className="py-2.5 px-2 text-right">
                          <div className="inline-flex flex-col items-end gap-1">
                            <span className="font-semibold text-ink">
                              {student.overallScore.toFixed(1)}
                            </span>
                            <span className="block h-1 w-14 overflow-hidden rounded-full bg-canvas-soft">
                              <span
                                className={`block h-full w-full origin-left rounded-full transition-transform duration-300 ${activeBranchMeta.barClass}`}
                                style={{
                                  transform: `scaleX(${Math.min(1, student.overallScore / 100)})`,
                                  transitionTimingFunction: 'var(--ease-out)',
                                }}
                              />
                            </span>
                          </div>
                        </td>
                        <td className="py-2.5 pl-2 pr-4 text-right sm:pr-5">
                          <span className="inline-flex items-center gap-1 rounded-full bg-sticker-green/12 px-2 py-0.5 text-[11px] font-medium text-[#0d6820]">
                            <CheckCircle2
                              className="h-3 w-3 text-sticker-green"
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

      {/* 2. Workflow & Visual Evaluation Grid */}
      <section
        id="workflows"
        className="border-t border-hairline bg-canvas-soft py-16 sm:py-20"
      >
        <div
          ref={workflowsRef}
          data-visible={workflowsVisible}
          className="wrap reveal-up"
        >
          <div className="max-w-[62ch]">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-sticker-sky/18 px-3 py-1 text-xs font-semibold text-primary-active">
              <Layers className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Unified Workflow</span>
            </span>
            <h2 className="mt-3 text-[1.75rem] sm:text-[2.25rem] font-bold leading-[1.14] tracking-[-0.025em] text-ink">
              One verified record, two clear workflows
            </h2>
            <p className="mt-3 text-[16px] leading-[1.55] text-ink-secondary">
              Students keep academic profiles and connected coding metrics current;
              faculty and placement coordinators filter cohorts and export CSV
              shortlists.
            </p>
          </div>

          {/* Two-sided Color-Accented Workflow Cards */}
          <div className="mt-10 grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="card-hover rounded-xl border border-hairline bg-surface overflow-hidden">
              <div className="h-1 bg-primary" />
              <div className="p-6">
                <div className="flex items-center justify-between border-b border-hairline pb-4">
                  <div className="flex items-center gap-3">
                    <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <GraduationCap className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div>
                      <h3 className="text-[17px] font-semibold tracking-[-0.015em] text-ink">
                        For students
                      </h3>
                      <p className="text-xs text-ink-muted">Portfolio &amp; sync</p>
                    </div>
                  </div>
                  <span className="rounded-full bg-sticker-sky/20 px-2.5 py-0.5 text-[11px] font-medium text-primary-active">
                    My Profile
                  </span>
                </div>
                <ol className="mt-4 space-y-3.5">
                  {[
                    {
                      title: 'Academic profile & live handles',
                      desc: 'Keep CGPA, branch, and batch updated alongside GitHub & LeetCode sync.',
                    },
                    {
                      title: 'Eight verified achievement tracks',
                      desc: 'Log projects, hackathons, internships, certifications, papers, and leadership.',
                    },
                    {
                      title: 'Admin verification gate',
                      desc: 'Submitted documents enter review before counting toward public rankings.',
                    },
                    {
                      title: 'Dedicated score composition view',
                      desc: 'Move cleanly across Portfolio, Connected platforms, and Score composition.',
                    },
                  ].map((step, idx) => (
                    <li key={step.title} className="flex items-start gap-3">
                      <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary/12 text-[11px] font-bold text-primary tabular-nums">
                        {idx + 1}
                      </span>
                      <div>
                        <div className="text-[14px] font-medium text-ink">
                          {step.title}
                        </div>
                        <p className="mt-0.5 text-[13px] leading-[1.45] text-ink-muted">
                          {step.desc}
                        </p>
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
            </div>

            <div className="card-hover rounded-xl border border-hairline bg-surface overflow-hidden">
              <div className="h-1 bg-sticker-teal" />
              <div className="p-6">
                <div className="flex items-center justify-between border-b border-hairline pb-4">
                  <div className="flex items-center gap-3">
                    <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-sticker-teal/15 text-sticker-teal">
                      <Filter className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div>
                      <h3 className="text-[17px] font-semibold tracking-[-0.015em] text-ink">
                        For teachers &amp; placement teams
                      </h3>
                      <p className="text-xs text-ink-muted">
                        Filter, verify &amp; export
                      </p>
                    </div>
                  </div>
                  <span className="rounded-full bg-sticker-teal/15 px-2.5 py-0.5 text-[11px] font-medium text-sticker-teal">
                    Admin Console
                  </span>
                </div>
                <ol className="mt-4 space-y-3.5">
                  {[
                    {
                      title: 'Cohort & branch isolation',
                      desc: 'Filter BTech, MTech, BCA, MCA, BSc, and MSc across engineering branches.',
                    },
                    {
                      title: 'CGPA cutoffs & Top-N slicing',
                      desc: 'Apply GPA thresholds and lock shortlists to Top 10, Top 20, or Top 50.',
                    },
                    {
                      title: 'Drive-specific weight tuning',
                      desc: 'Rebalance Coding, Academics, and Innovation focus per company drive.',
                    },
                    {
                      title: 'AI triage & dedicated CSV export',
                      desc: 'Approve flagged evidence and download recruiter-ready CSV shortlists.',
                    },
                  ].map((step, idx) => (
                    <li key={step.title} className="flex items-start gap-3">
                      <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-sticker-teal/15 text-[11px] font-bold text-sticker-teal tabular-nums">
                        {idx + 1}
                      </span>
                      <div>
                        <div className="text-[14px] font-medium text-ink">
                          {step.title}
                        </div>
                        <p className="mt-0.5 text-[13px] leading-[1.45] text-ink-muted">
                          {step.desc}
                        </p>
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          </div>

          {/* 9-Dimension Colored Sticker Bento Grid (replaces dense text table) */}
          <div className="mt-10">
            <div className="flex flex-wrap items-baseline justify-between gap-2 mb-4">
              <h3
                id="evaluation-matrix-title"
                className="text-[18px] font-semibold text-ink"
              >
                Nine verified evaluation dimensions
              </h3>
              <span className="text-xs text-ink-muted">
                Normalized 0–100 index · Institutional weights configurable
              </span>
            </div>

            <div
              role="region"
              aria-labelledby="evaluation-matrix-title"
              className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5"
            >
              {EVALUATION_PARAMETERS.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.parameter}
                    style={{
                      transitionDelay: workflowsVisible ? `${idx * 35}ms` : '0ms',
                    }}
                    className={`card-hover reveal-up rounded-xl border border-hairline border-t-2 ${item.borderAccent} bg-surface p-4 flex flex-col justify-between gap-3`}
                    data-visible={workflowsVisible}
                  >
                    <div className="flex items-start gap-3">
                      <span
                        className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${item.badgeStyle}`}
                      >
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div className="min-w-0">
                        <h4 className="text-[14px] font-semibold text-ink leading-snug">
                          {item.parameter}
                        </h4>
                        <p className="mt-1 text-[13px] leading-[1.45] text-ink-muted">
                          {item.focus}
                        </p>
                      </div>
                    </div>
                    <div className="pt-2 border-t border-hairline flex items-center justify-between text-[11px]">
                      <span className="text-ink-faint font-medium">Verification</span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-canvas-soft px-2 py-0.5 font-medium text-ink-secondary border border-hairline">
                        <CheckCircle2
                          className="h-3 w-3 text-sticker-green"
                          aria-hidden="true"
                        />
                        {item.gate}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* 3. Scroll-driven Statement & Visual Anti-Gaming Principles */}
      <section
        id="scoring"
        ref={statementRef}
        className="border-t border-hairline bg-surface py-16 sm:py-24"
      >
        <div ref={scoringRef} data-visible={scoringVisible} className="wrap reveal-up">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-sticker-orange/15 px-3 py-1 text-xs font-semibold text-sticker-orange">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Integrity First</span>
          </span>
          <h2 className="mt-3 text-[1.75rem] sm:text-[2.25rem] font-bold leading-[1.14] tracking-[-0.025em] text-ink">
            Built to stop score inflation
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
            <div className="card-hover rounded-xl border border-hairline border-t-2 border-t-sticker-orange bg-canvas-soft/50 p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="text-xs font-semibold text-sticker-orange">
                  Anti-inflation design
                </div>
                <h3 className="mt-1.5 text-[16px] font-semibold text-ink">
                  Quality over volume
                </h3>
                <p className="mt-1.5 text-[13.5px] leading-[1.5] text-ink-secondary">
                  High-impact verified achievements carry meaningful weight, while
                  repetitive low-effort submissions cannot inflate rankings.
                </p>
              </div>
              <div className="flex items-end gap-1.5 pt-2" aria-hidden="true">
                <span className="h-7 flex-1 rounded-xs bg-sticker-orange" />
                <span className="h-5 flex-1 rounded-xs bg-sticker-orange/70" />
                <span className="h-3.5 flex-1 rounded-xs bg-sticker-orange/45" />
                <span className="h-2.5 flex-1 rounded-xs bg-sticker-orange/25" />
                <span className="h-2 flex-1 rounded-xs bg-sticker-orange/15" />
              </div>
            </div>

            <div className="card-hover rounded-xl border border-hairline border-t-2 border-t-primary bg-canvas-soft/50 p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="text-xs font-semibold text-primary">
                  Portfolio prioritization
                </div>
                <h3 className="mt-1.5 text-[16px] font-semibold text-ink">
                  Flagship project protection
                </h3>
                <p className="mt-1.5 text-[13.5px] leading-[1.5] text-ink-secondary">
                  Your strongest verified builds anchor your score first so experimental
                  side demos never dilute flagship engineering work.
                </p>
              </div>
              <div className="space-y-1.5 pt-1" aria-hidden="true">
                <div className="flex items-center gap-2 text-[11px] text-ink-muted">
                  <span className="w-16">Flagship</span>
                  <span className="h-2 flex-1 rounded-full bg-primary" />
                </div>
                <div className="flex items-center gap-2 text-[11px] text-ink-muted">
                  <span className="w-16">Secondary</span>
                  <span className="h-2 w-2/3 rounded-full bg-sticker-sky" />
                </div>
                <div className="flex items-center gap-2 text-[11px] text-ink-muted">
                  <span className="w-16">Minor</span>
                  <span className="h-2 w-1/3 rounded-full bg-sticker-sky/45" />
                </div>
              </div>
            </div>

            <div className="card-hover rounded-xl border border-hairline border-t-2 border-t-sticker-green bg-canvas-soft/50 p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="text-xs font-semibold text-[#0d6820]">
                  Verification gate
                </div>
                <h3 className="mt-1.5 text-[16px] font-semibold text-ink">
                  Admin verification quarantine
                </h3>
                <p className="mt-1.5 text-[13.5px] leading-[1.5] text-ink-secondary">
                  Unverified accounts edit portfolios privately. Only reviewed profiles
                  and verified evidence appear in public rankings and CSV exports.
                </p>
              </div>
              <div
                className="flex flex-wrap items-center gap-1.5 pt-1"
                aria-hidden="true"
              >
                <span className="rounded-full bg-sticker-orange/15 px-2 py-0.5 text-[11px] font-medium text-sticker-orange">
                  Submitted
                </span>
                <span className="text-ink-faint text-xs">-&gt;</span>
                <span className="rounded-full bg-primary/12 px-2 py-0.5 text-[11px] font-medium text-primary">
                  Admin audit
                </span>
                <span className="text-ink-faint text-xs">-&gt;</span>
                <span className="rounded-full bg-sticker-green/15 px-2 py-0.5 text-[11px] font-medium text-[#0d6820]">
                  Ranked
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 4. Custom Criteria & Placement Export */}
      <section
        id="shortlists"
        className="border-t border-hairline bg-canvas-soft py-16 sm:py-20"
      >
        <div
          ref={shortlistRef}
          data-visible={shortlistVisible}
          className="wrap reveal-up"
        >
          <div className="max-w-[60ch]">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-sticker-teal/15 px-3 py-1 text-xs font-semibold text-sticker-teal">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Interactive Shortlist Simulator</span>
            </span>
            <h2 className="mt-3 text-[1.75rem] sm:text-[2.25rem] font-bold leading-[1.14] tracking-[-0.025em] text-ink">
              Custom placement criteria for each drive
            </h2>
            <p className="mt-3 text-[16px] leading-[1.55] text-ink-secondary">
              Re-weight Coding, Academics, and Innovation percentages for a recruiting
              role and watch the candidate ranking update in real time.
            </p>
          </div>

          <div className="mt-8 rounded-xl border border-hairline bg-surface p-6 sm:p-8 shadow-level-1">
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-8 items-start">
              {/* Sliders, Live Mix Bar & Presets */}
              <div className="xl:col-span-5 space-y-5">
                {/* Live Color-Coded Proportion Bar */}
                <div>
                  <div className="flex items-center justify-between text-xs font-medium text-ink-muted mb-1.5">
                    <span>Active weight mix</span>
                    <span className="tabular-nums">
                      {normalizedWeights.coding}% / {normalizedWeights.academics}% /{' '}
                      {normalizedWeights.innovation}%
                    </span>
                  </div>
                  <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-canvas-soft border border-hairline">
                    <div
                      className="absolute inset-0 bg-primary transition-[clip-path] duration-200"
                      style={{
                        clipPath: `inset(0 ${100 - normalizedWeights.coding}% 0 0)`,
                        transitionTimingFunction: 'var(--ease-out)',
                      }}
                    />
                    <div
                      className="absolute inset-0 bg-sticker-teal transition-[clip-path] duration-200"
                      style={{
                        clipPath: `inset(0 ${Math.max(0, 100 - normalizedWeights.coding - normalizedWeights.academics)}% 0 ${normalizedWeights.coding}%)`,
                        transitionTimingFunction: 'var(--ease-out)',
                      }}
                    />
                    <div
                      className="absolute inset-0 bg-sticker-orange transition-[clip-path] duration-200"
                      style={{
                        clipPath: `inset(0 0 0 ${Math.min(100, normalizedWeights.coding + normalizedWeights.academics)}%)`,
                        transitionTimingFunction: 'var(--ease-out)',
                      }}
                    />
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => applyPreset(40, 35, 25)}
                    className="btn-press rounded-md border border-hairline bg-canvas-soft px-3 py-1.5 text-xs font-medium text-ink hover:bg-[#eceae8] cursor-pointer"
                  >
                    Balanced (40 / 35 / 25)
                  </button>
                  <button
                    type="button"
                    onClick={() => applyPreset(60, 25, 15)}
                    className="btn-press rounded-md border border-hairline bg-canvas-soft px-3 py-1.5 text-xs font-medium text-ink hover:bg-[#eceae8] cursor-pointer"
                  >
                    Coding-first (60 / 25 / 15)
                  </button>
                  <button
                    type="button"
                    onClick={() => applyPreset(25, 55, 20)}
                    className="btn-press rounded-md border border-hairline bg-canvas-soft px-3 py-1.5 text-xs font-medium text-ink hover:bg-[#eceae8] cursor-pointer"
                  >
                    Academic honors (25 / 55 / 20)
                  </button>
                </div>

                <div className="space-y-4">
                  <div>
                    <div className="flex items-center justify-between text-[13px] mb-1.5">
                      <label
                        htmlFor="criteria-coding"
                        className="inline-flex items-center gap-1.5 font-medium text-ink"
                      >
                        <span
                          className="h-2 w-2 rounded-full bg-primary"
                          aria-hidden="true"
                        />
                        <span>Coding (GitHub + LeetCode)</span>
                      </label>
                      <span className="font-semibold text-primary tabular-nums">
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
                        className="inline-flex items-center gap-1.5 font-medium text-ink"
                      >
                        <span
                          className="h-2 w-2 rounded-full bg-sticker-teal"
                          aria-hidden="true"
                        />
                        <span>Academics (CGPA)</span>
                      </label>
                      <span className="font-semibold text-sticker-teal tabular-nums">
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
                      className="w-full accent-sticker-teal cursor-pointer"
                    />
                  </div>

                  <div>
                    <div className="flex items-center justify-between text-[13px] mb-1.5">
                      <label
                        htmlFor="criteria-innovation"
                        className="inline-flex items-center gap-1.5 font-medium text-ink"
                      >
                        <span
                          className="h-2 w-2 rounded-full bg-sticker-orange"
                          aria-hidden="true"
                        />
                        <span>Innovation (Projects + Hackathons)</span>
                      </label>
                      <span className="font-semibold text-sticker-orange tabular-nums">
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
                      className="w-full accent-sticker-orange cursor-pointer"
                    />
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <Link
                    to="/leaderboard"
                    className="btn-press inline-flex min-h-[40px] items-center justify-center gap-2 rounded-full bg-primary px-5 py-2 text-sm font-medium text-on-primary hover:bg-primary-active focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                  >
                    <span>Open live leaderboard</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>

                  <button
                    type="button"
                    onClick={() => applyPreset(40, 35, 25)}
                    className="btn-press inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border border-hairline bg-surface px-3.5 py-2 text-sm font-medium text-ink hover:bg-canvas-soft cursor-pointer"
                  >
                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Reset weights</span>
                  </button>
                </div>
              </div>

              {/* Live Re-ranked Candidate Table */}
              <div className="xl:col-span-7 rounded-lg border border-hairline overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline bg-canvas-soft/60 px-4 py-2.5">
                  <span className="text-[13px] font-semibold text-ink">
                    Drive shortlist ranking
                  </span>
                  <span className="text-xs text-ink-muted">
                    Updates as you adjust weights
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
                        <tr
                          key={student.id}
                          className="transition-colors duration-150 hover:bg-canvas-soft/50"
                        >
                          <td className="py-2.5 pl-4 pr-2">
                            <span
                              className={`inline-flex h-6 min-w-[28px] items-center justify-center rounded-md border px-1.5 text-xs font-semibold ${getRankBadgeClass(
                                idx
                              )}`}
                            >
                              #{idx + 1}
                            </span>
                          </td>
                          <td className="py-2.5 px-2">
                            <div className="font-medium text-ink">{student.name}</div>
                            <span
                              className={`mt-0.5 inline-block rounded-full border px-1.5 py-0.2 text-[10px] font-medium ${
                                BRANCH_META[student.branch as PreviewBranch].badgeClass
                              }`}
                            >
                              {student.branch}
                            </span>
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
                          <td className="py-2.5 pl-2 pr-4 text-right">
                            <div className="inline-flex flex-col items-end gap-1">
                              <span className="font-semibold text-primary-active">
                                {student.driveScore.toFixed(1)}
                              </span>
                              <span className="block h-1 w-16 overflow-hidden rounded-full bg-canvas-soft">
                                <span
                                  className="block h-full w-full origin-left rounded-full bg-primary transition-transform duration-300"
                                  style={{
                                    transform: `scaleX(${Math.min(1, student.driveScore / 100)})`,
                                    transitionTimingFunction: 'var(--ease-out)',
                                  }}
                                />
                              </span>
                            </div>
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
              <div className="inline-flex">
                <BrandLogo />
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
                className="btn-press inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full bg-primary px-6 py-2.5 text-[15px] font-medium text-on-primary hover:bg-primary-active focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
              >
                <span>View leaderboard</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to={secondaryHeroTarget}
                className="btn-press inline-flex min-h-[44px] items-center justify-center rounded-full border border-hairline bg-surface px-6 py-2.5 text-[15px] font-medium text-ink hover:bg-canvas-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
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
            {user?.role === 'admin' && (
              <Link
                to="/admin/export"
                className="hover:text-ink transition-colors duration-150"
              >
                Export CSV
              </Link>
            )}
            {!user && (
              <>
                <Link
                  to="/login"
                  className="hover:text-ink transition-colors duration-150"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="hover:text-ink transition-colors duration-150"
                >
                  Register
                </Link>
              </>
            )}
          </nav>
        </div>
      </footer>
    </div>
  );
};
