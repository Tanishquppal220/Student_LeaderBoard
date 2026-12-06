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
  Calendar,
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

interface TabConfig {
  key: AchievementCategory;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  variant: StickerVariant;
  count: number;
}

type EvaluatedAchievement =
  Project | Certification | Hackathon | Internship | Publication;

const AchievementStatusChip: React.FC<{
  status?: VerificationStatus;
  scoreAwarded?: number | null;
  liveStage?: EvaluationStageInfo;
  hasCrawlError?: boolean;
  onClick?: () => void;
}> = ({ status = 'PENDING', scoreAwarded, liveStage, hasCrawlError, onClick }) => {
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
          <span className="truncate max-w-[220px]">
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
          <span className="truncate max-w-[220px]">{liveStage.stageLabel}</span>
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
  const [activeTab, setActiveTab] = useState<AchievementCategory>('certifications');
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  // Scorecard modal state (resolve live item from profile by id)
  const [selectedAchievementId, setSelectedAchievementId] = useState<string | null>(
    null
  );
  const [isScorecardOpen, setIsScorecardOpen] = useState(false);
  const [liveStages, setLiveStages] = useState<Record<string, EvaluationStageInfo>>({});

  // Real-time WebSocket connection to stream review stages & refresh achievements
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

  const tabs: TabConfig[] = [
    {
      key: 'certifications',
      label: 'Certifications',
      icon: Award,
      variant: 'sky',
      count: profile.certifications?.length || 0,
    },
    {
      key: 'mooc-courses',
      label: 'MOOCs',
      icon: BookOpen,
      variant: 'purple',
      count: profile.mooc_courses?.length || 0,
    },
    {
      key: 'hackathons',
      label: 'Hackathons',
      icon: Trophy,
      variant: 'orange',
      count: profile.hackathons?.length || 0,
    },
    {
      key: 'projects',
      label: 'Projects',
      icon: Code2,
      variant: 'teal',
      count: profile.projects?.length || 0,
    },
    {
      key: 'publications',
      label: 'Publications',
      icon: FileText,
      variant: 'pink',
      count: profile.publications?.length || 0,
    },
    {
      key: 'internships',
      label: 'Internships',
      icon: Briefcase,
      variant: 'green',
      count: profile.internships?.length || 0,
    },
    {
      key: 'workshops',
      label: 'Workshops',
      icon: Wrench,
      variant: 'brown',
      count: profile.workshops?.length || 0,
    },
    {
      key: 'leadership',
      label: 'Leadership',
      icon: Users,
      variant: 'indigo',
      count: profile.leadership_roles?.length || 0,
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

  const openScorecard = (item: EvaluatedAchievement) => {
    setSelectedAchievementId(item.id);
    setIsScorecardOpen(true);
  };

  const resolveSelectedAchievement = (): EvaluatedAchievement | null => {
    if (!selectedAchievementId) return null;
    const listMap: Partial<Record<AchievementCategory, EvaluatedAchievement[]>> = {
      certifications: profile.certifications,
      hackathons: profile.hackathons,
      projects: profile.projects,
      publications: profile.publications,
      internships: profile.internships,
    };
    const items = listMap[activeTab] || [];
    return items.find((it) => it.id === selectedAchievementId) || null;
  };

  const currentSelectedAchievement = resolveSelectedAchievement();

  const renderActiveList = () => {
    switch (activeTab) {
      case 'certifications':
        if (!profile.certifications?.length)
          return renderEmptyState('No certifications added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.certifications.map((item) => (
              <div
                key={item.id}
                onClick={() => openScorecard(item)}
                className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 hover:border-hairline-strong transition-all cursor-pointer group"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink group-hover:text-primary transition-colors">
                      {item.title}
                    </h4>
                    <p className="text-xs text-ink-muted mt-0.5">{item.issuer}</p>
                    <div className="mt-2">
                      <AchievementStatusChip
                        status={item.verification_status}
                        scoreAwarded={item.score_awarded}
                        liveStage={liveStages[item.id]}
                        onClick={() => openScorecard(item)}
                      />
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete('certifications', item.id);
                    }}
                    isLoading={deletingId === item.id}
                    title="Delete record"
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2.5">
                  <span className="flex items-center space-x-1">
                    <Calendar className="h-3.5 w-3.5" />
                    <span>Issued: {item.issue_date}</span>
                  </span>
                  <div className="flex items-center space-x-3">
                    <span className="text-[11px] text-primary flex items-center font-medium group-hover:underline">
                      <Sparkles className="h-3 w-3 mr-1" />
                      Scorecard
                    </span>
                    {item.credential_url && (
                      <a
                        href={item.credential_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="flex items-center space-x-1 text-ink-muted hover:text-ink font-medium"
                      >
                        <span>Verify</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        );

      case 'mooc-courses':
        if (!profile.mooc_courses?.length)
          return renderEmptyState('No MOOC courses added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.mooc_courses.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 transition-all"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">
                      {item.course_name}
                    </h4>
                    <Badge variant="purple" className="mt-1">
                      {item.platform}
                    </Badge>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    type="button"
                    onClick={() => handleDelete('mooc-courses', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2.5">
                  <span>Completed: {item.completion_date}</span>
                  {item.certificate_url && (
                    <a
                      href={item.certificate_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center space-x-1 text-primary hover:underline font-medium"
                    >
                      <span>Certificate</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        );

      case 'hackathons':
        if (!profile.hackathons?.length)
          return renderEmptyState('No hackathons added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.hackathons.map((item) => {
              const name = item.name || item.event_name;
              return (
                <div
                  key={item.id}
                  onClick={() => openScorecard(item)}
                  className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 hover:border-hairline-strong transition-all cursor-pointer group"
                >
                  <div className="flex items-start justify-between">
                    <div>
                      <h4 className="font-semibold text-sm text-ink group-hover:text-primary transition-colors">
                        {name}
                      </h4>
                      <p className="text-xs text-ink-secondary mt-0.5">
                        {item.organizer
                          ? `Organized by: ${item.organizer}`
                          : `Project: ${item.project_title || ''}`}
                      </p>
                      <div className="flex items-center space-x-2 mt-2">
                        <AchievementStatusChip
                          status={item.verification_status}
                          scoreAwarded={item.score_awarded}
                          liveStage={liveStages[item.id]}
                          onClick={() => openScorecard(item)}
                        />
                        {item.position && (
                          <Badge variant="orange" className="text-[10px]">
                            {item.position}
                          </Badge>
                        )}
                      </div>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete('hackathons', item.id);
                      }}
                      isLoading={deletingId === item.id}
                    >
                      <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                    </Button>
                  </div>
                  <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2.5">
                    <span className="text-[11px] text-primary flex items-center font-medium group-hover:underline">
                      <Sparkles className="h-3 w-3 mr-1" />
                      Scorecard
                    </span>
                    {item.project_url && (
                      <a
                        href={item.project_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="flex items-center space-x-1 text-primary hover:underline font-medium"
                      >
                        <span>View Project</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        );

      case 'projects':
        if (!profile.projects?.length)
          return renderEmptyState('No projects added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.projects.map((item) => {
              const techDisplay = Array.isArray(item.tech_stack)
                ? item.tech_stack.join(', ')
                : item.tech_stack;
              const repo = item.github_url || item.repo_url;
              const live = item.live_url || item.demo_url;

              return (
                <div
                  key={item.id}
                  onClick={() => openScorecard(item)}
                  className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 hover:border-hairline-strong transition-all cursor-pointer group"
                >
                  <div className="flex items-start justify-between">
                    <div>
                      <h4 className="font-semibold text-sm text-ink group-hover:text-primary transition-colors">
                        {item.title}
                      </h4>
                      {item.description && (
                        <p className="text-xs text-ink-muted mt-1 line-clamp-2">
                          {item.description}
                        </p>
                      )}
                      <div className="mt-2">
                        <AchievementStatusChip
                          status={item.verification_status}
                          scoreAwarded={item.score_awarded}
                          liveStage={liveStages[item.id]}
                          hasCrawlError={Boolean(
                            (item.ai_evaluation as Record<string, unknown> | null)
                              ?.crawl_error
                          )}
                          onClick={() => openScorecard(item)}
                        />
                      </div>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete('projects', item.id);
                      }}
                      isLoading={deletingId === item.id}
                    >
                      <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                    </Button>
                  </div>
                  {techDisplay && (
                    <p className="text-xs text-ink-secondary font-mono bg-canvas-soft p-1.5 rounded-xs mt-2.5 truncate">
                      {techDisplay}
                    </p>
                  )}
                  <div className="mt-3 flex items-center justify-between text-xs border-t border-hairline pt-2.5">
                    <span className="text-[11px] text-primary flex items-center font-medium group-hover:underline">
                      <Sparkles className="h-3 w-3 mr-1" />
                      Scorecard
                    </span>
                    <div className="flex items-center space-x-3">
                      {repo && (
                        <a
                          href={repo}
                          target="_blank"
                          rel="noopener noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="text-primary hover:underline font-medium flex items-center space-x-1"
                        >
                          <span>Source</span>
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      {live && (
                        <a
                          href={live}
                          target="_blank"
                          rel="noopener noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="text-primary hover:underline font-medium flex items-center space-x-1"
                        >
                          <span>Live Demo</span>
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        );

      case 'publications':
        if (!profile.publications?.length)
          return renderEmptyState('No publications added yet.');
        return (
          <div className="grid grid-cols-1 gap-3">
            {profile.publications.map((item) => {
              const doi = item.doi_url || item.doi_or_url;
              return (
                <div
                  key={item.id}
                  onClick={() => openScorecard(item)}
                  className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 hover:border-hairline-strong transition-all cursor-pointer flex items-start justify-between group"
                >
                  <div>
                    <h4 className="font-semibold text-sm text-ink group-hover:text-primary transition-colors">
                      {item.title}
                    </h4>
                    <p className="text-xs text-ink-muted mt-0.5">
                      {item.journal_or_conference} • Published:{' '}
                      {item.year || item.publication_date}
                    </p>
                    <div className="mt-2 flex items-center space-x-2">
                      <AchievementStatusChip
                        status={item.verification_status}
                        scoreAwarded={item.score_awarded}
                        liveStage={liveStages[item.id]}
                        onClick={() => openScorecard(item)}
                      />
                      <span className="text-[11px] text-primary flex items-center font-medium group-hover:underline ml-2">
                        <Sparkles className="h-3 w-3 mr-1" />
                        Scorecard
                      </span>
                    </div>
                    {doi && (
                      <a
                        href={doi}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="text-xs text-primary hover:underline font-medium flex items-center space-x-1 mt-2"
                      >
                        <span>DOI / Paper Link</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete('publications', item.id);
                    }}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
              );
            })}
          </div>
        );

      case 'internships':
        if (!profile.internships?.length)
          return renderEmptyState('No internships added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.internships.map((item) => {
              const company = item.company || item.company_name;
              return (
                <div
                  key={item.id}
                  onClick={() => openScorecard(item)}
                  className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 hover:border-hairline-strong transition-all cursor-pointer group"
                >
                  <div className="flex items-start justify-between">
                    <div>
                      <h4 className="font-semibold text-sm text-ink group-hover:text-primary transition-colors">
                        {company}
                      </h4>
                      <p className="text-xs text-ink-secondary">{item.role}</p>
                      <div className="mt-2">
                        <AchievementStatusChip
                          status={item.verification_status}
                          scoreAwarded={item.score_awarded}
                          liveStage={liveStages[item.id]}
                          onClick={() => openScorecard(item)}
                        />
                      </div>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete('internships', item.id);
                      }}
                      isLoading={deletingId === item.id}
                    >
                      <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                    </Button>
                  </div>
                  <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2">
                    <span className="text-[11px] text-primary flex items-center font-medium group-hover:underline">
                      <Sparkles className="h-3 w-3 mr-1" />
                      Scorecard
                    </span>
                    {item.duration_months && (
                      <span>{item.duration_months} month tenure</span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        );

      case 'workshops':
        if (!profile.workshops?.length)
          return renderEmptyState('No workshops added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.workshops.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">{item.title}</h4>
                    <p className="text-xs text-ink-muted">{item.organizer}</p>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    type="button"
                    onClick={() => handleDelete('workshops', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2">
                  <span>Attended: {item.attended_date}</span>
                  {item.certificate_url && (
                    <a
                      href={item.certificate_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary hover:underline flex items-center space-x-1 font-medium"
                    >
                      <span>Proof</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        );

      case 'leadership':
        if (!profile.leadership_roles?.length)
          return renderEmptyState('No leadership roles recorded yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.leadership_roles.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">
                      {item.organization}
                    </h4>
                    <Badge variant="indigo" className="mt-1">
                      {item.position}
                    </Badge>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    type="button"
                    onClick={() => handleDelete('leadership', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 text-xs text-ink-muted border-t border-hairline pt-2">
                  <span>
                    Tenure: {item.start_date} to {item.end_date || 'Present'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        );
    }
  };

  const renderEmptyState = (message: string) => (
    <div className="text-center py-12 px-4 rounded-xl border border-dashed border-hairline bg-surface">
      <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-canvas-soft text-ink-muted">
        <Plus className="h-5 w-5" />
      </div>
      <p className="mt-3 text-sm font-medium text-ink-secondary">{message}</p>
      <p className="mt-1 text-xs text-ink-muted">
        Add verified records to build your comprehensive student rank.
      </p>
      <Button
        variant="primary"
        size="md"
        className="mt-4"
        onClick={() => setIsAddModalOpen(true)}
      >
        <Plus className="h-4 w-4 mr-1.5" />
        Add Record
      </Button>
    </div>
  );

  const totalEntries = tabs.reduce((sum, t) => sum + t.count, 0);
  const activeTabInfo = tabs.find((t) => t.key === activeTab);

  const handleCategoryKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const keys = tabs.map((t) => t.key);
    const currentIndex = keys.indexOf(activeTab);
    let nextIndex = -1;

    if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {
      nextIndex = (currentIndex + 1) % keys.length;
    } else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {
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
      document.getElementById(`achievement-cat-${nextKey}`)?.focus();
    }
  };

  return (
    <div className="mt-0 flex flex-col md:flex-row gap-6 items-start">
      {/* Left Category Sidebar */}
      <aside className="w-full md:w-64 shrink-0 rounded-xl border border-hairline bg-surface p-3 shadow-level-1">
        <div className="flex items-center justify-between px-2 pb-2.5 mb-2 border-b border-hairline">
          <span className="text-[11px] font-semibold text-ink-muted uppercase tracking-eyebrow">
            Categories
          </span>
          <span className="text-[11px] font-mono text-ink-muted">
            {totalEntries} total
          </span>
        </div>

        <div
          role="tablist"
          aria-label="Achievement categories"
          onKeyDown={handleCategoryKeyDown}
          className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-1 gap-1.5"
        >
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                id={`achievement-cat-${tab.key}`}
                type="button"
                role="tab"
                aria-selected={isActive}
                tabIndex={isActive ? 0 : -1}
                onClick={() => setActiveTab(tab.key)}
                className={`w-full flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg text-xs sm:text-sm transition-all cursor-pointer text-left ${
                  isActive
                    ? 'bg-primary/10 text-primary border border-primary/25 font-semibold shadow-2xs'
                    : 'text-ink-secondary hover:text-ink hover:bg-canvas-soft border border-transparent font-medium'
                }`}
              >
                <span className="flex items-center gap-2.5 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="truncate">{tab.label}</span>
                </span>
                <Badge
                  variant={tab.variant}
                  className="px-1.5 py-0 text-[10px] shrink-0"
                >
                  {tab.count}
                </Badge>
              </button>
            );
          })}
        </div>
      </aside>

      {/* Main Category Content Area */}
      <div className="flex-1 min-w-0 w-full">
        {/* Category Header with Prominent Add Entry Button */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5 pb-4 border-b border-hairline">
          <div>
            <h3 className="text-lg font-bold tracking-heading-3 text-ink">
              {activeTabInfo?.label} Portfolio
            </h3>
            <p className="text-xs text-ink-muted mt-0.5">
              All submitted items are automatically evaluated and verified using AI
              rubrics.
            </p>
          </div>
          <Button
            variant="primary"
            size="lg"
            className="shrink-0"
            onClick={() => setIsAddModalOpen(true)}
          >
            <Plus className="h-5 w-5 mr-2" />
            Add Entry
          </Button>
        </div>

        {/* Category Entries */}
        {renderActiveList()}
      </div>

      {/* Add Modal */}
      <AddAchievementModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        category={activeTab}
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
          setSelectedAchievementId(null);
        }}
        achievement={currentSelectedAchievement}
        category={activeTab}
        liveStage={
          currentSelectedAchievement
            ? liveStages[currentSelectedAchievement.id]
            : undefined
        }
        onClarificationSent={onRefresh}
      />
    </div>
  );
};
