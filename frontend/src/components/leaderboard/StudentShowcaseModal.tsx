import React, { useEffect, useState } from 'react';
import axios from 'axios';
import {
  X,
  Award,
  CheckCircle,
  ExternalLink,
  Code2,
  BookOpen,
  Layers,
  Lock,
  Briefcase,
  Terminal,
} from 'lucide-react';
import { apiClient } from '../../api/client';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { getBranchShortLabel } from '../../constants/academics';
import type {
  BadgeDefinition,
  PublicStudentShowcase,
  StudentBadgesResponse,
} from '../../types';

interface StudentShowcaseModalProps {
  studentId: string | null;
  isOpen: boolean;
  onClose: () => void;
}

export const StudentShowcaseModal: React.FC<StudentShowcaseModalProps> = ({
  studentId,
  isOpen,
  onClose,
}) => {
  const [showcase, setShowcase] = useState<PublicStudentShowcase | null>(null);
  const [studentBadges, setStudentBadges] = useState<BadgeDefinition[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen || !studentId) {
      setShowcase(null);
      setStudentBadges([]);
      setErrorMsg(null);
      return;
    }

    const fetchShowcase = async () => {
      try {
        setIsLoading(true);
        setErrorMsg(null);
        const [res, badgesRes] = await Promise.all([
          apiClient.get<PublicStudentShowcase>(
            `/leaderboard/students/${studentId}/public`
          ),
          apiClient
            .get<StudentBadgesResponse>(`/badges/students/${studentId}`)
            .catch(() => null),
        ]);
        setShowcase(res.data);
        if (badgesRes) {
          setStudentBadges(badgesRes.data.earned_badges);
        }
      } catch (err: unknown) {
        if (axios.isAxiosError(err)) {
          if (err.response?.status === 401) {
            setErrorMsg('Sign in to view full verified student portfolios.');
          } else {
            setErrorMsg(
              (err.response?.data?.detail as string) ||
                'Failed to load student portfolio.'
            );
          }
        } else {
          setErrorMsg('An unexpected error occurred.');
        }
      } finally {
        setIsLoading(false);
      }
    };

    fetchShowcase();
  }, [isOpen, studentId]);

  if (!isOpen) return null;

  const initials =
    showcase?.name
      .split(' ')
      .filter(Boolean)
      .map((n) => n[0])
      .join('')
      .slice(0, 2)
      .toUpperCase() || '?';

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/35"
      role="dialog"
      aria-modal="true"
      aria-labelledby="student-showcase-title"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-3xl max-h-[90vh] overflow-y-auto rounded-xl border border-hairline bg-surface p-6 sm:p-8 shadow-level-2"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Close student portfolio"
          className="absolute top-5 right-5 p-1.5 rounded-md text-ink-muted hover:text-ink hover:bg-canvas-soft transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary cursor-pointer"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>

        {isLoading ? (
          <div className="flex flex-col items-center justify-center py-16 text-ink-muted">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-primary border-t-transparent mb-3" />
            <span className="text-sm font-medium">Loading verified portfolio...</span>
          </div>
        ) : errorMsg ? (
          <div className="py-12 text-center max-w-sm mx-auto">
            <div className="w-11 h-11 rounded-md bg-canvas-soft text-ink-secondary border border-hairline mx-auto flex items-center justify-center mb-3">
              <Lock className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3
              id="student-showcase-title"
              className="font-semibold text-ink text-base"
            >
              Sign in required
            </h3>
            <p className="text-[13px] text-ink-muted mt-1 leading-relaxed">
              {errorMsg}
            </p>
            <div className="mt-5">
              <Button variant="utility" size="sm" onClick={onClose}>
                Close
              </Button>
            </div>
          </div>
        ) : showcase ? (
          <div className="space-y-6">
            {/* Header info */}
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-5 border-b border-hairline pr-8">
              <div className="flex items-center gap-4 min-w-0">
                <div className="w-14 h-14 rounded-full bg-canvas-soft border border-hairline text-ink flex items-center justify-center font-semibold text-lg shrink-0">
                  {initials}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h2
                      id="student-showcase-title"
                      className="text-xl font-bold tracking-heading-2 text-ink"
                    >
                      {showcase.name}
                    </h2>
                    <Badge variant="green">
                      <CheckCircle className="h-3 w-3 mr-1 inline" aria-hidden="true" />
                      Verified
                    </Badge>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 mt-1.5 text-[13px] text-ink-muted">
                    <span className="tabular-nums text-ink-secondary font-medium">
                      {showcase.registration_number}
                    </span>
                    <span aria-hidden="true">·</span>
                    <Badge variant="sky">{showcase.program}</Badge>
                    <Badge variant="default" className="max-w-full">
                      {getBranchShortLabel(showcase.branch)}
                    </Badge>
                    <Badge variant="purple" className="tabular-nums">
                      Batch {showcase.batch}
                    </Badge>
                    <span className="tabular-nums text-ink-secondary font-medium">
                      CGPA {showcase.cgpa.toFixed(2)}
                    </span>
                  </div>
                </div>
              </div>

              {/* Overall Score & Rank */}
              <div className="sm:text-right shrink-0">
                <span className="text-xs font-medium text-ink-muted block">
                  Composite score
                </span>
                <span className="text-2xl font-bold text-primary tabular-nums">
                  {showcase.composite_score.toFixed(1)}
                  <span className="text-xs font-normal text-ink-muted ml-1">pts</span>
                </span>
                {showcase.overall_rank && (
                  <span className="block text-xs font-medium text-[#0f7a26] mt-0.5 tabular-nums">
                    Rank #{showcase.overall_rank} overall
                  </span>
                )}
              </div>
            </div>

            {/* Badges Highlights */}
            {studentBadges.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {studentBadges.map((b) => (
                  <span
                    key={b.id}
                    title={b.description}
                    className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-sm bg-canvas-soft border border-hairline text-ink-secondary"
                  >
                    <Award className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                    <span className="text-ink font-semibold">{b.name}</span>
                    <span className="text-xs text-ink-muted capitalize">
                      ({b.tier})
                    </span>
                  </span>
                ))}
              </div>
            ) : showcase.top_badges.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {showcase.top_badges.map((b) => (
                  <span
                    key={b}
                    className="text-xs font-medium px-2.5 py-1 rounded-sm bg-canvas-soft border border-hairline text-ink-secondary"
                  >
                    {b}
                  </span>
                ))}
              </div>
            ) : null}

            {/* Connected Platforms Strip */}
            {(showcase.github_username || showcase.leetcode_username) && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {showcase.github_username && (
                  <div className="p-4 rounded-lg border border-hairline bg-canvas-soft/60">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Code2
                          className="h-4 w-4 text-ink-secondary"
                          aria-hidden="true"
                        />
                        <span className="font-semibold text-[13px] text-ink">
                          GitHub
                        </span>
                      </div>
                      <a
                        href={`https://github.com/${showcase.github_username}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[13px] text-primary-active hover:underline inline-flex items-center gap-1"
                      >
                        @{showcase.github_username}
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    </div>
                    <span className="text-sm font-semibold text-ink mt-2 block tabular-nums">
                      {showcase.github_score.toFixed(1)} pts
                    </span>
                  </div>
                )}

                {showcase.leetcode_username && (
                  <div className="p-4 rounded-lg border border-hairline bg-canvas-soft/60">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Terminal
                          className="h-4 w-4 text-[#9e3a00]"
                          aria-hidden="true"
                        />
                        <span className="font-semibold text-[13px] text-ink">
                          LeetCode
                        </span>
                      </div>
                      <a
                        href={`https://leetcode.com/${showcase.leetcode_username}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[13px] text-primary-active hover:underline inline-flex items-center gap-1"
                      >
                        @{showcase.leetcode_username}
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    </div>
                    <span className="text-sm font-semibold text-ink mt-2 block tabular-nums">
                      {showcase.leetcode_score.toFixed(1)} pts
                    </span>
                  </div>
                )}
              </div>
            )}

            {/* Verified Achievements Lists */}
            <div className="space-y-4">
              <h4 className="text-sm font-semibold text-ink">
                Verified portfolio records
              </h4>

              {/* Projects */}
              {showcase.projects.length > 0 && (
                <div className="rounded-lg border border-hairline bg-surface p-4">
                  <h5 className="font-semibold text-[13px] text-ink flex items-center gap-1.5 mb-2.5">
                    <Layers className="h-4 w-4 text-primary" aria-hidden="true" />
                    <span className="tabular-nums">
                      Technical projects ({showcase.projects.length})
                    </span>
                  </h5>
                  <div className="space-y-2">
                    {showcase.projects.map((p) => {
                      const repoHref = p.repo_url || p.github_url;
                      const demoHref = p.demo_url || p.live_url;
                      return (
                        <div
                          key={p.id}
                          className="p-3 rounded-md bg-canvas-soft/60 border border-hairline text-[13px]"
                        >
                          <div className="flex items-center justify-between gap-2 flex-wrap">
                            <span className="font-semibold text-ink">{p.title}</span>
                            <div className="flex items-center gap-3 text-xs">
                              {repoHref && (
                                <a
                                  href={repoHref}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-primary-active hover:underline inline-flex items-center gap-1"
                                >
                                  Repo
                                  <ExternalLink
                                    className="h-3 w-3"
                                    aria-hidden="true"
                                  />
                                </a>
                              )}
                              {demoHref && (
                                <a
                                  href={demoHref}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-[#0f7a26] hover:underline inline-flex items-center gap-1"
                                >
                                  Demo
                                  <ExternalLink
                                    className="h-3 w-3"
                                    aria-hidden="true"
                                  />
                                </a>
                              )}
                            </div>
                          </div>
                          {p.description && (
                            <p className="text-[13px] text-ink-muted mt-1 leading-relaxed">
                              {p.description}
                            </p>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Internships */}
              {showcase.internships && showcase.internships.length > 0 && (
                <div className="rounded-lg border border-hairline bg-surface p-4">
                  <h5 className="font-semibold text-[13px] text-ink flex items-center gap-1.5 mb-2.5">
                    <Briefcase className="h-4 w-4 text-primary" aria-hidden="true" />
                    <span className="tabular-nums">
                      Internships ({showcase.internships.length})
                    </span>
                  </h5>
                  <div className="space-y-2">
                    {showcase.internships.map((intern) => (
                      <div
                        key={intern.id}
                        className="flex items-center justify-between gap-2 p-2.5 rounded-md bg-canvas-soft/60 border border-hairline text-[13px]"
                      >
                        <div>
                          <span className="font-semibold text-ink">{intern.role}</span>
                          <span className="text-ink-muted ml-1.5">
                            at {intern.company || intern.company_name}
                          </span>
                        </div>
                        {intern.duration_months ? (
                          <span className="text-xs text-ink-secondary tabular-nums">
                            {intern.duration_months} mo
                          </span>
                        ) : null}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Hackathons */}
              {showcase.hackathons.length > 0 && (
                <div className="rounded-lg border border-hairline bg-surface p-4">
                  <h5 className="font-semibold text-[13px] text-ink flex items-center gap-1.5 mb-2.5">
                    <Award className="h-4 w-4 text-[#9e3a00]" aria-hidden="true" />
                    <span className="tabular-nums">
                      Hackathons ({showcase.hackathons.length})
                    </span>
                  </h5>
                  <div className="space-y-2">
                    {showcase.hackathons.map((h) => (
                      <div
                        key={h.id}
                        className="flex items-center justify-between gap-2 p-2.5 rounded-md bg-canvas-soft/60 border border-hairline text-[13px]"
                      >
                        <span className="font-medium text-ink">
                          {h.event_name || h.name}
                        </span>
                        <Badge variant="orange">{h.position || 'Podium'}</Badge>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Certifications */}
              {showcase.certifications.length > 0 && (
                <div className="rounded-lg border border-hairline bg-surface p-4">
                  <h5 className="font-semibold text-[13px] text-ink flex items-center gap-1.5 mb-2.5">
                    <CheckCircle
                      className="h-4 w-4 text-[#0f7a26]"
                      aria-hidden="true"
                    />
                    <span className="tabular-nums">
                      Certifications ({showcase.certifications.length})
                    </span>
                  </h5>
                  <div className="space-y-2">
                    {showcase.certifications.map((c) => (
                      <div
                        key={c.id}
                        className="flex items-center justify-between gap-2 p-2.5 rounded-md bg-canvas-soft/60 border border-hairline text-[13px]"
                      >
                        <div>
                          <span className="font-medium text-ink block">{c.title}</span>
                          <span className="text-xs text-ink-muted">
                            Issued by {c.issuer}
                          </span>
                        </div>
                        {c.credential_url && (
                          <a
                            href={c.credential_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-primary-active hover:underline text-xs inline-flex items-center gap-1 shrink-0"
                          >
                            Verify
                            <ExternalLink className="h-3 w-3" aria-hidden="true" />
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Publications */}
              {showcase.publications.length > 0 && (
                <div className="rounded-lg border border-hairline bg-surface p-4">
                  <h5 className="font-semibold text-[13px] text-ink flex items-center gap-1.5 mb-2.5">
                    <BookOpen className="h-4 w-4 text-[#4a157d]" aria-hidden="true" />
                    <span className="tabular-nums">
                      Research publications ({showcase.publications.length})
                    </span>
                  </h5>
                  <div className="space-y-2">
                    {showcase.publications.map((pub) => (
                      <div
                        key={pub.id}
                        className="p-2.5 rounded-md bg-canvas-soft/60 border border-hairline text-[13px]"
                      >
                        <span className="font-medium text-ink block">{pub.title}</span>
                        <span className="text-xs text-ink-muted">
                          {pub.journal_or_conference}
                          {pub.publication_date && ` (${pub.publication_date})`}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
};
