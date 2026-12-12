import React, { useState, useEffect, useCallback } from 'react';
import {
  ShieldAlert,
  CheckCircle,
  XCircle,
  HelpCircle,
  ExternalLink,
  FileText,
  RefreshCw,
  Search,
  MessageSquare,
  Bot,
  X,
  AlertTriangle,
  ShieldCheck,
  Link2,
  QrCode,
} from 'lucide-react';
import type {
  DocumentForensicsMetadata,
  ExtractedMetadata,
  TriageItem,
  VerificationStatus,
} from '../../types';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { API_BASE_URL, apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';

const TRIAGE_FILTER_OPTIONS = [
  { value: 'ALL', label: 'All Quarantined' },
  { value: 'FLAGGED_FOR_REVIEW', label: 'Flagged for Review' },
  { value: 'NEEDS_CLARIFICATION', label: 'Needs Clarification' },
  { value: 'PENDING', label: 'Pending' },
] as const;

const DETAIL_ACRONYMS: Record<string, string> = {
  url: 'URL',
  doi: 'DOI',
  github: 'GitHub',
  ai: 'AI',
  id: 'ID',
  cgpa: 'CGPA',
  lor: 'LOR',
  ctc: 'CTC',
  qr: 'QR',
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

const SKIPPED_DETAIL_KEYS = new Set(['entry_type', 'proof_stage', 'lor_document_path']);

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

function renderTriageForensics(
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
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold text-ink text-[11px]">{label}</span>
        {riskScore !== null && riskMeta && (
          <span
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border text-[11px] font-semibold tabular-nums ${riskMeta.className}`}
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
          <span>No forensic flags raised.</span>
        </p>
      )}

      {urls.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="inline-flex items-center gap-1 font-semibold text-ink-muted">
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
                className="text-primary hover:underline font-mono truncate max-w-xs"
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
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="inline-flex items-center gap-1 font-semibold text-ink-muted">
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
                className="text-primary hover:underline font-mono truncate max-w-xs"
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

const DETAIL_MINOR_WORDS = new Set(['or', 'of', 'and', 'in', 'for', 'to', 'the']);

function formatDetailLabel(key: string): string {
  return key
    .split('_')
    .filter(Boolean)
    .map((word, index) => {
      const lower = word.toLowerCase();
      if (DETAIL_ACRONYMS[lower]) {
        return DETAIL_ACRONYMS[lower];
      }
      if (index > 0 && DETAIL_MINOR_WORDS.has(lower)) {
        return lower;
      }
      return lower.charAt(0).toUpperCase() + lower.slice(1);
    })
    .join(' ');
}

function formatDetailValue(val: unknown): string {
  if (Array.isArray(val)) {
    return val.map((v) => String(v)).join(', ');
  }
  if (typeof val === 'object' && val !== null) {
    return JSON.stringify(val);
  }
  return String(val);
}

interface FailedEvaluationJob {
  failed_msg_id: string;
  achievement_type?: string;
  achievement_id?: string;
  student_id?: string;
  failed_at?: string;
  error?: { message?: string; type?: string };
}

export const AdminTriageQueueTab: React.FC = () => {
  const { success, error } = useToast();
  const [items, setItems] = useState<TriageItem[]>([]);
  const [failedJobs, setFailedJobs] = useState<FailedEvaluationJob[]>([]);
  const [isRetryingFailed, setIsRetryingFailed] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  // Action modal state
  const [activeItem, setActiveItem] = useState<TriageItem | null>(null);
  const [actionType, setActionType] = useState<
    'APPROVE' | 'REQUEST_CLARIFICATION' | 'REJECT' | null
  >(null);
  const [actionNotes, setActionNotes] = useState('');
  const [scoreOverride, setScoreOverride] = useState<string>('');
  const [isSubmittingAction, setIsSubmittingAction] = useState(false);

  const fetchTriageQueue = useCallback(async () => {
    setIsLoading(true);
    try {
      const params: Record<string, string> = {};
      if (statusFilter !== 'ALL') {
        params.status_filter = statusFilter;
      }
      const [triageRes, failedRes] = await Promise.all([
        apiClient.get<TriageItem[]>('/admin/triage/queue', { params }),
        apiClient
          .get<{ count: number; items: FailedEvaluationJob[] }>(
            '/admin/evaluations/failed'
          )
          .catch(() => ({ data: { count: 0, items: [] } })),
      ]);
      setItems(triageRes.data);
      setFailedJobs(failedRes.data.items || []);
    } catch {
      error('Failed to load triage queue.');
    } finally {
      setIsLoading(false);
    }
  }, [statusFilter, error]);

  useEffect(() => {
    fetchTriageQueue();
  }, [fetchTriageQueue]);

  const handleRetryFailedJobs = async () => {
    setIsRetryingFailed(true);
    try {
      const res = await apiClient.post<{ requeued_count: number }>(
        '/admin/evaluations/retry-failed'
      );
      success(`Requeued ${res.data.requeued_count} failed AI evaluation job(s).`);
      await fetchTriageQueue();
    } catch {
      error('Failed to replay queued evaluation jobs.');
    } finally {
      setIsRetryingFailed(false);
    }
  };

  const handleOpenAction = (
    item: TriageItem,
    type: 'APPROVE' | 'REQUEST_CLARIFICATION' | 'REJECT'
  ) => {
    setActiveItem(item);
    setActionType(type);
    setActionNotes('');
    setScoreOverride(
      item.score_awarded !== null && item.score_awarded !== undefined
        ? item.score_awarded.toString()
        : '25'
    );
  };

  const handleExecuteAction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeItem || !actionType) return;

    setIsSubmittingAction(true);
    try {
      const payload: Record<string, unknown> = {
        action: actionType,
        notes: actionNotes.trim() || null,
      };

      if (actionType === 'APPROVE' && scoreOverride) {
        payload.score_override = parseFloat(scoreOverride);
      }
      if (actionType === 'REQUEST_CLARIFICATION') {
        payload.clarification_prompt = actionNotes.trim();
      }

      const pluralCategory = `${activeItem.achievement_type}s`;
      await apiClient.post(
        `/admin/triage/${pluralCategory}/${activeItem.id}/action`,
        payload
      );

      success(`Successfully executed ${actionType} on submission.`);
      setActiveItem(null);
      setActionType(null);
      fetchTriageQueue();
    } catch {
      error(`Failed to execute ${actionType} action.`);
    } finally {
      setIsSubmittingAction(false);
    }
  };

  const filteredItems = items.filter((item) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      item.title.toLowerCase().includes(q) ||
      item.student_name.toLowerCase().includes(q) ||
      item.registration_number.toLowerCase().includes(q) ||
      item.achievement_type.toLowerCase().includes(q)
    );
  });

  const getStatusBadge = (status: VerificationStatus) => {
    switch (status) {
      case 'FLAGGED_FOR_REVIEW':
        return (
          <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-500/10 text-amber-700 border border-amber-500/20">
            <AlertTriangle className="h-3 w-3 mr-1" />
            Flagged for Review
          </span>
        );
      case 'NEEDS_CLARIFICATION':
        return (
          <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-sky-500/10 text-sky-600 border border-sky-500/20">
            <HelpCircle className="h-3 w-3 mr-1" />
            Needs Clarification
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-canvas-soft text-ink-muted border border-hairline">
            {status}
          </span>
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Controls Bar */}
      <div className="p-4 rounded-xl border border-hairline bg-surface shadow-level-1 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {TRIAGE_FILTER_OPTIONS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              onClick={() => setStatusFilter(value)}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all cursor-pointer ${
                statusFilter === value
                  ? 'bg-ink text-surface shadow-xs'
                  : 'bg-canvas-soft text-ink-muted hover:text-ink border border-hairline'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex items-center space-x-2">
          <div className="relative flex-1 sm:w-64">
            <Search className="h-3.5 w-3.5 text-ink-muted absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search by student, title, reg..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full rounded-xs border border-hairline bg-surface pl-8 pr-3 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
          <Button
            variant="utility"
            size="sm"
            type="button"
            onClick={fetchTriageQueue}
            isLoading={isLoading}
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Failed Evaluation Replay Banner */}
      {failedJobs.length > 0 && (
        <div className="p-4 rounded-xl border border-amber-500/30 bg-amber-500/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start space-x-3">
            <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-amber-900">
                {failedJobs.length} AI evaluation job
                {failedJobs.length === 1 ? '' : 's'} failed during LLM outage
              </p>
              <p className="text-xs text-amber-800 mt-0.5">
                These submissions were held in the dead-letter queue instead of being
                auto-graded or marked with a synthetic score.
              </p>
            </div>
          </div>
          <Button
            variant="primary"
            size="sm"
            type="button"
            onClick={handleRetryFailedJobs}
            isLoading={isRetryingFailed}
            className="shrink-0"
          >
            <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
            Retry Failed Jobs ({failedJobs.length})
          </Button>
        </div>
      )}

      {/* Triage Feed */}
      {isLoading ? (
        <div className="p-12 text-center rounded-xl border border-hairline bg-surface text-ink-muted">
          <div className="flex items-center justify-center space-x-2">
            <RefreshCw className="h-4 w-4 animate-spin text-primary" />
            <span className="text-sm">Fetching quarantined submissions...</span>
          </div>
        </div>
      ) : filteredItems.length === 0 ? (
        <div className="p-12 text-center rounded-xl border border-dashed border-hairline bg-surface">
          <ShieldAlert className="h-8 w-8 text-emerald-500 mx-auto mb-2 opacity-80" />
          <p className="text-sm font-semibold text-ink">Triage Queue is Clean!</p>
          <p className="text-xs text-ink-muted mt-1">
            No submissions currently flagged for review or requiring intervention.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredItems.map((item) => {
            const evalData = item.ai_evaluation || {};
            const fraudFlag = (evalData.fraud_flag as boolean) || false;
            const fraudReason = (evalData.fraud_reason as string) || null;
            const justification =
              (evalData.technical_justification as string) ||
              (evalData.justification as string) ||
              null;
            const confidence =
              item.confidence_score !== null && item.confidence_score !== undefined
                ? Math.round(item.confidence_score * 100)
                : null;
            const extractedMetadata =
              (evalData.extracted_metadata as ExtractedMetadata | undefined) || null;
            const forensics = extractedMetadata?.forensics || null;
            const lorForensics = extractedMetadata?.lor_forensics || null;
            const unpaidCapApplied = Boolean(extractedMetadata?.unpaid_cap_applied);
            const offerLetterOnlyHold = Boolean(
              extractedMetadata?.offer_letter_only_hold
            );
            const lorVerified = Boolean(extractedMetadata?.lor_verified);
            const entryType =
              typeof item.details.entry_type === 'string'
                ? item.details.entry_type
                : null;
            const proofStage =
              typeof item.details.proof_stage === 'string'
                ? item.details.proof_stage
                : null;
            const lorDocumentPath =
              typeof item.details.lor_document_path === 'string'
                ? item.details.lor_document_path
                : null;

            return (
              <div
                key={item.id}
                className="p-5 rounded-xl border border-hairline bg-surface shadow-level-1 hover:border-hairline-strong transition-all space-y-4"
              >
                {/* Header row */}
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 pb-3 border-b border-hairline">
                  <div>
                    <div className="flex items-center space-x-2">
                      <span className="text-xs font-semibold uppercase tracking-eyebrow text-primary">
                        {item.achievement_type}
                      </span>
                      <span className="text-hairline">•</span>
                      <h4 className="text-base font-bold text-ink">{item.title}</h4>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 mt-1 text-xs text-ink-muted">
                      <span>
                        Student:{' '}
                        <span className="font-semibold text-ink">
                          {item.student_name}
                        </span>
                      </span>
                      <span>({item.registration_number})</span>
                      <span className="text-hairline">•</span>
                      <span>
                        Submitted: {new Date(item.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {entryType && (
                      <Badge variant={entryType === 'job_offer' ? 'indigo' : 'sky'}>
                        {ENTRY_TYPE_LABELS[entryType] || entryType}
                      </Badge>
                    )}
                    {proofStage && (
                      <Badge variant="default">
                        {PROOF_STAGE_LABELS[proofStage] || proofStage}
                      </Badge>
                    )}
                    {offerLetterOnlyHold && (
                      <Badge variant="orange">Offer-Letter Hold</Badge>
                    )}
                    {unpaidCapApplied && (
                      <Badge variant="brown">Unpaid Cap (5–6 pts)</Badge>
                    )}
                    {lorVerified && <Badge variant="green">LOR Verified</Badge>}
                    {getStatusBadge(item.verification_status)}
                    {confidence !== null && (
                      <span className="text-xs text-ink-muted font-medium">
                        {confidence}% AI Confidence
                      </span>
                    )}
                  </div>
                </div>

                {/* Fraud / Plagiarism Warning Box */}
                {fraudFlag && (
                  <div className="flex items-start space-x-2.5 p-3 rounded-lg border border-red-500/30 bg-red-500/10 text-red-700 text-xs">
                    <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5 text-red-600" />
                    <div>
                      <p className="font-bold">Fraud / Plagiarism Alert</p>
                      <p className="mt-0.5">
                        {fraudReason ||
                          'Discrepancy detected between student identity and credential proof metadata.'}
                      </p>
                    </div>
                  </div>
                )}

                {/* AI Justification & Metadata */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div className="md:col-span-2 space-y-2">
                    {justification && (
                      <div className="p-3 rounded-lg bg-canvas-soft border border-hairline">
                        <div className="flex items-center space-x-1.5 font-semibold text-ink mb-1">
                          <Bot className="h-3.5 w-3.5 text-primary" />
                          <span>AI Assessment Justification</span>
                        </div>
                        <p className="text-ink-secondary leading-relaxed">
                          {justification}
                        </p>
                      </div>
                    )}

                    {/* Forensics Signals */}
                    {(forensics || lorForensics) && (
                      <div className="p-3 rounded-lg bg-canvas-soft border border-hairline space-y-2">
                        <div className="flex items-center space-x-1.5 font-semibold text-ink">
                          <ShieldCheck className="h-3.5 w-3.5 text-primary" />
                          <span>Document Forensics</span>
                        </div>
                        {forensics && renderTriageForensics('Primary Proof', forensics)}
                        {lorForensics && (
                          <div className="pt-2 border-t border-hairline">
                            {renderTriageForensics('LOR Document', lorForensics)}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Metadata details */}
                    <div className="flex flex-wrap gap-2 text-ink-muted">
                      {Object.entries(item.details).map(([key, val]) => {
                        if (
                          SKIPPED_DETAIL_KEYS.has(key) ||
                          val === null ||
                          val === undefined ||
                          val === '' ||
                          (Array.isArray(val) && val.length === 0)
                        ) {
                          return null;
                        }
                        return (
                          <span
                            key={key}
                            className="inline-flex items-center px-2.5 py-1 rounded bg-canvas-soft border border-hairline text-[11px] text-ink-secondary"
                          >
                            <span className="font-semibold text-ink-muted mr-1.5">
                              {formatDetailLabel(key)}:
                            </span>
                            <span>{formatDetailValue(val)}</span>
                          </span>
                        );
                      })}
                    </div>
                  </div>

                  {/* Supporting proof & document */}
                  <div className="p-3 rounded-lg bg-canvas-soft border border-hairline space-y-2">
                    <p className="font-semibold text-ink uppercase tracking-eyebrow text-[11px]">
                      Submitted Proof
                    </p>
                    {item.document_path ? (
                      <div className="flex items-center justify-between p-2 rounded bg-surface border border-hairline">
                        <div className="flex items-center space-x-2 overflow-hidden">
                          <FileText className="h-4 w-4 text-primary shrink-0" />
                          <span className="text-xs truncate font-medium text-ink">
                            Certificate / Document
                          </span>
                        </div>
                        <a
                          href={`${API_BASE_URL}/api/v1/uploads/document/${item.student_id}/${item.document_path.split('/').pop()}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-primary hover:underline font-semibold flex items-center space-x-1 shrink-0 ml-2"
                        >
                          <span>Open</span>
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    ) : (
                      <p className="text-[11px] text-ink-muted italic">
                        No physical document proof attached.
                      </p>
                    )}

                    {lorDocumentPath && (
                      <div className="flex items-center justify-between p-2 rounded bg-surface border border-hairline">
                        <div className="flex items-center space-x-2 overflow-hidden">
                          <FileText className="h-4 w-4 text-emerald-600 shrink-0" />
                          <span className="text-xs truncate font-medium text-ink">
                            Letter of Recommendation
                          </span>
                        </div>
                        <a
                          href={`${API_BASE_URL}/api/v1/uploads/document/${item.student_id}/${lorDocumentPath.split('/').pop()}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-primary hover:underline font-semibold flex items-center space-x-1 shrink-0 ml-2"
                        >
                          <span>Open</span>
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    )}

                    {item.clarifications && item.clarifications.length > 0 && (
                      <div className="pt-2 border-t border-hairline">
                        <div className="flex items-center space-x-1 font-semibold text-[11px] text-ink mb-1">
                          <MessageSquare className="h-3.5 w-3.5 text-primary" />
                          <span>
                            Clarification History ({item.clarifications.length})
                          </span>
                        </div>
                        <div className="space-y-1.5 max-h-32 overflow-y-auto pr-1">
                          {item.clarifications.map((c) => (
                            <div
                              key={c.id}
                              className="p-1.5 rounded bg-surface border border-hairline text-[11px]"
                            >
                              <span className="font-semibold text-ink-secondary">
                                {c.sender}:{' '}
                              </span>
                              <span>{c.message}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>

                {/* 1-Click Action Buttons */}
                <div className="flex flex-wrap items-center justify-end gap-2.5 pt-3 border-t border-hairline">
                  <Button
                    variant="ghost"
                    size="sm"
                    type="button"
                    className="text-red-600 hover:text-red-700 hover:bg-red-500/10"
                    onClick={() => handleOpenAction(item, 'REJECT')}
                  >
                    <XCircle className="h-3.5 w-3.5 mr-1" />
                    Reject Submission
                  </Button>
                  <Button
                    variant="utility"
                    size="sm"
                    type="button"
                    onClick={() => handleOpenAction(item, 'REQUEST_CLARIFICATION')}
                  >
                    <HelpCircle className="h-3.5 w-3.5 mr-1" />
                    Request Clarification
                  </Button>
                  <Button
                    variant="primary"
                    size="sm"
                    type="button"
                    onClick={() => handleOpenAction(item, 'APPROVE')}
                  >
                    <CheckCircle className="h-3.5 w-3.5 mr-1" />
                    Approve & Award Score
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Action Execution Modal */}
      {activeItem && actionType && (
        <div
          onClick={() => !isSubmittingAction && setActionType(null)}
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/40 backdrop-blur-xs overscroll-contain animate-in fade-in"
          role="dialog"
          aria-modal="true"
        >
          <div
            className="w-full max-w-md rounded-xl border border-hairline bg-surface p-6 shadow-level-2 space-y-4 overscroll-contain"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-hairline">
              <div>
                <h3 className="text-base font-bold text-ink">
                  {actionType === 'APPROVE' && 'Approve Achievement'}
                  {actionType === 'REQUEST_CLARIFICATION' &&
                    'Request Student Clarification'}
                  {actionType === 'REJECT' && 'Reject Achievement'}
                </h3>
                <p className="text-xs text-ink-muted">
                  Target: {activeItem.title} ({activeItem.student_name})
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActionType(null)}
                className="text-ink-muted hover:text-ink p-1 rounded-md"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleExecuteAction} className="space-y-4">
              {actionType === 'APPROVE' && (
                <div>
                  <label className="block text-xs font-semibold text-ink-secondary mb-1 uppercase tracking-eyebrow">
                    Points to Award
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    required
                    value={scoreOverride}
                    onChange={(e) => setScoreOverride(e.target.value)}
                    className="w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  />
                  <p className="text-[11px] text-ink-muted mt-1">
                    Award points will recalculate the student composite score in real
                    time.
                  </p>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-ink-secondary mb-1 uppercase tracking-eyebrow">
                  {actionType === 'REQUEST_CLARIFICATION'
                    ? 'Inquiry Message to Student'
                    : 'Administrative Notes (optional)'}
                </label>
                <textarea
                  rows={3}
                  required={actionType === 'REQUEST_CLARIFICATION'}
                  placeholder={
                    actionType === 'REQUEST_CLARIFICATION'
                      ? 'Specify what additional proof is required...'
                      : 'Audit reason or inspection note...'
                  }
                  value={actionNotes}
                  onChange={(e) => setActionNotes(e.target.value)}
                  className="w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </div>

              <div className="flex justify-end space-x-2 pt-3 border-t border-hairline">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setActionType(null)}
                  disabled={isSubmittingAction}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant={actionType === 'REJECT' ? 'danger' : 'primary'}
                  size="sm"
                  isLoading={isSubmittingAction}
                >
                  Confirm {actionType.replace(/_/g, ' ')}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
