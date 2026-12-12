import React, { useState } from 'react';
import {
  Award,
  BookOpen,
  Trophy,
  Code2,
  FileText,
  Briefcase,
  Wrench,
  Users,
  Plus,
  Trash2,
  ExternalLink,
  CheckCircle2,
  Clock,
  HelpCircle,
  AlertTriangle,
  XCircle,
  Sparkles,
} from 'lucide-react';
import type {
  StudentProfile,
  VerificationStatus,
  Project,
  Certification,
  Hackathon,
  Internship,
  Publication,
  EvaluationStageInfo,
} from '../../types';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import type { StickerVariant } from '../ui/Badge';
import { AddAchievementModal } from './AddAchievementModal';
import type { AchievementCategory } from './AddAchievementModal';
import { ScorecardModal } from './ScorecardModal';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { useLeaderboardSocket } from '../../hooks/useLeaderboardSocket';

interface AchievementSectionProps {
  profile: StudentProfile;
  onRefresh: () => void;
}

type FacetKey = 'all' | AchievementCategory;

interface FacetConfig {
  key: AchievementCategory;
  label: string;
  singularLabel: string;
  icon: React.ComponentType<{ className?: string }>;
  variant: StickerVariant;
  count: number;
  isEvaluated: boolean;
}

type EvaluatedAchievement =
  Project | Certification | Hackathon | Internship | Publication;

interface NormalizedEntry {
  id: string;
  category: AchievementCategory;
  categoryLabel: string;
  categoryVariant: StickerVariant;
  title: string;
  subtitle?: string | null;
  detailBadge?: string | null;
  techText?: string | null;
  metaText?: string | null;
  links: Array<{ label: string; href: string }>;
  isEvaluated: boolean;
  verificationStatus?: VerificationStatus;
  scoreAwarded?: number | null;
  hasCrawlError: boolean;
  aiStatus?: string;
  rawItem: EvaluatedAchievement | null;
  createdAt: string;
  priority: number;
}

const getAiEvalFields = (item: EvaluatedAchievement) => {
  const aiEval = item.ai_evaluation as Record<string, unknown> | null | undefined;
  return {
    hasCrawlError: Boolean(aiEval?.crawl_error),
    aiStatus: typeof aiEval?.status === 'string' ? aiEval.status : undefined,
  };
};

const STATUS_PRIORITY: Record<string, number> = {
  NEEDS_CLARIFICATION: 0,
  PROCESSING: 1,
  FLAGGED_FOR_REVIEW: 2,
  PENDING: 3,
  REJECTED: 4,
  VERIFIED: 5,
};

const AchievementStatusChip: React.FC<{
  status?: VerificationStatus;
  scoreAwarded?: number | null;
  liveStage?: EvaluationStageInfo;
  hasCrawlError?: boolean;
  aiStatus?: string;
  onClick?: () => void;
}> = ({
  status = 'PENDING',
  scoreAwarded,
  liveStage,
  hasCrawlError,
  aiStatus,
  onClick,
}) => {
  let badgeContent = null;
  switch (status) {
    case 'VERIFIED':
      badgeContent = (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-emerald-500/10 text-emerald-600 border border-emerald-500/20">
          <CheckCircle2 className="h-3 w-3 mr-1" />
          Verified · {(scoreAwarded ?? 0).toFixed(1)} pts
        </span>
      );
      break;
    case 'PROCESSING':
      badgeContent = (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-500/10 text-amber-600 border border-amber-500/20 animate-pulse">
          <Clock className="h-3 w-3 mr-1 shrink-0" />
          <span className="truncate max-w-[200px]">
            {liveStage?.stageLabel || 'Analyzing...'}
            {typeof liveStage?.progressPct === 'number'
              ? ` (${liveStage.progressPct}%)`
              : ''}
          </span>
        </span>
      );
      break;
    case 'NEEDS_CLARIFICATION':
      badgeContent = hasCrawlError ? (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-red-500/10 text-red-600 border border-red-500/25">
          <AlertTriangle className="h-3 w-3 mr-1" />
          GitHub Error · Action Needed
        </span>
      ) : (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-sky-500/10 text-sky-600 border border-sky-500/20">
          <HelpCircle className="h-3 w-3 mr-1" />
          Action Needed
        </span>
      );
      break;
    case 'FLAGGED_FOR_REVIEW':
      badgeContent = (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-500/10 text-amber-700 border border-amber-500/20">
          <AlertTriangle className="h-3 w-3 mr-1" />
          Under Review
        </span>
      );
      break;
    case 'REJECTED':
      badgeContent = (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-red-500/10 text-red-600 border border-red-500/20">
          <XCircle className="h-3 w-3 mr-1" />
          Rejected
        </span>
      );
      break;
    default:
      badgeContent = liveStage ? (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-500/10 text-amber-600 border border-amber-500/20 animate-pulse">
          <Clock className="h-3 w-3 mr-1 shrink-0" />
          <span className="truncate max-w-[200px]">{liveStage.stageLabel}</span>
        </span>
      ) : aiStatus === 'LLM_FAILED' || aiStatus === 'QUEUE_ERROR' ? (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-500/10 text-amber-700 border border-amber-500/25">
          <AlertTriangle className="h-3 w-3 mr-1 shrink-0" />
          AI Unavailable · Queued for Retry
        </span>
      ) : (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-canvas-soft text-ink-muted border border-hairline">
          <Clock className="h-3 w-3 mr-1" />
          Queued
        </span>
      );
  }

  if (onClick) {
    return (
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          onClick();
        }}
        className="cursor-pointer hover:opacity-85 transition-opacity"
        title="View transparent AI scorecard"
      >
        {badgeContent}
      </button>
    );
  }
  return badgeContent;
};

export const AchievementSection: React.FC<AchievementSectionProps> = ({
  profile,
  onRefresh,
}) => {
  const { success, error } = useToast();
  const [activeFacet, setActiveFacet] = useState<FacetKey>('all');
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const [selectedTarget, setSelectedTarget] = useState<{
    id: string;
    category: AchievementCategory;
  } | null>(null);
  const [isScorecardOpen, setIsScorecardOpen] = useState(false);
  const [liveStages, setLiveStages] = useState<Record<string, EvaluationStageInfo>>({});

  useLeaderboardSocket({
    enabled: true,
    onEvent: (event) => {
      if (event.student_id !== profile.id) return;

      if (event.type === 'EVALUATION_STAGE' && event.achievement_id) {
        const achId = event.achievement_id;
        setLiveStages((prev) => ({
          ...prev,
          [achId]: {
            stage: event.stage || 'PROCESSING',
            stageLabel: event.stage_label || 'Processing...',
            progressPct: event.progress_pct,
            detail: event.detail,
            error: event.error,
          },
        }));
        if (event.stage === 'ERROR' && event.error?.message) {
          error(event.error.message);
        }
        if (event.stage === 'PROCESSING' || event.stage === 'ERROR') {
          onRefresh();
        }
        return;
      }

      if (event.type === 'ACHIEVEMENT_EVALUATED' || event.type === 'SCORE_UPDATED') {
        if (event.achievement_id) {
          setLiveStages((prev) => {
            if (!prev[event.achievement_id!]) return prev;
            const next = { ...prev };
            delete next[event.achievement_id!];
            return next;
          });
        }
        onRefresh();
      }
    },
  });

  const facets: FacetConfig[] = [
    {
      key: 'projects',
      label: 'Projects',
      singularLabel: 'Project',
      icon: Code2,
      variant: 'teal',
      count: profile.projects?.length || 0,
      isEvaluated: true,
    },
    {
      key: 'internships',
      label: 'Internships',
      singularLabel: 'Internship',
      icon: Briefcase,
      variant: 'green',
      count: profile.internships?.length || 0,
      isEvaluated: true,
    },
    {
      key: 'certifications',
      label: 'Certifications',
      singularLabel: 'Certification',
      icon: Award,
      variant: 'sky',
      count: profile.certifications?.length || 0,
      isEvaluated: true,
    },
    {
      key: 'hackathons',
      label: 'Hackathons',
      singularLabel: 'Hackathon',
      icon: Trophy,
      variant: 'orange',
      count: profile.hackathons?.length || 0,
      isEvaluated: true,
    },
    {
      key: 'publications',
      label: 'Publications',
      singularLabel: 'Publication',
      icon: FileText,
      variant: 'pink',
      count: profile.publications?.length || 0,
      isEvaluated: true,
    },
    {
      key: 'mooc-courses',
      label: 'MOOCs',
      singularLabel: 'MOOC',
      icon: BookOpen,
      variant: 'purple',
      count: profile.mooc_courses?.length || 0,
      isEvaluated: false,
    },
    {
      key: 'workshops',
      label: 'Workshops',
      singularLabel: 'Workshop',
      icon: Wrench,
      variant: 'brown',
      count: profile.workshops?.length || 0,
      isEvaluated: false,
    },
    {
      key: 'leadership',
      label: 'Leadership',
      singularLabel: 'Leadership',
      icon: Users,
      variant: 'indigo',
      count: profile.leadership_roles?.length || 0,
      isEvaluated: false,
    },
  ];

  const handleDelete = async (category: AchievementCategory, id: string) => {
    if (!window.confirm('Are you sure you want to delete this achievement record?')) {
      return;
    }

    setDeletingId(id);
    try {
      await apiClient.delete(`/students/me/${category}/${id}`);
      success('Achievement deleted successfully.');
      onRefresh();
    } catch {
      error('Failed to delete achievement.');
    } finally {
      setDeletingId(null);
    }
  };

  const openScorecard = (id: string, category: AchievementCategory) => {
    setSelectedTarget({ id, category });
    setIsScorecardOpen(true);
  };

  const resolveSelectedAchievement = (): EvaluatedAchievement | null => {
    if (!selectedTarget) return null;
    const listMap: Partial<Record<AchievementCategory, EvaluatedAchievement[]>> = {
      certifications: profile.certifications,
      hackathons: profile.hackathons,
      projects: profile.projects,
      publications: profile.publications,
      internships: profile.internships,
    };
    const items = listMap[selectedTarget.category] || [];
    return items.find((it) => it.id === selectedTarget.id) || null;
  };

  const buildAllEntries = (): NormalizedEntry[] => {
    const entries: NormalizedEntry[] = [];

    for (const item of profile.projects || []) {
      const repo = item.github_url || item.repo_url;
      const live = item.live_url || item.demo_url;
      const links: Array<{ label: string; href: string }> = [];
      if (repo) links.push({ label: 'Source', href: repo });
      if (live) links.push({ label: 'Live Demo', href: live });
      const techDisplay = Array.isArray(item.tech_stack)
        ? item.tech_stack.join(', ')
        : item.tech_stack;

      entries.push({
        id: item.id,
        category: 'projects',
        categoryLabel: 'Project',
        categoryVariant: 'teal',
        title: item.title,
        subtitle: item.description,
        techText: techDisplay,
        links,
        isEvaluated: true,
        verificationStatus: item.verification_status,
        scoreAwarded: item.score_awarded,
        ...getAiEvalFields(item),
        rawItem: item,
        createdAt: item.created_at,
        priority: STATUS_PRIORITY[item.verification_status || 'PENDING'] ?? 3,
      });
    }

    for (const item of profile.internships || []) {
      const company = item.company || item.company_name || 'Internship';
      entries.push({
        id: item.id,
        category: 'internships',
        categoryLabel: 'Internship',
        categoryVariant: 'green',
        title: company,
        subtitle: item.role,
        metaText: item.duration_months ? `${item.duration_months} month tenure` : null,
        links: [],
        isEvaluated: true,
        verificationStatus: item.verification_status,
        scoreAwarded: item.score_awarded,
        ...getAiEvalFields(item),
        rawItem: item,
        createdAt: item.created_at,
        priority: STATUS_PRIORITY[item.verification_status || 'PENDING'] ?? 3,
      });
    }

    for (const item of profile.certifications || []) {
      entries.push({
        id: item.id,
        category: 'certifications',
        categoryLabel: 'Certification',
        categoryVariant: 'sky',
        title: item.title,
        subtitle: item.issuer,
        metaText: item.issue_date ? `Issued ${item.issue_date}` : null,
        links: item.credential_url
          ? [{ label: 'Verify', href: item.credential_url }]
          : [],
        isEvaluated: true,
        verificationStatus: item.verification_status,
        scoreAwarded: item.score_awarded,
        ...getAiEvalFields(item),
        rawItem: item,
        createdAt: item.created_at,
        priority: STATUS_PRIORITY[item.verification_status || 'PENDING'] ?? 3,
      });
    }

    for (const item of profile.hackathons || []) {
      const name = item.name || item.event_name || 'Hackathon';
      entries.push({
        id: item.id,
        category: 'hackathons',
        categoryLabel: 'Hackathon',
        categoryVariant: 'orange',
        title: name,
        subtitle: item.organizer
          ? `Organized by ${item.organizer}`
          : item.project_title || null,
        detailBadge: item.position || null,
        links: item.project_url
          ? [{ label: 'View Project', href: item.project_url }]
          : [],
        isEvaluated: true,
        verificationStatus: item.verification_status,
        scoreAwarded: item.score_awarded,
        ...getAiEvalFields(item),
        rawItem: item,
        createdAt: item.created_at,
        priority: STATUS_PRIORITY[item.verification_status || 'PENDING'] ?? 3,
      });
    }

    for (const item of profile.publications || []) {
      const doi = item.doi_url || item.doi_or_url;
      entries.push({
        id: item.id,
        category: 'publications',
        categoryLabel: 'Publication',
        categoryVariant: 'pink',
        title: item.title,
        subtitle: item.journal_or_conference,
        metaText:
          item.year || item.publication_date
            ? `Published ${item.year || item.publication_date}`
            : null,
        links: doi ? [{ label: 'DOI / Paper', href: doi }] : [],
        isEvaluated: true,
        verificationStatus: item.verification_status,
        scoreAwarded: item.score_awarded,
        ...getAiEvalFields(item),
        rawItem: item,
        createdAt: item.created_at,
        priority: STATUS_PRIORITY[item.verification_status || 'PENDING'] ?? 3,
      });
    }

    for (const item of profile.mooc_courses || []) {
      entries.push({
        id: item.id,
        category: 'mooc-courses',
        categoryLabel: 'MOOC',
        categoryVariant: 'purple',
        title: item.course_name,
        subtitle: item.platform,
        metaText: item.completion_date ? `Completed ${item.completion_date}` : null,
        links: item.certificate_url
          ? [{ label: 'Certificate', href: item.certificate_url }]
          : [],
        isEvaluated: false,
        hasCrawlError: false,
        rawItem: null,
        createdAt: item.created_at,
        priority: 6,
      });
    }

    for (const item of profile.workshops || []) {
      const rawItem = item as unknown as {
        name?: string;
        title?: string;
        role?: string;
        organizer?: string;
        date?: string;
        attended_date?: string;
        certificate_url?: string | null;
      };
      entries.push({
        id: item.id,
        category: 'workshops',
        categoryLabel: 'Workshop',
        categoryVariant: 'brown',
        title: rawItem.name || rawItem.title || 'Workshop',
        subtitle: rawItem.role || rawItem.organizer || null,
        metaText:
          rawItem.date || rawItem.attended_date
            ? `Attended ${rawItem.date || rawItem.attended_date}`
            : null,
        links: rawItem.certificate_url
          ? [{ label: 'Proof', href: rawItem.certificate_url }]
          : [],
        isEvaluated: false,
        hasCrawlError: false,
        rawItem: null,
        createdAt: item.created_at,
        priority: 6,
      });
    }

    for (const item of profile.leadership_roles || []) {
      const rawItem = item as unknown as {
        club_or_org?: string;
        organization?: string;
        role?: string;
        position?: string;
        start_date?: string;
        end_date?: string | null;
      };
      entries.push({
        id: item.id,
        category: 'leadership',
        categoryLabel: 'Leadership',
        categoryVariant: 'indigo',
        title: rawItem.club_or_org || rawItem.organization || 'Organization',
        subtitle: rawItem.role || rawItem.position || null,
        metaText: rawItem.start_date
          ? `${rawItem.start_date} – ${rawItem.end_date || 'Present'}`
          : null,
        links: [],
        isEvaluated: false,
        hasCrawlError: false,
        rawItem: null,
        createdAt: item.created_at,
        priority: 6,
      });
    }

    entries.sort((a, b) => {
      if (a.priority !== b.priority) return a.priority - b.priority;
      return new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime();
    });

    return entries;
  };

  const totalEntries = facets.reduce((sum, f) => sum + f.count, 0);
  const allEntries = buildAllEntries();
  const visibleEntries =
    activeFacet === 'all'
      ? allEntries
      : allEntries.filter((entry) => entry.category === activeFacet);

  const activeFacetInfo =
    activeFacet === 'all' ? null : facets.find((f) => f.key === activeFacet) || null;
  const currentSelectedAchievement = resolveSelectedAchievement();

  return (
    <section
      aria-label="Portfolio records"
      className="rounded-lg border border-hairline bg-surface p-5 sm:p-6"
    >
      {/* Unified Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-hairline">
        <div>
          <h2 className="text-base font-semibold text-ink">
            Portfolio records{' '}
            <span className="font-mono text-xs text-ink-muted font-normal ml-1">
              ({visibleEntries.length}
              {activeFacet !== 'all' ? ` of ${totalEntries}` : ''})
            </span>
          </h2>
          <p className="text-xs text-ink-muted mt-0.5">
            Action-needed and processing submissions appear first. Click any evaluated
            card to inspect its scorecard.
          </p>
        </div>

        <Button
          variant="primary"
          size="sm"
          className="shrink-0 self-start sm:self-auto"
          onClick={() => setIsAddModalOpen(true)}
        >
          <Plus className="h-4 w-4 mr-1.5" />
          <span>Add entry</span>
        </Button>
      </div>

      {/* Horizontal Category Facet Filter Strip */}
      <div
        role="group"
        aria-label="Filter portfolio by category"
        className="flex flex-wrap items-center gap-1.5 py-3.5 border-b border-hairline"
      >
        <button
          type="button"
          aria-pressed={activeFacet === 'all'}
          onClick={() => setActiveFacet('all')}
          className={`px-3 py-1 rounded-full text-xs font-medium border transition-colors duration-150 cursor-pointer ${
            activeFacet === 'all'
              ? 'border-primary bg-primary text-on-primary'
              : 'border-hairline bg-canvas-soft text-ink-secondary hover:text-ink hover:bg-[#eceae8]'
          }`}
        >
          All ({totalEntries})
        </button>

        {facets.map((facet) => {
          const Icon = facet.icon;
          const isSelected = activeFacet === facet.key;
          return (
            <button
              key={facet.key}
              type="button"
              aria-pressed={isSelected}
              onClick={() => setActiveFacet(facet.key)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border transition-colors duration-150 cursor-pointer ${
                isSelected
                  ? 'border-primary bg-primary text-on-primary'
                  : 'border-hairline bg-canvas-soft text-ink-secondary hover:text-ink hover:bg-[#eceae8]'
              }`}
            >
              <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
              <span>{facet.label}</span>
              <span
                className={`tabular-nums text-[11px] ${
                  isSelected ? 'text-on-primary/80' : 'text-ink-muted'
                }`}
              >
                {facet.count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Polymorphic Portfolio Cards */}
      {visibleEntries.length === 0 ? (
        <div className="text-center py-10 px-4 mt-4 rounded-lg border border-dashed border-hairline bg-canvas-soft/60">
          <p className="text-sm font-medium text-ink">
            {activeFacetInfo
              ? `No ${activeFacetInfo.label.toLowerCase()} added yet.`
              : 'Your portfolio has no records yet.'}
          </p>
          <p className="mt-1 text-xs text-ink-muted">
            Add verified projects, internships, certifications, or milestones to build
            your StudentRank score.
          </p>
          <Button
            variant="primary"
            size="sm"
            className="mt-4"
            onClick={() => setIsAddModalOpen(true)}
          >
            <Plus className="h-4 w-4 mr-1.5" />
            <span>
              {activeFacetInfo ? `Add ${activeFacetInfo.singularLabel}` : 'Add record'}
            </span>
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 mt-4">
          {visibleEntries.map((entry) => (
            <div
              key={`${entry.category}-${entry.id}`}
              onClick={() => {
                if (entry.isEvaluated) {
                  openScorecard(entry.id, entry.category);
                }
              }}
              className={`p-4 rounded-lg border border-hairline bg-surface flex flex-col justify-between transition-all ${
                entry.isEvaluated
                  ? 'hover:shadow-level-1 hover:border-hairline-strong cursor-pointer group'
                  : ''
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5 min-w-0">
                    <Badge variant={entry.categoryVariant}>{entry.categoryLabel}</Badge>
                    {entry.isEvaluated && (
                      <AchievementStatusChip
                        status={entry.verificationStatus}
                        scoreAwarded={entry.scoreAwarded}
                        liveStage={liveStages[entry.id]}
                        hasCrawlError={entry.hasCrawlError}
                        aiStatus={entry.aiStatus}
                        onClick={() => openScorecard(entry.id, entry.category)}
                      />
                    )}
                    {entry.detailBadge && (
                      <Badge variant="orange" className="text-[10px]">
                        {entry.detailBadge}
                      </Badge>
                    )}
                  </div>

                  <Button
                    variant="ghost"
                    size="sm"
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete(entry.category, entry.id);
                    }}
                    isLoading={deletingId === entry.id}
                    title="Delete record"
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>

                <h3
                  className={`font-semibold text-sm text-ink mt-2 ${
                    entry.isEvaluated
                      ? 'group-hover:text-primary transition-colors'
                      : ''
                  }`}
                >
                  {entry.title}
                </h3>

                {entry.subtitle && (
                  <p className="text-xs text-ink-muted mt-1 line-clamp-2">
                    {entry.subtitle}
                  </p>
                )}

                {entry.techText && (
                  <p className="text-xs text-ink-secondary font-mono bg-canvas-soft px-2 py-1 rounded-xs mt-2.5 truncate">
                    {entry.techText}
                  </p>
                )}
              </div>

              {(entry.isEvaluated || entry.metaText || entry.links.length > 0) && (
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted border-t border-hairline pt-2.5">
                  <div className="flex items-center gap-3">
                    {entry.isEvaluated && (
                      <span className="text-[11px] text-primary flex items-center font-medium group-hover:underline">
                        <Sparkles className="h-3 w-3 mr-1" />
                        Scorecard
                      </span>
                    )}
                    {entry.metaText && <span>{entry.metaText}</span>}
                  </div>

                  {entry.links.length > 0 && (
                    <div className="flex items-center gap-3">
                      {entry.links.map((link) => (
                        <a
                          key={link.label}
                          href={link.href}
                          target="_blank"
                          rel="noopener noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="text-primary hover:underline font-medium inline-flex items-center gap-1"
                        >
                          <span>{link.label}</span>
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Add Modal */}
      <AddAchievementModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        category={activeFacet === 'all' ? 'projects' : activeFacet}
        allowCategorySelect={activeFacet === 'all'}
        existingProjectUrls={(profile.projects || [])
          .map((p) => p.github_url || p.repo_url || '')
          .filter(Boolean)}
        onAdded={onRefresh}
      />

      {/* Transparent Scorecard Modal */}
      <ScorecardModal
        isOpen={isScorecardOpen}
        onClose={() => {
          setIsScorecardOpen(false);
          setSelectedTarget(null);
        }}
        achievement={currentSelectedAchievement}
        category={selectedTarget?.category || 'projects'}
        liveStage={selectedTarget ? liveStages[selectedTarget.id] : undefined}
        onClarificationSent={onRefresh}
      />
    </section>
  );
};
