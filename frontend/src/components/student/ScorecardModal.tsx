import React, { useState, useEffect, useCallback } from 'react';
import {
  X,
  Sparkles,
  ShieldAlert,
  CheckCircle2,
  Clock,
  AlertTriangle,
  HelpCircle,
  XCircle,
  Lightbulb,
  Send,
  MessageSquare,
  Bot,
  UserCheck,
  FileText,
  ExternalLink,
  ShieldCheck,
  QrCode,
  Link2,
} from 'lucide-react';
import type {
  Project,
  Certification,
  Hackathon,
  Internship,
  Publication,
  AchievementClarification,
  VerificationStatus,
  EvaluationCrawlError,
  EvaluationStageInfo,
  DocumentForensicsMetadata,
  ExtractedMetadata,
} from '../../types';
import type { AchievementCategory } from './AddAchievementModal';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { DocumentDropzone } from './DocumentDropzone';
import type { UploadSuccessData } from './DocumentDropzone';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';

type EvaluatedAchievement =
  Project | Certification | Hackathon | Internship | Publication;

interface ScorecardModalProps {
  isOpen: boolean;
  onClose: () => void;
  achievement: EvaluatedAchievement | null;
  category: AchievementCategory;
  liveStage?: EvaluationStageInfo;
  onClarificationSent?: () => void;
}

interface StageHistoryEntry {
  stage: string;
  label: string;
  progress_pct?: number;
  timestamp?: string;
}

const DIMENSION_LABELS: Record<string, string> = {
  architectural_depth: 'Architectural Depth',
  code_quality: 'Code Quality',
  engineering_rigor: 'Engineering Rigor',
  originality: 'Originality & Problem Solving',
};

const SIGNAL_LABELS: Record<string, string> = {
  has_docker: 'Docker',
  has_tests: 'Automated Tests',
  has_database: 'Database / Migrations',
  has_ci_cd: 'CI/CD Pipeline',
  has_documentation: 'Documentation',
  has_environment: 'Env Config',
};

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

function renderForensicsBlock(
  title: string,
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
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-semibold text-ink-secondary uppercase tracking-eyebrow">
          {title}
        </span>
        {riskScore !== null && riskMeta && (
          <span
            className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded border text-[11px] font-semibold tabular-nums ${riskMeta.className}`}
          >
            <span>Tamper Risk: {Math.round(riskScore * 100)}%</span>
            <span className="opacity-75">({riskScore.toFixed(2)})</span>
            <span>· {riskMeta.label}</span>
          </span>
        )}
      </div>

      {flags.length > 0 ? (
        <div className="flex flex-wrap gap-1.5">
          {flags.map((flag, idx) => (
            <span
              key={`${flag}-${idx}`}
              className="px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/25 text-[11px] font-medium text-amber-800"
            >
              {formatForensicFlag(flag)}
            </span>
          ))}
        </div>
      ) : (
        <p className="text-[11px] text-emerald-700 flex items-center gap-1">
          <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
          <span>No document tampering flags detected.</span>
        </p>
      )}

      {urls.length > 0 && (
        <div className="space-y-1">
          <p className="text-[11px] font-semibold text-ink-muted flex items-center gap-1">
            <Link2 className="h-3 w-3" />
            <span>Extracted Verification URLs ({urls.length})</span>
          </p>
          <div className="flex flex-wrap gap-1.5">
            {urls.map((url, idx) =>
              isSafeHttpUrl(url) ? (
                <a
                  key={`${url}-${idx}`}
                  href={url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-surface border border-hairline text-[11px] text-primary hover:underline max-w-full truncate"
                >
                  <span className="truncate">{url}</span>
                  <ExternalLink className="h-2.5 w-2.5 shrink-0" />
                </a>
              ) : (
                <span
                  key={`${url}-${idx}`}
                  className="px-2 py-0.5 rounded bg-surface border border-hairline text-[11px] font-mono text-ink-secondary break-all"
                >
                  {url}
                </span>
              )
            )}
          </div>
        </div>
      )}

      {qrPayloads.length > 0 && (
        <div className="space-y-1">
          <p className="text-[11px] font-semibold text-ink-muted flex items-center gap-1">
            <QrCode className="h-3 w-3" />
            <span>Decoded QR Payloads ({qrPayloads.length})</span>
          </p>
          <div className="flex flex-wrap gap-1.5">
            {qrPayloads.map((qr, idx) =>
              isSafeHttpUrl(qr) ? (
                <a
                  key={`${qr}-${idx}`}
                  href={qr}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-surface border border-hairline text-[11px] text-primary hover:underline max-w-full truncate"
                >
                  <span className="truncate">{qr}</span>
                  <ExternalLink className="h-2.5 w-2.5 shrink-0" />
                </a>
              ) : (
                <span
                  key={`${qr}-${idx}`}
                  className="px-2 py-0.5 rounded bg-surface border border-hairline text-[11px] font-mono text-ink-secondary break-all"
                >
                  {qr}
                </span>
              )
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export const ScorecardModal: React.FC<ScorecardModalProps> = ({
  isOpen,
  onClose,
  achievement,
  category,
  liveStage,
  onClarificationSent,
}) => {
  const { success, error } = useToast();
  const [clarifications, setClarifications] = useState<AchievementClarification[]>([]);
  const [isLoadingDialogue, setIsLoadingDialogue] = useState(false);
  const [replyText, setReplyText] = useState('');
  const [supportingUrl, setSupportingUrl] = useState('');
  const [proofDoc, setProofDoc] = useState<UploadSuccessData | null>(null);
  const [isSendingReply, setIsSendingReply] = useState(false);

  const fetchClarifications = useCallback(async () => {
    if (!achievement?.id) return;
    try {
      setIsLoadingDialogue(true);
      const res = await apiClient.get<AchievementClarification[]>(
        `/students/me/${category}/${achievement.id}/clarifications`
      );
      setClarifications(res.data);
    } catch {
      // Non-blocking
    } finally {
      setIsLoadingDialogue(false);
    }
  }, [achievement, category]);

  useEffect(() => {
    if (isOpen && achievement?.id) {
      fetchClarifications();
      setReplyText('');
      setSupportingUrl('');
      setProofDoc(null);
    }
  }, [isOpen, achievement?.id, fetchClarifications]);

  if (!isOpen || !achievement) return null;

  const status: VerificationStatus = achievement.verification_status || 'PENDING';
  const evalData = (achievement.ai_evaluation as Record<string, unknown>) || {};
  const scoreAwarded = achievement.score_awarded ?? achievement.score ?? 0;
  const confidence =
    achievement.confidence_score ?? (evalData.confidence_score as number) ?? null;
  const justification =
    (evalData.technical_justification as string) ||
    (evalData.justification as string) ||
    null;
  const tips = (evalData.actionable_tips as string[]) || [];
  const tier =
    (evalData.complexity_tier as number) || (evalData.tier as number) || null;
  const tierLabel = (evalData.tier_label as string) || null;
  const fraudFlag = (evalData.fraud_flag as boolean) || false;
  const fraudReason = (evalData.fraud_reason as string) || null;
  const aiStatus = (evalData.status as string | undefined) || null;
  const rawAiError = evalData.error;
  const aiFailureMessage =
    aiStatus === 'LLM_FAILED' || aiStatus === 'QUEUE_ERROR'
      ? (typeof rawAiError === 'string'
          ? rawAiError
          : (rawAiError as { message?: string } | null | undefined)?.message) ||
        'The AI evaluation provider is temporarily unavailable.'
      : null;
  const crawlError =
    (evalData.crawl_error as EvaluationCrawlError | undefined) ||
    liveStage?.error ||
    null;
  const dimensions =
    (evalData.dimensions as Record<string, number> | undefined) || null;
  const dimensionReasons =
    (evalData.dimension_reasons as Record<string, string> | undefined) || {};
  const inspectedFiles = (evalData.inspected_files as string[] | undefined) || [];
  const crawlSignals =
    (evalData.crawl_signals as Record<string, boolean> | undefined) || null;
  const stageHistory =
    (evalData.stage_history as StageHistoryEntry[] | undefined) || [];
  const extractedMetadata =
    (evalData.extracted_metadata as ExtractedMetadata | undefined) || null;
  const forensics = extractedMetadata?.forensics || null;
  const lorForensics = extractedMetadata?.lor_forensics || null;
  const unpaidCapApplied = Boolean(extractedMetadata?.unpaid_cap_applied);
  const offerLetterOnlyHold = Boolean(extractedMetadata?.offer_letter_only_hold);
  const lorVerified = Boolean(extractedMetadata?.lor_verified);
  const internshipItem =
    category === 'internships' ? (achievement as Internship) : null;

  const renderStatusBadge = () => {
    switch (status) {
      case 'VERIFIED':
        return (
          <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold bg-emerald-500/10 text-emerald-600 border border-emerald-500/20">
            <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
            Verified · {scoreAwarded.toFixed(1)} pts
          </span>
        );
      case 'PROCESSING':
        return (
          <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold bg-amber-500/10 text-amber-600 border border-amber-500/20 animate-pulse">
            <Clock className="h-3.5 w-3.5 mr-1" />
            Analyzing Architecture...
          </span>
        );
      case 'NEEDS_CLARIFICATION':
        return (
          <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold bg-sky-500/10 text-sky-600 border border-sky-500/20">
            <HelpCircle className="h-3.5 w-3.5 mr-1" />
            Action Required · Clarification
          </span>
        );
      case 'FLAGGED_FOR_REVIEW':
        return (
          <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold bg-amber-500/10 text-amber-700 border border-amber-500/20">
            <AlertTriangle className="h-3.5 w-3.5 mr-1" />
            Under Admin Review
          </span>
        );
      case 'REJECTED':
        return (
          <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold bg-red-500/10 text-red-600 border border-red-500/20">
            <XCircle className="h-3.5 w-3.5 mr-1" />
            Rejected
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold bg-canvas-soft text-ink-muted border border-hairline">
            <Clock className="h-3.5 w-3.5 mr-1" />
            Queued for Evaluation
          </span>
        );
    }
  };

  const getTierDisplay = (t: number) => {
    switch (t) {
      case 5:
        return { label: 'Tier 5: Distributed / Novel Architecture', color: 'purple' };
      case 4:
        return { label: 'Tier 4: Production-Grade Engineering', color: 'teal' };
      case 3:
        return { label: 'Tier 3: Full-Stack Integration', color: 'sky' };
      case 2:
        return { label: 'Tier 2: Foundational Prototype', color: 'orange' };
      default:
        return { label: 'Tier 1: Beginner / Script', color: 'default' };
    }
  };

  const handleSendClarification = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyText.trim()) return;

    setIsSendingReply(true);
    try {
      const res = await apiClient.post<AchievementClarification>(
        `/students/me/${category}/${achievement.id}/clarifications`,
        {
          message: replyText.trim(),
          supporting_url: supportingUrl.trim() || null,
          supporting_document_path: proofDoc?.document_path || null,
        }
      );

      setClarifications((prev) => [...prev, res.data]);
      setReplyText('');
      setSupportingUrl('');
      setProofDoc(null);
      success('Response submitted to AI evaluator for review!');
      onClarificationSent?.();
    } catch {
      error('Failed to submit clarification response.');
    } finally {
      setIsSendingReply(false);
    }
  };

  const handleBackdropClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (e.target === e.currentTarget && !isSendingReply) {
      onClose();
    }
  };

  const title =
    (achievement as Project).title ||
    (achievement as Hackathon).name ||
    (achievement as Hackathon).event_name ||
    (achievement as Internship).role ||
    'Achievement';

  return (
    <div
      onClick={handleBackdropClick}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/40 backdrop-blur-xs overscroll-contain animate-in fade-in"
      role="dialog"
      aria-modal="true"
      aria-labelledby="scorecard-modal-title"
    >
      <div
        className="w-full max-w-2xl rounded-xl border border-hairline bg-surface p-6 shadow-level-2 max-h-[90vh] overflow-y-auto overscroll-contain"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between pb-4 border-b border-hairline">
          <div>
            <div className="flex items-center space-x-2">
              <span className="p-1 rounded-md bg-primary/10 text-primary">
                <Sparkles className="h-4 w-4" />
              </span>
              <h3
                id="scorecard-modal-title"
                className="text-lg font-bold tracking-heading-3 text-ink"
              >
                {title}
              </h3>
            </div>
            <div className="flex flex-wrap items-center gap-2 mt-2">
              {renderStatusBadge()}
              {internshipItem?.entry_type && (
                <Badge
                  variant={internshipItem.entry_type === 'job_offer' ? 'indigo' : 'sky'}
                >
                  {ENTRY_TYPE_LABELS[internshipItem.entry_type] ||
                    internshipItem.entry_type}
                </Badge>
              )}
              {internshipItem?.proof_stage && (
                <Badge variant="default">
                  {PROOF_STAGE_LABELS[internshipItem.proof_stage] ||
                    internshipItem.proof_stage}
                </Badge>
              )}
              {offerLetterOnlyHold && <Badge variant="orange">Offer-Letter Hold</Badge>}
              {unpaidCapApplied && <Badge variant="brown">Unpaid Cap (5–6 pts)</Badge>}
              {lorVerified && <Badge variant="green">LOR Verified</Badge>}
              {confidence !== null && (
                <span className="text-xs text-ink-muted">
                  Confidence:{' '}
                  <span className="font-semibold text-ink">
                    {Math.round(confidence * 100)}%
                  </span>
                </span>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-ink-muted hover:text-ink p-1 rounded-md transition-colors"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content Body */}
        <div className="mt-5 space-y-6">
          {/* Live Stage Progress Banner */}
          {(status === 'PROCESSING' || (status === 'PENDING' && liveStage)) && (
            <div className="p-3.5 rounded-lg border border-amber-500/30 bg-amber-500/10">
              <div className="flex items-center justify-between text-xs font-semibold text-amber-800">
                <span className="flex items-center gap-1.5">
                  <Clock className="h-4 w-4 animate-spin text-amber-600" />
                  <span>
                    {liveStage?.stageLabel || 'Evaluating submission in background...'}
                  </span>
                </span>
                {typeof liveStage?.progressPct === 'number' && (
                  <span className="font-mono">{liveStage.progressPct}%</span>
                )}
              </div>
              <div className="mt-2 h-1.5 w-full rounded-full bg-amber-500/20 overflow-hidden">
                <div
                  className="h-full rounded-full bg-amber-600 transition-all duration-300"
                  style={{ width: `${liveStage?.progressPct ?? 20}%` }}
                />
              </div>
            </div>
          )}

          {/* LLM Provider / Queue Failure Alert */}
          {aiFailureMessage && (
            <div className="flex items-start space-x-3 p-3.5 rounded-lg border border-amber-500/30 bg-amber-500/10 text-amber-800">
              <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5 text-amber-600" />
              <div className="text-xs">
                <p className="font-bold text-amber-900">
                  AI Evaluation Temporarily Unavailable
                </p>
                <p className="mt-0.5">{aiFailureMessage}</p>
                <p className="mt-1 text-[11px] text-amber-800/80">
                  Your submission is safely saved and queued for retry once the AI
                  evaluation service recovers.
                </p>
              </div>
            </div>
          )}

          {/* GitHub API / Repository Crawl Error Alert */}
          {!aiFailureMessage && crawlError && (
            <div className="flex items-start space-x-3 p-3.5 rounded-lg border border-red-500/30 bg-red-500/10 text-red-700">
              <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5 text-red-600" />
              <div className="text-xs">
                <p className="font-bold text-red-800">
                  GitHub Repository Inspection Error
                  {crawlError.status_code ? ` (HTTP ${crawlError.status_code})` : ''}
                </p>
                <p className="mt-0.5">{crawlError.message}</p>
                <p className="mt-1 text-[11px] text-red-700/80">
                  No synthetic fallback was used. Fix the repository visibility or URL,
                  then submit a response below to re-run automated grading.
                </p>
              </div>
            </div>
          )}

          {/* Fraud Warning Banner */}
          {fraudFlag && (
            <div className="flex items-start space-x-3 p-3.5 rounded-lg border border-red-500/30 bg-red-500/10 text-red-700">
              <ShieldAlert className="h-5 w-5 shrink-0 mt-0.5 text-red-600" />
              <div className="text-xs">
                <p className="font-bold text-red-800">Integrity Verification Alert</p>
                <p className="mt-0.5">
                  {fraudReason ||
                    'Plagiarism, altered author metadata, or template reuse was detected during automated analysis.'}
                </p>
              </div>
            </div>
          )}

          {/* Metric Grid: Score & Complexity Tier */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div className="p-4 rounded-xl border border-hairline bg-canvas-soft">
              <span className="text-[11px] font-semibold text-ink-muted uppercase tracking-eyebrow">
                Score Awarded
              </span>
              <div className="flex items-baseline space-x-2 mt-1">
                <span className="text-2xl font-bold tracking-tight text-ink">
                  {scoreAwarded.toFixed(1)}
                </span>
                <span className="text-xs text-ink-muted">points</span>
              </div>
              <p className="text-[11px] text-ink-muted mt-1">
                {status === 'VERIFIED'
                  ? 'Contributed to active composite rank'
                  : 'Pending verification before scoring'}
              </p>
            </div>

            <div className="p-4 rounded-xl border border-hairline bg-canvas-soft">
              <span className="text-[11px] font-semibold text-ink-muted uppercase tracking-eyebrow">
                Engineering Complexity Rubric
              </span>
              <div className="mt-1">
                {tier ? (
                  <Badge
                    variant={
                      getTierDisplay(tier).color as
                        'teal' | 'purple' | 'sky' | 'orange' | 'default'
                    }
                    className="text-xs font-semibold py-1 px-2.5"
                  >
                    {tierLabel || getTierDisplay(tier).label}
                  </Badge>
                ) : (
                  <span className="text-xs text-ink-muted italic">
                    Evaluation in queue...
                  </span>
                )}
              </div>
              <p className="text-[11px] text-ink-muted mt-2">
                Calibrated across architecture, tests, and documentation.
              </p>
            </div>
          </div>

          {/* Internship Context & Work Summary */}
          {internshipItem && (
            <div className="p-4 rounded-xl border border-hairline bg-canvas-soft space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-ink">
                  {internshipItem.company || internshipItem.company_name || 'Company'}
                  {' · '}
                  {internshipItem.role}
                </span>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-ink-muted tabular-nums">
                  {(internshipItem.start_date || internshipItem.end_date) && (
                    <span>
                      {internshipItem.start_date || 'N/A'} –{' '}
                      {internshipItem.end_date || 'Present'}
                    </span>
                  )}
                  {internshipItem.duration_months ? (
                    <span>({internshipItem.duration_months} mo)</span>
                  ) : null}
                  {typeof internshipItem.stipend_monthly === 'number' &&
                    internshipItem.stipend_monthly > 0 && (
                      <span className="font-semibold text-emerald-700">
                        Stipend: {internshipItem.stipend_monthly.toLocaleString()}/mo
                      </span>
                    )}
                  {typeof internshipItem.ctc_annual === 'number' &&
                    internshipItem.ctc_annual > 0 && (
                      <span className="font-semibold text-primary">
                        CTC: {internshipItem.ctc_annual.toLocaleString()}/yr
                      </span>
                    )}
                  {internshipItem.lor_document_path && (
                    <Badge variant={lorVerified ? 'green' : 'default'}>
                      {lorVerified ? 'LOR Verified' : 'LOR Attached'}
                    </Badge>
                  )}
                </div>
              </div>
              {internshipItem.work_summary && (
                <p className="text-[11px] text-ink-secondary leading-relaxed whitespace-pre-wrap border-t border-hairline pt-2">
                  <span className="font-semibold text-ink">Work Summary: </span>
                  {internshipItem.work_summary}
                </p>
              )}
            </div>
          )}

          {/* Document Forensics Panel */}
          {(forensics || lorForensics) && (
            <div className="p-4 rounded-xl border border-hairline bg-canvas-soft space-y-3">
              <div className="flex items-center space-x-2 text-ink font-semibold text-xs uppercase tracking-eyebrow">
                <ShieldCheck className="h-4 w-4 text-primary" />
                <span>Document Forensics &amp; Authenticity Signals</span>
              </div>
              {forensics && renderForensicsBlock('Primary Proof Forensics', forensics)}
              {lorForensics && (
                <div className="pt-2.5 border-t border-hairline">
                  {renderForensicsBlock('LOR Document Forensics', lorForensics)}
                </div>
              )}
            </div>
          )}

          {/* AI Technical Justification */}
          {justification && (
            <div className="p-4 rounded-xl border border-hairline bg-surface">
              <div className="flex items-center space-x-2 text-ink font-semibold text-xs mb-2 uppercase tracking-eyebrow">
                <Bot className="h-4 w-4 text-primary" />
                <span>AI Technical Evaluation Analysis</span>
              </div>
              <p className="text-xs text-ink leading-relaxed font-sans whitespace-pre-wrap">
                {justification}
              </p>
            </div>
          )}

          {/* Rubric Dimension Breakdown */}
          {dimensions && Object.keys(dimensions).length > 0 && (
            <div className="p-4 rounded-xl border border-hairline bg-surface">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold text-ink uppercase tracking-eyebrow">
                  Rubric Dimension Breakdown
                </span>
                <span className="text-[11px] text-ink-muted">0–10 per axis</span>
              </div>
              <div className="space-y-3">
                {Object.entries(dimensions).map(([key, val]) => {
                  const numVal = Number(val) || 0;
                  const pct = Math.min(100, Math.max(0, (numVal / 10) * 100));
                  const reason = dimensionReasons[key];
                  return (
                    <div key={key} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-ink">
                          {DIMENSION_LABELS[key] || key.replace(/_/g, ' ')}
                        </span>
                        <span className="font-mono font-semibold text-ink">
                          {numVal.toFixed(1)} / 10
                        </span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-canvas-soft overflow-hidden">
                        <div
                          className="h-full rounded-full bg-primary transition-all"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                      {reason && (
                        <p className="text-[11px] text-ink-muted leading-relaxed">
                          {reason}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Inspected Repository Files & Signals */}
          {(inspectedFiles.length > 0 ||
            (crawlSignals && Object.keys(crawlSignals).length > 0)) && (
            <div className="p-4 rounded-xl border border-hairline bg-canvas-soft space-y-3">
              <span className="block text-xs font-semibold text-ink uppercase tracking-eyebrow">
                Repository Evidence Inspected
              </span>
              {inspectedFiles.length > 0 && (
                <div>
                  <p className="text-[11px] text-ink-muted mb-1.5">
                    Sampled files ({inspectedFiles.length}) sent for code review:
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {inspectedFiles.map((file) => (
                      <span
                        key={file}
                        className="px-2 py-0.5 rounded bg-surface border border-hairline text-[11px] font-mono text-ink-secondary"
                      >
                        {file}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              {crawlSignals && Object.keys(crawlSignals).length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {Object.entries(crawlSignals).map(([sigKey, detected]) => (
                    <span
                      key={sigKey}
                      className={`px-2 py-0.5 rounded text-[11px] font-medium border ${
                        detected
                          ? 'bg-emerald-500/10 text-emerald-700 border-emerald-500/20'
                          : 'bg-surface text-ink-faint border-hairline'
                      }`}
                    >
                      {detected ? '✓' : '—'} {SIGNAL_LABELS[sigKey] || sigKey}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Stage Audit Trail */}
          {stageHistory.length > 0 && (
            <div className="p-3.5 rounded-xl border border-hairline bg-surface">
              <span className="block text-[11px] font-semibold text-ink-muted uppercase tracking-eyebrow mb-2">
                Review Pipeline Stages
              </span>
              <ol className="space-y-1 text-[11px] text-ink-secondary">
                {stageHistory.map((st, idx) => (
                  <li
                    key={`${st.stage}-${idx}`}
                    className="flex items-center justify-between gap-2"
                  >
                    <span className="truncate">
                      <span className="font-mono text-ink-muted mr-1.5">
                        {idx + 1}.
                      </span>
                      {st.label}
                    </span>
                    {st.timestamp && (
                      <span className="font-mono text-[10px] text-ink-faint shrink-0">
                        {new Date(st.timestamp).toLocaleTimeString([], {
                          hour: '2-digit',
                          minute: '2-digit',
                          second: '2-digit',
                        })}
                      </span>
                    )}
                  </li>
                ))}
              </ol>
            </div>
          )}

          {/* Actionable Engineering Tips */}
          {tips.length > 0 && (
            <div className="p-4 rounded-xl border border-amber-500/20 bg-amber-500/5">
              <div className="flex items-center space-x-2 text-amber-700 font-semibold text-xs mb-2 uppercase tracking-eyebrow">
                <Lightbulb className="h-4 w-4 text-amber-600" />
                <span>Actionable Recommendations to Level Up</span>
              </div>
              <ul className="space-y-1.5 text-xs text-ink-secondary">
                {tips.map((tip, idx) => (
                  <li key={idx} className="flex items-start space-x-2">
                    <span className="text-amber-600 font-bold">•</span>
                    <span>{tip}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Two-Way Clarification Dialogue Feed */}
          <div className="p-4 rounded-xl border border-hairline bg-surface">
            <div className="flex items-center justify-between pb-3 border-b border-hairline mb-3">
              <div className="flex items-center space-x-2 text-ink font-semibold text-xs uppercase tracking-eyebrow">
                <MessageSquare className="h-4 w-4 text-primary" />
                <span>Verification Inquiry Thread</span>
              </div>
              <span className="text-[11px] text-ink-muted">
                {clarifications.length} message{clarifications.length === 1 ? '' : 's'}
              </span>
            </div>

            {isLoadingDialogue ? (
              <p className="text-xs text-ink-muted py-3 text-center">
                Loading interrogation dialogue...
              </p>
            ) : clarifications.length === 0 ? (
              <p className="text-xs text-ink-muted py-2">
                No active clarification requests on this achievement.
              </p>
            ) : (
              <div className="space-y-3 max-h-60 overflow-y-auto overscroll-contain pr-1">
                {clarifications.map((item) => {
                  const isStudent = item.sender === 'STUDENT';
                  const isAdmin = item.sender === 'ADMIN';

                  return (
                    <div
                      key={item.id}
                      className={`flex flex-col ${
                        isStudent ? 'items-end' : 'items-start'
                      }`}
                    >
                      <div
                        className={`max-w-[85%] rounded-lg p-3 text-xs leading-relaxed ${
                          isStudent
                            ? 'bg-primary/10 text-ink border border-primary/20'
                            : isAdmin
                              ? 'bg-amber-500/10 text-ink border border-amber-500/20'
                              : 'bg-canvas-soft text-ink border border-hairline'
                        }`}
                      >
                        <div className="flex items-center space-x-1.5 mb-1 text-[10px] font-semibold">
                          {isAdmin ? (
                            <span className="text-amber-700 flex items-center">
                              <UserCheck className="h-3 w-3 mr-1" />
                              Department Administrator
                            </span>
                          ) : isStudent ? (
                            <span className="text-primary">You (Student)</span>
                          ) : (
                            <span className="text-secondary flex items-center">
                              <Bot className="h-3 w-3 mr-1" />
                              AI Verification Agent
                            </span>
                          )}
                          <span className="text-ink-muted">•</span>
                          <span className="text-ink-muted font-normal">
                            {new Date(item.created_at).toLocaleTimeString([], {
                              hour: '2-digit',
                              minute: '2-digit',
                            })}
                          </span>
                        </div>

                        <p className="whitespace-pre-wrap">{item.message}</p>

                        {item.supporting_url && (
                          <a
                            href={item.supporting_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="flex items-center space-x-1 text-primary hover:underline font-medium mt-1.5 text-[11px]"
                          >
                            <ExternalLink className="h-3 w-3" />
                            <span>Supporting Link</span>
                          </a>
                        )}

                        {item.supporting_document_path && (
                          <div className="flex items-center space-x-1 text-ink-secondary mt-1.5 text-[11px] font-mono bg-surface p-1 rounded">
                            <FileText className="h-3 w-3 text-primary" />
                            <span className="truncate">Proof Document Attached</span>
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Clarification Reply Form */}
            {(status === 'NEEDS_CLARIFICATION' || clarifications.length > 0) && (
              <form
                onSubmit={handleSendClarification}
                className="mt-4 pt-4 border-t border-hairline space-y-3"
              >
                <div>
                  <label className="block text-[11px] font-semibold text-ink-secondary mb-1 uppercase tracking-eyebrow">
                    Your Clarification Response
                  </label>
                  <textarea
                    rows={2}
                    required
                    placeholder="Provide additional links, commit hashes, or explanation..."
                    className="w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-xs text-ink placeholder:text-ink-faint focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <input
                    type="url"
                    placeholder="Proof / Loom / Demo URL (optional)"
                    className="w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                    value={supportingUrl}
                    onChange={(e) => setSupportingUrl(e.target.value)}
                  />

                  <div className="sm:col-span-1">
                    <DocumentDropzone
                      label="Attach Document Proof (optional)"
                      description="Upload updated proof PDF or image"
                      uploadedFileName={proofDoc?.file_name}
                      onUploadSuccess={(data) => setProofDoc(data)}
                      onRemove={() => setProofDoc(null)}
                      disabled={isSendingReply}
                    />
                  </div>
                </div>

                <div className="flex justify-end pt-1">
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    isLoading={isSendingReply}
                    disabled={!replyText.trim()}
                  >
                    <Send className="h-3.5 w-3.5 mr-1" />
                    Submit Response to AI
                  </Button>
                </div>
              </form>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-end pt-5 mt-6 border-t border-hairline">
          <Button type="button" variant="ghost" onClick={onClose}>
            Close Scorecard
          </Button>
        </div>
      </div>
    </div>
  );
};
