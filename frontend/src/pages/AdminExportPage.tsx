import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Download, FileSpreadsheet, RotateCcw, Users } from 'lucide-react';
import { apiClient } from '../api/client';
import { useToast } from '../context/ToastContext';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import {
  BATCH_OPTIONS,
  BRANCH_OPTIONS,
  PROGRAM_OPTIONS,
  getBranchShortLabel,
} from '../constants/academics';
import type {
  LeaderboardDimension,
  LeaderboardResponse,
  LeaderboardStudentItem,
  PaginatedStudentsResponse,
} from '../types';

type ExportSortBy =
  'composite' | 'coding' | 'academics' | 'cgpa' | 'github' | 'leetcode' | 'innovation';

type LimitPreset = 'all' | '10' | '20' | '50' | 'custom';

interface PreviewRow {
  id: string;
  name: string;
  registration_number: string;
  program: string;
  branch: string;
  batch: number;
  cgpa: number;
  composite_score: number;
  github_score: number;
  leetcode_score: number;
  is_verified: boolean;
}

const SORT_BY_OPTIONS: Array<{ value: ExportSortBy; label: string }> = [
  { value: 'composite', label: 'Composite score' },
  { value: 'coding', label: 'Coding (GitHub + LeetCode)' },
  { value: 'academics', label: 'Academics (CGPA)' },
  { value: 'cgpa', label: 'CGPA' },
  { value: 'github', label: 'GitHub score' },
  { value: 'leetcode', label: 'LeetCode score' },
  { value: 'innovation', label: 'Innovation score' },
];

const EXPORT_PRESETS: Array<{
  id: string;
  label: string;
  program: string;
  branch: string;
  batch: string;
  minCgpa: string;
  minComposite: string;
  sortBy: ExportSortBy;
  limitPreset: LimitPreset;
  verifiedOnly: boolean;
}> = [
  {
    id: 'full',
    label: 'Full verified cohort',
    program: 'All Programs',
    branch: 'All Branches',
    batch: 'All Batches',
    minCgpa: '',
    minComposite: '',
    sortBy: 'composite',
    limitPreset: 'all',
    verifiedOnly: true,
  },
  {
    id: 'aiml-top20',
    label: 'Top 20 AIML (CGPA >= 8.0)',
    program: 'BTech',
    branch: 'AI & Machine Learning (AIML)',
    batch: 'All Batches',
    minCgpa: '8.0',
    minComposite: '',
    sortBy: 'composite',
    limitPreset: '20',
    verifiedOnly: true,
  },
  {
    id: 'cyber-top20',
    label: 'Top 20 Cybersecurity (Coding)',
    program: 'BTech',
    branch: 'Cybersecurity',
    batch: 'All Batches',
    minCgpa: '7.0',
    minComposite: '',
    sortBy: 'coding',
    limitPreset: '20',
    verifiedOnly: true,
  },
  {
    id: 'coding-top50',
    label: 'Top 50 Coding-first',
    program: 'All Programs',
    branch: 'All Branches',
    batch: 'All Batches',
    minCgpa: '',
    minComposite: '',
    sortBy: 'coding',
    limitPreset: '50',
    verifiedOnly: true,
  },
];

export const AdminExportPage: React.FC = () => {
  const { success, error } = useToast();

  const [program, setProgram] = useState('All Programs');
  const [branch, setBranch] = useState('All Branches');
  const [batch, setBatch] = useState('All Batches');
  const [minCgpa, setMinCgpa] = useState<string>('');
  const [minComposite, setMinComposite] = useState<string>('');
  const [sortBy, setSortBy] = useState<ExportSortBy>('composite');
  const [limitPreset, setLimitPreset] = useState<LimitPreset>('20');
  const [customLimit, setCustomLimit] = useState<string>('25');
  const [verifiedOnly, setVerifiedOnly] = useState(true);

  const [isExporting, setIsExporting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [previewRows, setPreviewRows] = useState<PreviewRow[]>([]);
  const [previewTotal, setPreviewTotal] = useState(0);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);

  const resolveLimit = useCallback((): number | undefined | 'invalid' => {
    if (limitPreset === 'all') return undefined;
    if (limitPreset === 'custom') {
      const parsed = parseInt(customLimit, 10);
      if (Number.isNaN(parsed) || parsed < 1 || parsed > 500) {
        return 'invalid';
      }
      return parsed;
    }
    return parseInt(limitPreset, 10);
  }, [limitPreset, customLimit]);

  const fetchPreview = useCallback(async () => {
    const resolvedLimit = resolveLimit();
    const previewSize =
      resolvedLimit === 'invalid' || resolvedLimit === undefined
        ? 25
        : Math.min(resolvedLimit, 50);

    const parsedMinCgpa = minCgpa.trim() ? parseFloat(minCgpa) : undefined;
    const parsedMinComposite = minComposite.trim()
      ? parseFloat(minComposite)
      : undefined;

    if (
      (parsedMinCgpa !== undefined &&
        (Number.isNaN(parsedMinCgpa) || parsedMinCgpa < 0 || parsedMinCgpa > 10)) ||
      (parsedMinComposite !== undefined &&
        (Number.isNaN(parsedMinComposite) ||
          parsedMinComposite < 0 ||
          parsedMinComposite > 100))
    ) {
      return;
    }

    try {
      setIsLoadingPreview(true);

      if (verifiedOnly) {
        const dimMap: Record<ExportSortBy, LeaderboardDimension> = {
          composite: 'overall',
          coding: 'coding',
          academics: 'academics',
          cgpa: 'academics',
          github: 'coding',
          leetcode: 'coding',
          innovation: 'innovation',
        };
        const params: Record<string, string | number> = {
          dimension: dimMap[sortBy],
          page: 1,
          size: previewSize,
          sort_by: sortBy,
          sort_order: 'desc',
        };
        if (program !== 'All Programs') params.program = program;
        if (branch !== 'All Branches') params.branch = branch;
        if (batch !== 'All Batches') params.batch = parseInt(batch, 10);
        if (parsedMinCgpa !== undefined) params.min_cgpa = parsedMinCgpa;

        const res = await apiClient.get<LeaderboardResponse>('/leaderboard', {
          params,
        });
        let items: LeaderboardStudentItem[] = res.data.items;
        if (parsedMinComposite !== undefined) {
          items = items.filter((it) => it.composite_score >= parsedMinComposite);
        }
        setPreviewRows(
          items.map((it) => ({
            id: it.id,
            name: it.name,
            registration_number: it.registration_number,
            program: it.program,
            branch: it.branch,
            batch: it.batch,
            cgpa: it.cgpa,
            composite_score: it.composite_score,
            github_score: it.github_score,
            leetcode_score: it.leetcode_score,
            is_verified: it.is_verified,
          }))
        );
        setPreviewTotal(
          parsedMinComposite !== undefined ? items.length : res.data.total
        );
      } else {
        const params: Record<string, string | number> = {
          page: 1,
          size: previewSize,
          skip: 0,
          limit: previewSize,
        };
        if (program !== 'All Programs') params.program = program;
        if (branch !== 'All Branches') params.branch = branch;
        if (batch !== 'All Batches') params.batch = parseInt(batch, 10);

        const res = await apiClient.get<PaginatedStudentsResponse>('/admin/students', {
          params,
        });
        let items = res.data.items;
        if (parsedMinCgpa !== undefined) {
          items = items.filter((it) => it.cgpa >= parsedMinCgpa);
        }
        if (parsedMinComposite !== undefined) {
          items = items.filter((it) => it.composite_score >= parsedMinComposite);
        }
        setPreviewRows(
          items.map((it) => ({
            id: it.id,
            name: it.name,
            registration_number: it.registration_number,
            program: it.program,
            branch: it.branch,
            batch: it.batch,
            cgpa: it.cgpa,
            composite_score: it.composite_score,
            github_score: it.github_score,
            leetcode_score: it.leetcode_score || 0,
            is_verified: it.is_verified,
          }))
        );
        setPreviewTotal(res.data.total);
      }
    } catch {
      setPreviewRows([]);
      setPreviewTotal(0);
    } finally {
      setIsLoadingPreview(false);
    }
  }, [
    program,
    branch,
    batch,
    minCgpa,
    minComposite,
    sortBy,
    verifiedOnly,
    resolveLimit,
  ]);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchPreview();
    }, 180);
    return () => clearTimeout(timer);
  }, [fetchPreview]);

  const applyPreset = (preset: (typeof EXPORT_PRESETS)[number]) => {
    setProgram(preset.program);
    setBranch(preset.branch);
    setBatch(preset.batch);
    setMinCgpa(preset.minCgpa);
    setMinComposite(preset.minComposite);
    setSortBy(preset.sortBy);
    setLimitPreset(preset.limitPreset);
    setVerifiedOnly(preset.verifiedOnly);
    setErrorMessage(null);
  };

  const handleReset = () => {
    setProgram('All Programs');
    setBranch('All Branches');
    setBatch('All Batches');
    setMinCgpa('');
    setMinComposite('');
    setSortBy('composite');
    setLimitPreset('20');
    setCustomLimit('25');
    setVerifiedOnly(true);
    setErrorMessage(null);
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
      success(`Exported ${filename}`);
    } catch (err) {
      console.error('Failed to export placement CSV:', err);
      const msg = 'Failed to generate CSV export. Check your filters and retry.';
      setErrorMessage(msg);
      error(msg);
    } finally {
      setIsExporting(false);
    }
  };

  const controlClassName =
    'w-full h-9 rounded-xs border border-hairline bg-surface px-2.5 text-[13px] text-ink transition-colors duration-150 hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20';

  const resolvedLimit = resolveLimit();
  const limitLabel =
    resolvedLimit === undefined
      ? 'all matching'
      : resolvedLimit === 'invalid'
        ? 'custom'
        : `top ${resolvedLimit}`;

  return (
    <div className="min-h-full bg-canvas-soft py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl space-y-6">
        {/* Page Header */}
        <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-hairline">
          <div>
            <Link
              to="/admin"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-muted hover:text-ink mb-2"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Back to Admin governance</span>
            </Link>
            <h1 className="text-[26px] font-bold tracking-heading-2 leading-[1.23] text-ink">
              Placement shortlist export
            </h1>
            <p className="text-sm text-ink-muted mt-1">
              Configure recruiter cutoffs, preview matching students, and download a
              clean CSV shortlist.
            </p>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <Button variant="utility" size="sm" onClick={handleReset}>
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Reset</span>
            </Button>
            <Button
              variant="primary"
              size="md"
              isLoading={isExporting}
              onClick={handleDownload}
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              <span>Download CSV</span>
            </Button>
          </div>
        </header>

        {/* Quick Recruiter Presets */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[13px] font-medium text-ink-muted mr-1">
            Quick presets:
          </span>
          {EXPORT_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => applyPreset(preset)}
              className="px-3 py-1 rounded-full text-xs font-medium border border-hairline bg-surface text-ink-secondary hover:text-ink hover:border-hairline-strong transition-colors cursor-pointer"
            >
              {preset.label}
            </button>
          ))}
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="rounded-md border border-[#fecaca] bg-[#fef2f2] px-4 py-3 text-[13px] text-[#991b1b]"
          >
            {errorMessage}
          </div>
        )}

        {/* Two-column Workspace */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left: Export Parameters */}
          <section
            aria-label="Export criteria"
            className="lg:col-span-5 rounded-lg border border-hairline bg-surface p-5 space-y-4"
          >
            <div className="flex items-center gap-2 pb-3 border-b border-hairline">
              <FileSpreadsheet className="h-4 w-4 text-primary" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">Shortlist criteria</h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label
                  htmlFor="export-program"
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5"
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
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5"
                >
                  Passing batch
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
                className="block text-[13px] font-medium text-ink-secondary mb-1.5"
              >
                Branch / specialization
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
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5"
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
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5"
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
                    <option value="custom">Custom...</option>
                  </select>
                  {limitPreset === 'custom' && (
                    <input
                      type="number"
                      min={1}
                      max={500}
                      aria-label="Custom top N limit"
                      value={customLimit}
                      onChange={(e) => setCustomLimit(e.target.value)}
                      className="w-20 h-9 rounded-xs border border-hairline bg-surface px-2 text-[13px] text-ink tabular-nums focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                    />
                  )}
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label
                  htmlFor="export-min-cgpa"
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5"
                >
                  Min CGPA
                </label>
                <input
                  id="export-min-cgpa"
                  type="number"
                  min={0}
                  max={10}
                  step={0.1}
                  placeholder="Any"
                  value={minCgpa}
                  onChange={(e) => setMinCgpa(e.target.value)}
                  className={`${controlClassName} tabular-nums`}
                />
              </div>

              <div>
                <label
                  htmlFor="export-min-composite"
                  className="block text-[13px] font-medium text-ink-secondary mb-1.5"
                >
                  Min composite score
                </label>
                <input
                  id="export-min-composite"
                  type="number"
                  min={0}
                  max={100}
                  step={1}
                  placeholder="Any"
                  value={minComposite}
                  onChange={(e) => setMinComposite(e.target.value)}
                  className={`${controlClassName} tabular-nums`}
                />
              </div>
            </div>

            <label className="flex items-center gap-2.5 pt-2 border-t border-hairline text-[13px] text-ink cursor-pointer">
              <input
                type="checkbox"
                checked={verifiedOnly}
                onChange={(e) => setVerifiedOnly(e.target.checked)}
                className="h-4 w-4 rounded-xs border-hairline accent-primary"
              />
              <span>Export verified students only (recommended)</span>
            </label>
          </section>

          {/* Right: Live Shortlist Preview */}
          <section
            aria-label="Export preview"
            className="lg:col-span-7 rounded-lg border border-hairline bg-surface overflow-hidden"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-4 border-b border-hairline">
              <div>
                <h2 className="text-sm font-semibold text-ink">
                  Shortlist preview ({limitLabel})
                </h2>
                <p className="text-xs text-ink-muted mt-0.5 tabular-nums">
                  {previewTotal} total matching student{previewTotal === 1 ? '' : 's'}
                  {minComposite.trim() ? ` · composite >= ${minComposite}` : ''}
                </p>
              </div>
              <Badge variant="sky">{sortBy}</Badge>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px] border-collapse">
                <thead className="bg-canvas-soft border-b border-hairline text-xs font-semibold text-ink-secondary">
                  <tr>
                    <th scope="col" className="py-2.5 px-4 w-14 text-center">
                      #
                    </th>
                    <th scope="col" className="py-2.5 px-4">
                      Student
                    </th>
                    <th scope="col" className="py-2.5 px-4">
                      Cohort
                    </th>
                    <th scope="col" className="py-2.5 px-4 text-right">
                      CGPA
                    </th>
                    <th scope="col" className="py-2.5 px-4 text-right">
                      Coding
                    </th>
                    <th scope="col" className="py-2.5 px-4 text-right">
                      Composite
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  {isLoadingPreview ? (
                    Array.from({ length: 5 }).map((_, idx) => (
                      <tr key={idx} className="animate-pulse">
                        <td className="py-3 px-4 text-center">
                          <div className="h-4 w-6 rounded-xs bg-canvas-soft mx-auto" />
                        </td>
                        <td className="py-3 px-4">
                          <div className="h-4 w-36 rounded-xs bg-canvas-soft" />
                        </td>
                        <td className="py-3 px-4">
                          <div className="h-4 w-24 rounded-xs bg-canvas-soft" />
                        </td>
                        <td className="py-3 px-4">
                          <div className="h-4 w-10 rounded-xs bg-canvas-soft ml-auto" />
                        </td>
                        <td className="py-3 px-4">
                          <div className="h-4 w-10 rounded-xs bg-canvas-soft ml-auto" />
                        </td>
                        <td className="py-3 px-4">
                          <div className="h-4 w-12 rounded-xs bg-canvas-soft ml-auto" />
                        </td>
                      </tr>
                    ))
                  ) : previewRows.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-12 px-6 text-center">
                        <Users
                          className="h-6 w-6 text-ink-muted mx-auto mb-2"
                          aria-hidden="true"
                        />
                        <p className="text-sm font-medium text-ink">
                          No students match these export cutoffs
                        </p>
                        <p className="text-xs text-ink-muted mt-1">
                          Try relaxing the minimum CGPA, branch, or composite score
                          threshold.
                        </p>
                      </td>
                    </tr>
                  ) : (
                    previewRows.map((row, idx) => {
                      const codingAvg = (row.github_score + row.leetcode_score) / 2;
                      return (
                        <tr key={row.id} className="hover:bg-canvas-soft/60">
                          <td className="py-2.5 px-4 text-center font-mono text-xs text-ink-muted tabular-nums">
                            {idx + 1}
                          </td>
                          <td className="py-2.5 px-4">
                            <p className="font-medium text-ink">{row.name}</p>
                            <p className="text-xs text-ink-muted tabular-nums">
                              {row.registration_number}
                            </p>
                          </td>
                          <td className="py-2.5 px-4 text-xs text-ink-secondary whitespace-nowrap">
                            {row.program} · {getBranchShortLabel(row.branch)} ·{' '}
                            {row.batch}
                          </td>
                          <td className="py-2.5 px-4 text-right tabular-nums text-ink">
                            {row.cgpa.toFixed(2)}
                          </td>
                          <td className="py-2.5 px-4 text-right tabular-nums text-ink-secondary">
                            {codingAvg.toFixed(1)}
                          </td>
                          <td className="py-2.5 px-4 text-right tabular-nums font-semibold text-primary-active">
                            {row.composite_score.toFixed(1)}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};
