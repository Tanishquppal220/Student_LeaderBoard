import React, { useEffect, useState } from 'react';
import axios from 'axios';
import {
  X,
  Award,
  CheckCircle,
  ExternalLink,
  Code2,
  Trophy,
  BookOpen,
  Layers,
  Sparkles,
} from 'lucide-react';
import { apiClient } from '../../api/client';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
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
            setErrorMsg('Please sign in to view student achievement showcases.');
          } else {
            setErrorMsg(
              (err.response?.data?.detail as string) ||
                'Failed to load student showcase.'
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/40 backdrop-blur-xs animate-in fade-in">
      <div className="relative w-full max-w-3xl max-h-[90vh] overflow-y-auto rounded-2xl border border-hairline bg-surface p-6 sm:p-8 shadow-level-3">
        {/* Close Button */}
        <button
          onClick={onClose}
          className="absolute top-5 right-5 p-1 rounded-lg text-ink-muted hover:text-ink hover:bg-canvas-soft transition-colors"
        >
          <X className="h-5 w-5" />
        </button>

        {isLoading ? (
          <div className="flex flex-col items-center justify-center py-20 text-ink-muted">
            <div className="h-7 w-7 animate-spin rounded-full border-2 border-primary border-t-transparent mb-3"></div>
            <span className="text-sm font-medium">Loading verified showcase...</span>
          </div>
        ) : errorMsg ? (
          <div className="py-16 text-center">
            <div className="w-12 h-12 rounded-full bg-sticker-orange/10 text-sticker-orange border border-sticker-orange/20 mx-auto flex items-center justify-center mb-3">
              <Sparkles className="h-6 w-6" />
            </div>
            <h3 className="font-bold text-ink text-lg">Protected Profile Showcase</h3>
            <p className="text-xs text-ink-muted mt-1 max-w-sm mx-auto">{errorMsg}</p>
            <Button variant="primary" size="sm" onClick={onClose} className="mt-4">
              Close
            </Button>
          </div>
        ) : showcase ? (
          <div className="space-y-6">
            {/* Header info */}
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-6 border-b border-hairline">
              <div className="flex items-center space-x-4">
                <div className="w-16 h-16 rounded-full bg-primary/10 border-2 border-primary/30 text-primary flex items-center justify-center font-bold text-xl shrink-0">
                  {showcase.name
                    .split(' ')
                    .map((n) => n[0])
                    .join('')
                    .slice(0, 2)
                    .toUpperCase()}
                </div>
                <div>
                  <div className="flex items-center space-x-2">
                    <h2 className="text-xl font-bold tracking-heading-2 text-ink">
                      {showcase.name}
                    </h2>
                    <Badge variant="green">
                      <CheckCircle className="h-3 w-3 mr-1 inline" />
                      Verified
                    </Badge>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 mt-1 text-xs text-ink-muted">
                    <span>
                      Reg No:{' '}
                      <span className="font-mono text-ink font-semibold">
                        {showcase.registration_number}
                      </span>
                    </span>
                    <span>•</span>
                    <Badge variant="sky">{showcase.program}</Badge>
                    <Badge variant="default">{showcase.branch}</Badge>
                    <Badge variant="purple">Batch {showcase.batch}</Badge>
                  </div>
                </div>
              </div>

              {/* Overall Score & Rank */}
              <div className="text-right shrink-0">
                <span className="text-[10px] uppercase font-semibold text-ink-muted tracking-eyebrow block">
                  Composite Score
                </span>
                <span className="font-mono text-2xl font-black text-primary">
                  {showcase.composite_score.toFixed(1)}
                  <span className="text-xs font-normal text-ink-muted ml-0.5">pts</span>
                </span>
                {showcase.overall_rank && (
                  <span className="block text-xs font-semibold text-sticker-green mt-0.5">
                    College Rank #{showcase.overall_rank}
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
                    className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full bg-surface border border-primary/20 text-ink shadow-2xs"
                  >
                    <Award className="h-3.5 w-3.5 text-amber-500" />
                    <span>{b.name}</span>
                    <span className="text-[9px] uppercase font-bold text-ink-muted px-1.5 py-0.5 rounded-full bg-canvas-soft border border-hairline">
                      {b.tier}
                    </span>
                  </span>
                ))}
              </div>
            ) : showcase.top_badges.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {showcase.top_badges.map((b) => (
                  <span
                    key={b}
                    className="text-xs font-semibold px-2.5 py-1 rounded-full bg-canvas-soft border border-hairline text-ink-secondary"
                  >
                    🏆 {b}
                  </span>
                ))}
              </div>
            ) : null}

            {/* Connected Platforms Strip */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {showcase.github_username && (
                <div className="p-4 rounded-xl border border-hairline bg-canvas-soft/40">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <Code2 className="h-4 w-4 text-ink" />
                      <span className="font-bold text-xs text-ink">GitHub Profile</span>
                    </div>
                    <a
                      href={`https://github.com/${showcase.github_username}`}
                      target="_blank"
                      rel="noreferrer"
                      className="text-xs font-mono text-primary hover:underline inline-flex items-center gap-0.5"
                    >
                      @{showcase.github_username}
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                  <span className="font-mono text-sm font-bold text-ink mt-2 block">
                    {showcase.github_score.toFixed(1)} pts
                  </span>
                </div>
              )}

              {showcase.leetcode_username && (
                <div className="p-4 rounded-xl border border-hairline bg-canvas-soft/40">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <Sparkles className="h-4 w-4 text-sticker-orange" />
                      <span className="font-bold text-xs text-ink">
                        LeetCode Handle
                      </span>
                    </div>
                    <a
                      href={`https://leetcode.com/${showcase.leetcode_username}`}
                      target="_blank"
                      rel="noreferrer"
                      className="text-xs font-mono text-sticker-orange hover:underline inline-flex items-center gap-0.5"
                    >
                      @{showcase.leetcode_username}
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                  <span className="font-mono text-sm font-bold text-ink mt-2 block">
                    {showcase.leetcode_score.toFixed(1)} pts
                  </span>
                </div>
              )}
            </div>

            {/* Verified Achievements Lists */}
            <div className="space-y-4">
              <h4 className="text-xs font-bold uppercase tracking-eyebrow text-ink-muted">
                Verified Portfolio Records
              </h4>

              {/* Projects */}
              {showcase.projects.length > 0 && (
                <div className="rounded-xl border border-hairline bg-surface p-4">
                  <h5 className="font-bold text-xs text-ink flex items-center gap-1.5 mb-2">
                    <Layers className="h-4 w-4 text-primary" /> Technical Projects (
                    {showcase.projects.length})
                  </h5>
                  <div className="space-y-2">
                    {showcase.projects.map((p) => (
                      <div
                        key={p.id}
                        className="p-2.5 rounded-lg bg-canvas-soft/50 border border-hairline text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-ink">{p.title}</span>
                          <div className="flex items-center space-x-2">
                            {p.repo_url && (
                              <a
                                href={p.repo_url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-primary hover:underline inline-flex items-center gap-0.5"
                              >
                                Repo <ExternalLink className="h-2.5 w-2.5" />
                              </a>
                            )}
                            {p.demo_url && (
                              <a
                                href={p.demo_url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-sticker-green hover:underline inline-flex items-center gap-0.5"
                              >
                                Live Demo <ExternalLink className="h-2.5 w-2.5" />
                              </a>
                            )}
                          </div>
                        </div>
                        <p className="text-[11px] text-ink-muted mt-1">
                          {p.description}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Hackathons */}
              {showcase.hackathons.length > 0 && (
                <div className="rounded-xl border border-hairline bg-surface p-4">
                  <h5 className="font-bold text-xs text-ink flex items-center gap-1.5 mb-2">
                    <Trophy className="h-4 w-4 text-sticker-orange" /> Hackathon Podiums
                    ({showcase.hackathons.length})
                  </h5>
                  <div className="space-y-1.5">
                    {showcase.hackathons.map((h) => (
                      <div
                        key={h.id}
                        className="flex items-center justify-between p-2 rounded-lg bg-canvas-soft/50 border border-hairline text-xs"
                      >
                        <span className="font-medium text-ink">{h.event_name}</span>
                        <Badge variant="orange">{h.position || 'Podium'}</Badge>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Certifications */}
              {showcase.certifications.length > 0 && (
                <div className="rounded-xl border border-hairline bg-surface p-4">
                  <h5 className="font-bold text-xs text-ink flex items-center gap-1.5 mb-2">
                    <Award className="h-4 w-4 text-sticker-green" /> Certifications (
                    {showcase.certifications.length})
                  </h5>
                  <div className="space-y-1.5">
                    {showcase.certifications.map((c) => (
                      <div
                        key={c.id}
                        className="flex items-center justify-between p-2 rounded-lg bg-canvas-soft/50 border border-hairline text-xs"
                      >
                        <div>
                          <span className="font-medium text-ink block">{c.title}</span>
                          <span className="text-[10px] text-ink-muted">
                            Issuer: {c.issuer}
                          </span>
                        </div>
                        {c.credential_url && (
                          <a
                            href={c.credential_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-primary hover:underline text-[11px] inline-flex items-center gap-0.5"
                          >
                            Verify <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Publications & Internships */}
              {showcase.publications.length > 0 && (
                <div className="rounded-xl border border-hairline bg-surface p-4">
                  <h5 className="font-bold text-xs text-ink flex items-center gap-1.5 mb-2">
                    <BookOpen className="h-4 w-4 text-sticker-purple" /> Research
                    Publications ({showcase.publications.length})
                  </h5>
                  <div className="space-y-1.5">
                    {showcase.publications.map((pub) => (
                      <div
                        key={pub.id}
                        className="p-2 rounded-lg bg-canvas-soft/50 border border-hairline text-xs"
                      >
                        <span className="font-medium text-ink block">{pub.title}</span>
                        <span className="text-[10px] text-ink-muted">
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
