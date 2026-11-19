import React, { useState } from 'react';
import { X, Download, FileSpreadsheet } from 'lucide-react';
import { apiClient } from '../../api/client';
import { Button } from '../ui/Button';

interface PlacementExportModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const PROGRAM_OPTIONS = ['All Programs', 'BTech', 'MTech', 'BCA', 'MCA', 'BSc', 'MSc'];

const BRANCH_OPTIONS = [
  'All Branches',
  'Computer Science & Engineering (CSE)',
  'Information Technology (IT)',
  'Artificial Intelligence & Data Science (AI/DS)',
  'Electronics & Communication (ECE)',
  'Mechanical Engineering (MECH)',
  'Civil Engineering (CIVIL)',
];

const BATCH_OPTIONS = [
  'All Batches',
  '2024',
  '2025',
  '2026',
  '2027',
  '2028',
  '2029',
  '2030',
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
  const [verifiedOnly, setVerifiedOnly] = useState(true);
  const [isExporting, setIsExporting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleDownload = async () => {
    try {
      setIsExporting(true);
      setErrorMessage(null);

      const params: Record<string, string | number | boolean> = {
        verified_only: verifiedOnly,
      };

      if (program !== 'All Programs') params.program = program;
      if (branch !== 'All Branches') params.branch = branch;
      if (batch !== 'All Batches') params.batch = parseInt(batch, 10);
      if (minCgpa.trim()) params.min_cgpa = parseFloat(minCgpa);
      if (minComposite.trim()) params.min_composite_score = parseFloat(minComposite);

      const response = await apiClient.get('/export/students/csv', {
        params,
        responseType: 'blob',
      });

      // Create browser blob download link
      const blob = new Blob([response.data], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;

      // Extract filename from header or fallback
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
      setErrorMessage('Failed to generate CSV export. Please check filters and retry.');
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="w-full max-w-lg rounded-2xl border border-hairline bg-surface p-6 shadow-level-3 space-y-5 animate-in zoom-in-95 duration-200">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-hairline pb-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-primary/10 text-primary border border-primary/20">
              <FileSpreadsheet className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-ink">
                Export Placement Recruitment Data
              </h3>
              <p className="text-xs text-ink-muted mt-0.5">
                Generate filtered student lists for corporate campus drives
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-lg text-ink-muted hover:text-ink hover:bg-canvas-soft transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {errorMessage && (
          <div className="rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 p-3 text-xs text-rose-700 dark:text-rose-300">
            {errorMessage}
          </div>
        )}

        {/* Filter Configuration */}
        <div className="space-y-3.5 text-xs">
          {/* Academic Program */}
          <div>
            <label className="block font-semibold text-ink-muted uppercase tracking-eyebrow text-[11px] mb-1">
              Program
            </label>
            <select
              value={program}
              onChange={(e) => setProgram(e.target.value)}
              className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            >
              {PROGRAM_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>

          {/* Engineering Branch */}
          <div>
            <label className="block font-semibold text-ink-muted uppercase tracking-eyebrow text-[11px] mb-1">
              Branch / Department
            </label>
            <select
              value={branch}
              onChange={(e) => setBranch(e.target.value)}
              className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary truncate"
            >
              {BRANCH_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>

          {/* Graduation Batch */}
          <div>
            <label className="block font-semibold text-ink-muted uppercase tracking-eyebrow text-[11px] mb-1">
              Graduation Batch
            </label>
            <select
              value={batch}
              onChange={(e) => setBatch(e.target.value)}
              className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            >
              {BATCH_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>

          {/* Sliders / Numerical Filters */}
          <div className="grid grid-cols-2 gap-3 pt-1">
            <div>
              <label className="block font-semibold text-ink-muted uppercase tracking-eyebrow text-[11px] mb-1">
                Min. CGPA Cutoff
              </label>
              <input
                type="number"
                step="0.1"
                min="0"
                max="10"
                value={minCgpa}
                onChange={(e) => setMinCgpa(e.target.value)}
                placeholder="e.g. 8.0"
                className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-ink font-mono focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block font-semibold text-ink-muted uppercase tracking-eyebrow text-[11px] mb-1">
                Min. Composite Score
              </label>
              <input
                type="number"
                step="1"
                min="0"
                max="100"
                value={minComposite}
                onChange={(e) => setMinComposite(e.target.value)}
                placeholder="e.g. 60.0"
                className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-ink font-mono focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>
          </div>

          {/* Verified Toggle */}
          <div className="flex items-center gap-2 pt-1">
            <input
              type="checkbox"
              id="verifiedOnly"
              checked={verifiedOnly}
              onChange={(e) => setVerifiedOnly(e.target.checked)}
              className="rounded border-hairline text-primary focus:ring-primary h-4 w-4"
            />
            <label
              htmlFor="verifiedOnly"
              className="font-semibold text-ink cursor-pointer"
            >
              Include Verified Students Only (Recommended)
            </label>
          </div>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-2.5 pt-4 border-t border-hairline">
          <Button variant="ghost" onClick={onClose} disabled={isExporting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            onClick={handleDownload}
            disabled={isExporting}
            className="inline-flex items-center gap-1.5"
          >
            {isExporting ? (
              <>
                <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                <span>Exporting CSV...</span>
              </>
            ) : (
              <>
                <Download className="h-4 w-4" />
                <span>Download CSV</span>
              </>
            )}
          </Button>
        </div>
      </div>
    </div>
  );
};
