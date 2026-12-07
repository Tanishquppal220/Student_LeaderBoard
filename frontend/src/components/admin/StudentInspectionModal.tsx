import React, { useEffect, useState } from 'react';
import {
  X,
  CheckCircle,
  Clock,
  ExternalLink,
  Shield,
  ShieldCheck,
  Link2,
  QrCode,
} from 'lucide-react';
import { API_BASE_URL, apiClient } from '../../api/client';
import type {
  DocumentForensicsMetadata,
  ExtractedMetadata,
  StudentProfile,
  Workshop,
  LeadershipRole,
} from '../../types';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';

const ENTRY_TYPE_LABELS: Record<string, string> = {
  internship: 'Internship',
  job_offer: 'Job Offer / PPO',
};

const PROOF_STAGE_LABELS: Record<string, string> = {
  offer_letter: 'Offer Letter',
  joining_proof: 'Joining Proof',
  completion_certificate: 'Completion Certificate',
  experience_letter: 'Experience Letter',
  payslip: 'Payslip',
};

function isSafeHttpUrl(value: string): boolean {
  return /^https?:\/\//i.test(value.trim());
}

function formatForensicFlag(flag: string): string {
  const [head, ...rest] = flag.split(':');
  const cleanHead = head.replace(/_/g, ' ');
  return rest.length > 0 ? `${cleanHead}: ${rest.join(':')}` : cleanHead;
}

function getTamperRiskMeta(score: number): {
  label: string;
  className: string;
} {
  if (score >= 0.75) {
    return {
      label: 'High Risk',
      className: 'bg-red-500/10 text-red-700 border-red-500/20',
    };
  }
  if (score >= 0.4) {
    return {
      label: 'Moderate Risk',
      className: 'bg-amber-500/10 text-amber-700 border-amber-500/20',
    };
  }
  return {
    label: 'Low Risk',
    className: 'bg-emerald-500/10 text-emerald-700 border-emerald-500/20',
  };
}

function renderCompactForensics(
  label: string,
  forensics: DocumentForensicsMetadata
): React.ReactNode {
  const riskScore =
    typeof forensics.tamper_risk_score === 'number'
      ? forensics.tamper_risk_score
      : null;
  const flags = Array.isArray(forensics.forensic_flags) ? forensics.forensic_flags : [];
  const urls = Array.isArray(forensics.extracted_urls) ? forensics.extracted_urls : [];
  const qrPayloads = Array.isArray(forensics.qr_payloads) ? forensics.qr_payloads : [];
  const riskMeta = riskScore !== null ? getTamperRiskMeta(riskScore) : null;

  return (
    <div className="mt-1.5 pt-1.5 border-t border-hairline/70 space-y-1 text-[11px]">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="inline-flex items-center gap-1 font-semibold text-ink-secondary">
          <ShieldCheck className="h-3 w-3 text-primary" />
          <span>{label}:</span>
        </span>
        {riskScore !== null && riskMeta && (
          <span
            className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded border font-semibold tabular-nums ${riskMeta.className}`}
          >
            Tamper {Math.round(riskScore * 100)}% ({riskScore.toFixed(2)}) ·{' '}
            {riskMeta.label}
          </span>
        )}
        {flags.length > 0 ? (
          flags.map((flag, idx) => (
            <span
              key={`${flag}-${idx}`}
              className="px-1.5 py-0.5 rounded bg-amber-500/10 border border-amber-500/25 text-amber-800 font-medium"
            >
              {formatForensicFlag(flag)}
            </span>
          ))
        ) : (
          <span className="text-emerald-700">No tamper flags</span>
        )}
      </div>

      {urls.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-ink-muted">
          <span className="inline-flex items-center gap-0.5 font-semibold">
            <Link2 className="h-3 w-3" />
            URLs:
          </span>
          {urls.map((url, idx) =>
            isSafeHttpUrl(url) ? (
              <a
                key={`${url}-${idx}`}
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-primary hover:underline font-mono truncate max-w-[240px]"
              >
                {url}
              </a>
            ) : (
              <span key={`${url}-${idx}`} className="font-mono text-ink-secondary">
                {url}
              </span>
            )
          )}
        </div>
      )}

      {qrPayloads.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-ink-muted">
          <span className="inline-flex items-center gap-0.5 font-semibold">
            <QrCode className="h-3 w-3" />
            QR:
          </span>
          {qrPayloads.map((qr, idx) =>
            isSafeHttpUrl(qr) ? (
              <a
                key={`${qr}-${idx}`}
                href={qr}
                target="_blank"
                rel="noopener noreferrer"
                className="text-primary hover:underline font-mono truncate max-w-[240px]"
              >
                {qr}
              </a>
            ) : (
              <span key={`${qr}-${idx}`} className="font-mono text-ink-secondary">
                {qr}
              </span>
            )
          )}
        </div>
      )}
    </div>
  );
}

type WorkshopRecord = Workshop & {
  name?: string;
  role?: string;
  date?: string | null;
};

type LeadershipRecord = LeadershipRole & {
  club_or_org?: string;
  role?: string;
};

interface StudentInspectionModalProps {
  studentId: string | null;
  onClose: () => void;
  onStatusChanged: () => void;
}

export const StudentInspectionModal: React.FC<StudentInspectionModalProps> = ({
  studentId,
  onClose,
  onStatusChanged,
}) => {
  const { success, error } = useToast();
  const [student, setStudent] = useState<StudentProfile | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isToggling, setIsToggling] = useState(false);

  useEffect(() => {
    if (!studentId) return;

    setIsLoading(true);
    apiClient
      .get<StudentProfile>(`/admin/students/${studentId}`)
      .then((res) => setStudent(res.data))
      .catch(() => error('Failed to fetch student details.'))
      .finally(() => setIsLoading(false));
  }, [studentId, error]);

  if (!studentId) return null;

  const handleToggleVerification = async () => {
    if (!student) return;

    setIsToggling(true);
    try {
      const nextStatus = !student.is_verified;
      await apiClient.patch(`/admin/students/${student.id}/verify`, {
        is_verified: nextStatus,
      });
      setStudent((prev) => (prev ? { ...prev, is_verified: nextStatus } : null));
      success(`Student marked as ${nextStatus ? 'Verified' : 'Unverified'}.`);
      onStatusChanged();
    } catch {
      error('Failed to update verification status.');
    } finally {
      setIsToggling(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs animate-in fade-in">
      <div className="w-full max-w-3xl rounded-xl border border-hairline bg-surface p-6 shadow-level-2 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between pb-4 border-b border-hairline">
          <div className="flex items-center space-x-2.5">
            <Shield className="h-5 w-5 text-secondary" />
            <h3 className="text-lg font-bold tracking-heading-3 text-ink">
              Student Achievement Audit & Verification
            </h3>
          </div>
          <button onClick={onClose} className="text-ink-muted hover:text-ink">
            <X className="h-5 w-5" />
          </button>
        </div>

        {isLoading ? (
          <div className="flex justify-center py-12">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
          </div>
        ) : student ? (
          <div className="mt-5 space-y-6">
            {/* Header info */}
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-4 rounded-lg bg-canvas-soft border border-hairline">
              <div>
                <h4 className="text-base font-bold text-ink">{student.name}</h4>
                <p className="text-xs text-ink-muted mt-0.5">
                  Registration No:{' '}
                  <span className="font-mono text-ink-secondary font-semibold">
                    {student.registration_number}
                  </span>{' '}
                  • Program:{' '}
                  <span className="font-semibold text-ink">
                    {student.program || 'BTech'}
                  </span>{' '}
                  • Branch:{' '}
                  <span className="font-semibold text-ink">{student.branch}</span> •
                  Batch:{' '}
                  <span className="font-semibold text-ink">
                    {student.batch || '2028'}
                  </span>{' '}
                  • CGPA: {student.cgpa.toFixed(2)}
                </p>
                <div className="flex flex-wrap gap-3 mt-1.5 text-xs font-mono">
                  {student.github_username && (
                    <span className="text-primary">
                      GitHub: @{student.github_username} (
                      {student.github_score?.toFixed(1) || 0} pts)
                    </span>
                  )}
                  {student.leetcode_username && (
                    <span className="text-sticker-orange">
                      LeetCode: @{student.leetcode_username} (
                      {(student.leetcode_score || 0).toFixed(1)} pts)
                    </span>
                  )}
                </div>
              </div>

              <div className="flex items-center space-x-3">
                {student.is_verified ? (
                  <Badge variant="green">
                    <CheckCircle className="h-3 w-3 mr-1 inline" />
                    Verified
                  </Badge>
                ) : (
                  <Badge variant="orange">
                    <Clock className="h-3 w-3 mr-1 inline" />
                    Pending Verification
                  </Badge>
                )}

                <Button
                  variant={student.is_verified ? 'danger' : 'primary'}
                  size="sm"
                  onClick={handleToggleVerification}
                  isLoading={isToggling}
                >
                  {student.is_verified ? 'Revoke Verification' : 'Approve & Verify'}
                </Button>
              </div>
            </div>

            {/* Achievement Auditing Sections */}
            <div className="space-y-4">
              <h4 className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow">
                Submitted Sub-Resources ({student.certifications?.length || 0} Certs,{' '}
                {student.mooc_courses?.length || 0} MOOCs,{' '}
                {student.hackathons?.length || 0} Hacks, {student.projects?.length || 0}{' '}
                Projects, {student.publications?.length || 0} Pubs,{' '}
                {student.internships?.length || 0} Internships,{' '}
                {student.workshops?.length || 0} Workshops,{' '}
                {student.leadership_roles?.length || 0} Leadership)
              </h4>

              {/* Certifications */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  🎓 Certifications ({student.certifications?.length || 0})
                </span>
                {student.certifications?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.certifications.map((c) => {
                      const certMeta =
                        (c.ai_evaluation?.extracted_metadata as
                          ExtractedMetadata | undefined) || null;
                      const certForensics = certMeta?.forensics || null;
                      return (
                        <li key={c.id} className="p-2 rounded bg-canvas-soft">
                          <div className="flex items-center justify-between gap-2">
                            <span>
                              <strong>{c.title}</strong> — {c.issuer} ({c.issue_date})
                            </span>
                            {c.credential_url && (
                              <a
                                href={c.credential_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-primary hover:underline flex items-center space-x-1 shrink-0"
                              >
                                <span>Proof</span>
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                          </div>
                          {certForensics &&
                            renderCompactForensics('Forensics', certForensics)}
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No certifications submitted.</p>
                )}
              </div>

              {/* MOOC Courses */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  💻 MOOC Courses ({student.mooc_courses?.length || 0})
                </span>
                {student.mooc_courses?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.mooc_courses.map((m) => (
                      <li
                        key={m.id}
                        className="flex items-center justify-between p-2 rounded bg-canvas-soft"
                      >
                        <span>
                          <strong>{m.course_name}</strong> — {m.platform}
                          {m.completion_date && ` (${m.completion_date})`}
                        </span>
                        {m.certificate_url && (
                          <a
                            href={m.certificate_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-primary hover:underline flex items-center space-x-1"
                          >
                            <span>Certificate</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No MOOC courses submitted.</p>
                )}
              </div>

              {/* Hackathons */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  🏆 Hackathons ({student.hackathons?.length || 0})
                </span>
                {student.hackathons?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.hackathons.map((h) => (
                      <li
                        key={h.id}
                        className="flex items-center justify-between p-2 rounded bg-canvas-soft"
                      >
                        <span>
                          <strong>{h.name || h.event_name || 'Hackathon'}</strong>
                          {h.organizer && ` — ${h.organizer}`}
                          {h.year && ` (${h.year})`}
                          {h.position && ` • ${h.position}`}
                        </span>
                        {h.project_url && (
                          <a
                            href={h.project_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-primary hover:underline flex items-center space-x-1"
                          >
                            <span>Link</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No hackathons submitted.</p>
                )}
              </div>

              {/* Projects */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  🚀 Projects ({student.projects?.length || 0})
                </span>
                {student.projects?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.projects.map((p) => {
                      const techStack = Array.isArray(p.tech_stack)
                        ? p.tech_stack.join(', ')
                        : p.tech_stack || 'No stack';
                      const githubUrl = p.github_url || p.repo_url;
                      const liveUrl = p.live_url || p.demo_url;
                      const authorship = (
                        p.ai_evaluation?.authorship_signals &&
                        typeof p.ai_evaluation.authorship_signals === 'object'
                          ? p.ai_evaluation.authorship_signals
                          : null
                      ) as Record<string, unknown> | null;
                      const backdatedCount = Number(
                        authorship?.suspected_backdated_commits ?? 0
                      );
                      const commitShare = Number(authorship?.student_commit_share ?? 1);
                      const contributors = Number(authorship?.total_contributors ?? 1);

                      return (
                        <li
                          key={p.id}
                          className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-2 rounded bg-canvas-soft"
                        >
                          <div className="min-w-0 space-y-1">
                            <div>
                              <strong>{p.title}</strong> — {techStack}
                            </div>
                            {Boolean(authorship?.authorship_checked) && (
                              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                                {authorship?.is_contributor ? (
                                  <Badge variant="green">Verified author</Badge>
                                ) : (
                                  <Badge variant="orange">Author unverified</Badge>
                                )}
                                {contributors > 1 && (
                                  <span className="text-ink-muted tabular-nums">
                                    {Math.round(commitShare * 100)}% commit share (
                                    {contributors} contributors)
                                  </span>
                                )}
                                {backdatedCount >= 3 && (
                                  <Badge variant="orange">
                                    {backdatedCount} backdated commits
                                  </Badge>
                                )}
                              </div>
                            )}
                          </div>
                          <div className="flex space-x-2 shrink-0">
                            {githubUrl && (
                              <a
                                href={githubUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-primary hover:underline flex items-center space-x-1"
                              >
                                <span>GitHub</span>
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                            {liveUrl && (
                              <a
                                href={liveUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-primary hover:underline flex items-center space-x-1"
                              >
                                <span>Live</span>
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No projects submitted.</p>
                )}
              </div>

              {/* Publications */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  📄 Publications ({student.publications?.length || 0})
                </span>
                {student.publications?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.publications.map((pub) => {
                      const doiUrl = pub.doi_url || pub.doi_or_url;
                      return (
                        <li
                          key={pub.id}
                          className="flex items-center justify-between gap-2 p-2 rounded bg-canvas-soft"
                        >
                          <span>
                            <strong>{pub.title}</strong> — {pub.journal_or_conference}
                            {(pub.year || pub.publication_date) &&
                              ` (${pub.year || pub.publication_date})`}
                          </span>
                          {doiUrl && (
                            <a
                              href={doiUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-primary hover:underline flex items-center space-x-1 shrink-0"
                            >
                              <span>DOI</span>
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No publications submitted.</p>
                )}
              </div>

              {/* Internships */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  💼 Internships ({student.internships?.length || 0})
                </span>
                {student.internships?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.internships.map((intern) => {
                      const meta =
                        (intern.ai_evaluation?.extracted_metadata as
                          ExtractedMetadata | undefined) || null;
                      const forensics = meta?.forensics || null;
                      const lorForensics = meta?.lor_forensics || null;
                      const unpaidCapApplied = Boolean(meta?.unpaid_cap_applied);
                      const offerLetterOnlyHold = Boolean(meta?.offer_letter_only_hold);
                      const lorVerified = Boolean(meta?.lor_verified);

                      return (
                        <li
                          key={intern.id}
                          className="p-2.5 rounded bg-canvas-soft space-y-1.5"
                        >
                          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                            <div className="min-w-0 space-y-1">
                              <div>
                                <strong>{intern.company || intern.company_name}</strong>{' '}
                                — {intern.role}
                                {(intern.start_date || intern.end_date) &&
                                  ` (${intern.start_date || 'N/A'} – ${intern.end_date || 'Present'})`}
                                {intern.duration_months
                                  ? ` • ${intern.duration_months} mo`
                                  : ''}
                                {typeof intern.stipend_monthly === 'number' &&
                                  intern.stipend_monthly > 0 &&
                                  ` • ${intern.stipend_monthly.toLocaleString()}/mo`}
                                {typeof intern.ctc_annual === 'number' &&
                                  intern.ctc_annual > 0 &&
                                  ` • CTC ${intern.ctc_annual.toLocaleString()}/yr`}
                              </div>
                              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                                {intern.entry_type && (
                                  <Badge
                                    variant={
                                      intern.entry_type === 'job_offer'
                                        ? 'indigo'
                                        : 'sky'
                                    }
                                  >
                                    {ENTRY_TYPE_LABELS[intern.entry_type] ||
                                      intern.entry_type}
                                  </Badge>
                                )}
                                {intern.proof_stage && (
                                  <Badge variant="default">
                                    {PROOF_STAGE_LABELS[intern.proof_stage] ||
                                      intern.proof_stage}
                                  </Badge>
                                )}
                                {offerLetterOnlyHold && (
                                  <Badge variant="orange">Offer-Letter Hold</Badge>
                                )}
                                {unpaidCapApplied && (
                                  <Badge variant="brown">Unpaid Cap (5–6 pts)</Badge>
                                )}
                                {lorVerified && (
                                  <Badge variant="green">LOR Verified</Badge>
                                )}
                                {typeof intern.score_awarded === 'number' && (
                                  <span className="text-ink-muted tabular-nums">
                                    {intern.score_awarded.toFixed(1)} pts
                                  </span>
                                )}
                              </div>
                            </div>

                            <div className="flex flex-wrap items-center gap-2 shrink-0">
                              {intern.certificate_url && (
                                <a
                                  href={intern.certificate_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-primary hover:underline flex items-center space-x-1"
                                >
                                  <span>Certificate</span>
                                  <ExternalLink className="h-3 w-3" />
                                </a>
                              )}
                              {intern.document_path && (
                                <a
                                  href={`${API_BASE_URL}/api/v1/uploads/document/${student.id}/${intern.document_path.split('/').pop()}`}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-primary hover:underline flex items-center space-x-1"
                                >
                                  <span>Proof</span>
                                  <ExternalLink className="h-3 w-3" />
                                </a>
                              )}
                              {intern.lor_document_path && (
                                <a
                                  href={`${API_BASE_URL}/api/v1/uploads/document/${student.id}/${intern.lor_document_path.split('/').pop()}`}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-primary hover:underline flex items-center space-x-1"
                                >
                                  <span>LOR</span>
                                  <ExternalLink className="h-3 w-3" />
                                </a>
                              )}
                            </div>
                          </div>

                          {intern.work_summary && (
                            <p className="text-[11px] text-ink-secondary line-clamp-2">
                              <span className="font-semibold text-ink">Work: </span>
                              {intern.work_summary}
                            </p>
                          )}

                          {forensics && renderCompactForensics('Forensics', forensics)}
                          {lorForensics &&
                            renderCompactForensics('LOR Forensics', lorForensics)}
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No internships submitted.</p>
                )}
              </div>

              {/* Workshops */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  🛠️ Workshops ({student.workshops?.length || 0})
                </span>
                {student.workshops?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.workshops.map((raw) => {
                      const w = raw as WorkshopRecord;
                      const name = w.name || w.title;
                      const role = w.role || w.organizer;
                      const date = w.date || w.attended_date;

                      return (
                        <li
                          key={w.id}
                          className="flex items-center justify-between gap-2 p-2 rounded bg-canvas-soft"
                        >
                          <span>
                            <strong>{name}</strong>
                            {role && ` — ${role}`}
                            {date && ` (${date})`}
                          </span>
                          {w.certificate_url && (
                            <a
                              href={w.certificate_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-primary hover:underline flex items-center space-x-1 shrink-0"
                            >
                              <span>Proof</span>
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No workshops submitted.</p>
                )}
              </div>

              {/* Leadership Roles */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  👥 Leadership Roles ({student.leadership_roles?.length || 0})
                </span>
                {student.leadership_roles?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.leadership_roles.map((raw) => {
                      const item = raw as LeadershipRecord;
                      const roleTitle = item.role || item.position;
                      const orgName = item.club_or_org || item.organization;

                      return (
                        <li
                          key={item.id}
                          className="flex items-center justify-between gap-2 p-2 rounded bg-canvas-soft"
                        >
                          <span>
                            <strong>{roleTitle}</strong>
                            {orgName && ` — ${orgName}`}
                            {(item.start_date || item.end_date) &&
                              ` (${item.start_date || 'N/A'} – ${item.end_date || 'Present'})`}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">
                    No leadership roles submitted.
                  </p>
                )}
              </div>
            </div>
          </div>
        ) : null}

        <div className="flex justify-end pt-5 border-t border-hairline mt-6">
          <Button variant="utility" onClick={onClose}>
            Close Inspector
          </Button>
        </div>
      </div>
    </div>
  );
};
