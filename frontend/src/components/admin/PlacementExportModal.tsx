import React, { useEffect, useRef, useState } from 'react';
import { X, Download } from 'lucide-react';
import { apiClient } from '../../api/client';
import { Button } from '../ui/Button';
import {
  PROGRAM_OPTIONS,
  BRANCH_OPTIONS,
  BATCH_OPTIONS,
} from '../../constants/academics';

interface PlacementExportModalProps {
  isOpen: boolean;
  onClose: () => void;
}

type ExportSortBy =
  'composite' | 'coding' | 'academics' | 'cgpa' | 'github' | 'leetcode' | 'innovation';

type LimitPreset = 'all' | '10' | '20' | '50' | 'custom';

const SORT_BY_OPTIONS: Array<{ value: ExportSortBy; label: string }> = [
  { value: 'composite', label: 'Composite score' },
  { value: 'coding', label: 'Coding (GitHub + LeetCode)' },
  { value: 'academics', label: 'Academics (CGPA)' },
  { value: 'cgpa', label: 'CGPA' },
  { value: 'github', label: 'GitHub score' },
  { value: 'leetcode', label: 'LeetCode score' },
  { value: 'innovation', label: 'Innovation score' },
];

export const PlacementExportModal: React.FC<PlacementExportModalProps> = ({
  isOpen,
  onClose,
}) => {
  const [program, setProgram] = useState('All Programs');
  const [branch, setBranch] = useState('All Branches');
  const [batch, setBatch] = useState('All Batches');
  const [minCgpa, setMinCgpa] = useState<string>('7.5');
  const [minComposite, setMinComposite] = useState<string>('60.0');
  const [sortBy, setSortBy] = useState<ExportSortBy>('composite');
  const [limitPreset, setLimitPreset] = useState<LimitPreset>('all');
  const [customLimit, setCustomLimit] = useState<string>('25');
  const [verifiedOnly, setVerifiedOnly] = useState(true);
  const [isExporting, setIsExporting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const dialogRef = useRef<HTMLDialogElement>(null);
  const pressedOutsideRef = useRef(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (isOpen && !dialog.open) {
      setErrorMessage(null);
      dialog.showModal();
    } else if (!isOpen && dialog.open) {
      dialog.close();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const isPointerOutside = (e: React.PointerEvent<HTMLDialogElement>) => {
    const dialog = dialogRef.current;
    if (!dialog) return false;
    const rect = dialog.getBoundingClientRect();
    return (
      e.clientX < rect.left ||
      e.clientX > rect.right ||
      e.clientY < rect.top ||
      e.clientY > rect.bottom
    );
  };

  const resolveLimit = (): number | undefined | 'invalid' => {
    if (limitPreset === 'all') return undefined;
    if (limitPreset === 'custom') {
      const parsed = parseInt(customLimit, 10);
      if (Number.isNaN(parsed) || parsed < 1 || parsed > 500) {
        return 'invalid';
      }
      return parsed;
    }
    return parseInt(limitPreset, 10);
  };

  const handleDownload = async () => {
    setErrorMessage(null);

    if (minCgpa.trim()) {
      const parsedCgpa = parseFloat(minCgpa);
      if (Number.isNaN(parsedCgpa) || parsedCgpa < 0 || parsedCgpa > 10) {
        setErrorMessage('Minimum CGPA must be between 0.0 and 10.0.');
        return;
      }
    }

    if (minComposite.trim()) {
      const parsedComposite = parseFloat(minComposite);
      if (
        Number.isNaN(parsedComposite) ||
        parsedComposite < 0 ||
        parsedComposite > 100
      ) {
        setErrorMessage('Minimum composite score must be between 0 and 100.');
        return;
      }
    }

    const resolvedLimit = resolveLimit();
    if (resolvedLimit === 'invalid') {
      setErrorMessage('Top N limit must be a whole number between 1 and 500.');
      return;
    }

    try {
      setIsExporting(true);

      const params: Record<string, string | number | boolean> = {
        verified_only: verifiedOnly,
        sort_by: sortBy,
      };

      if (program !== 'All Programs') params.program = program;
      if (branch !== 'All Branches') params.branch = branch;
      if (batch !== 'All Batches') params.batch = parseInt(batch, 10);
      if (minCgpa.trim()) params.min_cgpa = parseFloat(minCgpa);
      if (minComposite.trim()) params.min_composite_score = parseFloat(minComposite);
      if (resolvedLimit !== undefined) params.limit = resolvedLimit;

      const response = await apiClient.get('/export/students/csv', {
        params,
        responseType: 'blob',
      });

      const blob = new Blob([response.data], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;

      const contentDisposition = response.headers['content-disposition'];
      let filename = 'placement_leaderboard_export.csv';
      if (contentDisposition) {
        const match = contentDisposition.match(/filename="?([^"]+)"?/);
        if (match && match[1]) filename = match[1];
      }

      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);

      onClose();
    } catch (err) {
      console.error('Failed to export placement CSV:', err);
      setErrorMessage('Failed to generate CSV export. Check your filters and retry.');
    } finally {
      setIsExporting(false);
    }
  };

  const controlClassName =
    'w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-sm text-ink transition-colors duration-150 hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20';

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="export-modal-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!isExporting) onClose();
      }}
      onPointerDown={(e) => {
        pressedOutsideRef.current = isPointerOutside(e);
      }}
      onPointerUp={(e) => {
        if (pressedOutsideRef.current && isPointerOutside(e) && !isExporting) {
          onClose();
        }
        pressedOutsideRef.current = false;
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-lg rounded-xl border border-hairline bg-surface p-0 text-ink shadow-level-2 overscroll-contain backdrop:bg-black/35 backdrop:overflow-hidden"
    >
      <div className="p-6 max-h-[90vh] overflow-y-auto overscroll-contain space-y-5">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-hairline pb-4">
          <div>
            <h1
              id="export-modal-title"
              className="text-lg font-semibold tracking-title text-ink"
            >
              Export placement shortlist CSV
            </h1>
            <p className="text-[13px] text-ink-muted mt-1">
              Filter, sort, and slice verified student records for recruitment drives.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isExporting}
            aria-label="Close export dialog"
            className="rounded-md p-1.5 text-ink-muted hover:text-ink hover:bg-canvas-soft transition-colors cursor-pointer"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="rounded-xs border border-[#fecaca] bg-[#fef2f2] px-3.5 py-2.5 text-[13px] text-[#991b1b]"
          >
            {errorMessage}
          </div>
        )}

        {/* Filter & Sort Configuration */}
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label
                htmlFor="export-program"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Program
              </label>
              <select
                id="export-program"
                value={program}
                onChange={(e) => setProgram(e.target.value)}
                className={controlClassName}
              >
                <option value="All Programs">All programs</option>
                {PROGRAM_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="export-batch"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Graduation batch
              </label>
              <select
                id="export-batch"
                value={batch}
                onChange={(e) => setBatch(e.target.value)}
                className={`${controlClassName} tabular-nums`}
              >
                <option value="All Batches">All batches</option>
                {BATCH_OPTIONS.map((opt) => (
                  <option key={opt} value={String(opt)}>
                    {opt}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="export-branch"
              className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
            >
              Branch / department
            </label>
            <select
              id="export-branch"
              value={branch}
              onChange={(e) => setBranch(e.target.value)}
              className={`${controlClassName} truncate`}
            >
              <option value="All Branches">All branches</option>
              {BRANCH_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label
                htmlFor="export-sort-by"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Sort by
              </label>
              <select
                id="export-sort-by"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as ExportSortBy)}
                className={controlClassName}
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
                htmlFor="export-limit-preset"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Top N limit
              </label>
              <div className="flex items-center gap-2">
                <select
                  id="export-limit-preset"
                  value={limitPreset}
                  onChange={(e) => setLimitPreset(e.target.value as LimitPreset)}
                  className={`${controlClassName} tabular-nums`}
                >
                  <option value="all">All matching</option>
                  <option value="10">Top 10</option>
                  <option value="20">Top 20</option>
                  <option value="50">Top 50</option>
                  <option value="custom">Custom count</option>
                </select>
                {limitPreset === 'custom' && (
                  <input
                    id="export-custom-limit"
                    aria-label="Custom Top N limit"
                    type="number"
                    min={1}
                    max={500}
                    step={1}
                    value={customLimit}
                    onChange={(e) => setCustomLimit(e.target.value)}
                    placeholder="25"
                    className={`${controlClassName} w-24 shrink-0 tabular-nums`}
                  />
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label
                htmlFor="export-min-cgpa"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Minimum CGPA cutoff
              </label>
              <input
                id="export-min-cgpa"
                type="number"
                step="0.1"
                min="0"
                max="10"
                value={minCgpa}
                onChange={(e) => setMinCgpa(e.target.value)}
                placeholder="e.g. 8.0"
                className={`${controlClassName} tabular-nums`}
              />
            </div>

            <div>
              <label
                htmlFor="export-min-composite"
                className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
              >
                Minimum composite score
              </label>
              <input
                id="export-min-composite"
                type="number"
                step="1"
                min="0"
                max="100"
                value={minComposite}
                onChange={(e) => setMinComposite(e.target.value)}
                placeholder="e.g. 60.0"
                className={`${controlClassName} tabular-nums`}
              />
            </div>
          </div>

          <div className="flex items-center gap-2.5 pt-1">
            <input
              type="checkbox"
              id="export-verified-only"
              checked={verifiedOnly}
              onChange={(e) => setVerifiedOnly(e.target.checked)}
              className="h-4 w-4 rounded-xs border-hairline accent-primary cursor-pointer"
            />
            <label
              htmlFor="export-verified-only"
              className="text-[13px] font-medium text-ink cursor-pointer"
            >
              Include verified students only (recommended)
            </label>
          </div>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-2.5 pt-4 border-t border-hairline">
          <Button
            type="button"
            variant="ghost"
            onClick={onClose}
            disabled={isExporting}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="primary"
            onClick={handleDownload}
            isLoading={isExporting}
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>Download CSV</span>
          </Button>
        </div>
      </div>
    </dialog>
  );
};
