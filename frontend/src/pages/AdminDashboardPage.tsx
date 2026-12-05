import React, { useEffect, useState, useCallback } from 'react';
import {
  Search,
  CheckCircle,
  Clock,
  Eye,
  Trash2,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Users,
  Sliders,
  BarChart3,
  FileSpreadsheet,
  ShieldAlert,
  RotateCcw,
} from 'lucide-react';
import { apiClient } from '../api/client';
import type { StudentProfile, PaginatedStudentsResponse } from '../types';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { useToast } from '../context/ToastContext';
import { StudentInspectionModal } from '../components/admin/StudentInspectionModal';
import { ScoringFormulaTab } from '../components/admin/ScoringFormulaTab';
import { AnalyticsDashboardTab } from '../components/admin/AnalyticsDashboardTab';
import { PlacementExportModal } from '../components/admin/PlacementExportModal';
import { AdminTriageQueueTab } from '../components/admin/AdminTriageQueueTab';
import {
  PROGRAM_OPTIONS,
  BRANCH_OPTIONS,
  BATCH_OPTIONS,
  getBranchShortLabel,
} from '../constants/academics';

type AdminTab = 'directory' | 'scoring' | 'analytics' | 'triage';

const ADMIN_TABS: Array<{ key: AdminTab; label: string }> = [
  { key: 'directory', label: 'Student directory' },
  { key: 'scoring', label: 'Scoring formula' },
  { key: 'analytics', label: 'Analytics & insights' },
  { key: 'triage', label: 'AI triage queue' },
];

export const AdminDashboardPage: React.FC = () => {
  const { success, error } = useToast();
  const [activeTab, setActiveTab] = useState<AdminTab>('directory');
  const [isExportModalOpen, setIsExportModalOpen] = useState(false);
  const [students, setStudents] = useState<StudentProfile[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [totalPages, setTotalPages] = useState(1);

  const [search, setSearch] = useState('');
  const [program, setProgram] = useState('All Programs');
  const [branch, setBranch] = useState('All Branches');
  const [batch, setBatch] = useState('All Batches');
  const [verificationStatus, setVerificationStatus] = useState('All');
  const [isLoading, setIsLoading] = useState(false);

  const [selectedStudentId, setSelectedStudentId] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const fetchStudents = useCallback(async () => {
    setIsLoading(true);
    try {
      const params: Record<string, string | number | boolean> = {
        page,
        size: pageSize,
        skip: (page - 1) * pageSize,
        limit: pageSize,
      };

      if (search.trim()) params.search = search.trim();
      if (program !== 'All Programs') params.program = program;
      if (branch !== 'All Branches') params.branch = branch;
      if (batch !== 'All Batches') params.batch = parseInt(batch, 10);
      if (verificationStatus === 'Verified') params.is_verified = true;
      if (verificationStatus === 'Pending') params.is_verified = false;

      const res = await apiClient.get<PaginatedStudentsResponse>('/admin/students', {
        params,
      });
      setStudents(res.data.items);
      setTotal(res.data.total);
      setTotalPages(res.data.pages || Math.ceil(res.data.total / pageSize) || 1);
    } catch {
      error('Failed to load students.');
    } finally {
      setIsLoading(false);
    }
  }, [page, pageSize, search, program, branch, batch, verificationStatus, error]);

  useEffect(() => {
    fetchStudents();
  }, [fetchStudents]);

  const handleToggleVerify = async (student: StudentProfile) => {
    setTogglingId(student.id);
    const nextStatus = !student.is_verified;
    try {
      await apiClient.patch(`/admin/students/${student.id}/verify`, {
        is_verified: nextStatus,
      });
      success(`Updated verification status for ${student.name}.`);
      setStudents((prev) =>
        prev.map((s) => (s.id === student.id ? { ...s, is_verified: nextStatus } : s))
      );
    } catch {
      error('Failed to update verification status.');
    } finally {
      setTogglingId(null);
    }
  };

  const handleDelete = async (student: StudentProfile) => {
    const regDisplay = student.registration_number;
    if (
      !window.confirm(
        `Delete ${student.name} (${regDisplay})? This action cannot be undone.`
      )
    ) {
      return;
    }

    try {
      await apiClient.delete(`/admin/students/${student.id}`);
      success(`Student ${student.name} deleted.`);
      fetchStudents();
    } catch {
      error('Failed to delete student.');
    }
  };

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const keys = ADMIN_TABS.map((t) => t.key);
    const currentIndex = keys.indexOf(activeTab);
    let nextIndex = -1;

    if (e.key === 'ArrowRight') {
      nextIndex = (currentIndex + 1) % keys.length;
    } else if (e.key === 'ArrowLeft') {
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
      const nextBtn = document.getElementById(`admin-tab-${nextKey}`);
      nextBtn?.focus();
      nextBtn?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    }
  };

  const hasActiveFilters =
    Boolean(search.trim()) ||
    program !== 'All Programs' ||
    branch !== 'All Branches' ||
    batch !== 'All Batches' ||
    verificationStatus !== 'All';

  const handleResetFilters = () => {
    setSearch('');
    setProgram('All Programs');
    setBranch('All Branches');
    setBatch('All Batches');
    setVerificationStatus('All');
    setPage(1);
  };

  const fieldClassName =
    'w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-[13px] text-ink transition-colors duration-150 hover:border-[#cfccc7] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20';

  return (
    <div className="min-h-[calc(100vh-3.5rem)] bg-canvas-soft py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        {/* Header */}
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-6 border-b border-hairline">
          <div>
            <h1 className="text-[26px] font-bold tracking-heading-2 leading-[1.23] text-ink">
              Admin student governance
            </h1>
            <p className="text-sm text-ink-muted mt-1">
              Verify credentials, inspect portfolio proofs, manage scoring weights, and
              export shortlists.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              variant="primary"
              size="sm"
              onClick={() => setIsExportModalOpen(true)}
            >
              <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Export placement CSV</span>
            </Button>
            <Button
              variant="utility"
              size="sm"
              onClick={fetchStudents}
              isLoading={isLoading}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Refresh</span>
            </Button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div
          role="tablist"
          aria-label="Admin workspace sections"
          onKeyDown={handleTabKeyDown}
          className="flex items-center gap-1 overflow-x-auto border-b border-hairline mt-6"
        >
          {ADMIN_TABS.map((tab) => {
            const isSelected = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                role="tab"
                id={`admin-tab-${tab.key}`}
                aria-selected={isSelected}
                tabIndex={isSelected ? 0 : -1}
                onClick={() => setActiveTab(tab.key)}
                className={`relative flex items-center gap-2 px-4 py-2.5 text-sm font-medium whitespace-nowrap shrink-0 transition-colors duration-150 cursor-pointer ${
                  isSelected
                    ? 'text-primary font-semibold after:absolute after:inset-x-0 after:bottom-0 after:border-b-2 after:border-primary'
                    : 'text-ink-secondary hover:text-ink'
                }`}
              >
                {tab.key === 'directory' && (
                  <Users className="h-4 w-4" aria-hidden="true" />
                )}
                {tab.key === 'scoring' && (
                  <Sliders className="h-4 w-4" aria-hidden="true" />
                )}
                {tab.key === 'analytics' && (
                  <BarChart3 className="h-4 w-4" aria-hidden="true" />
                )}
                {tab.key === 'triage' && (
                  <ShieldAlert className="h-4 w-4" aria-hidden="true" />
                )}
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {activeTab === 'triage' ? (
          <div className="mt-6">
            <AdminTriageQueueTab />
          </div>
        ) : activeTab === 'scoring' ? (
          <div className="mt-6">
            <ScoringFormulaTab />
          </div>
        ) : activeTab === 'analytics' ? (
          <div className="mt-6">
            <AnalyticsDashboardTab />
          </div>
        ) : (
          <>
            {/* Filters Bar */}
            <search>
              <div className="mt-6 p-4 rounded-lg border border-hairline bg-surface">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                  <div>
                    <label
                      htmlFor="admin-filter-search"
                      className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                    >
                      Search students
                    </label>
                    <div className="relative">
                      <Search
                        className="h-3.5 w-3.5 text-ink-muted absolute left-2.5 top-2.5 pointer-events-none"
                        aria-hidden="true"
                      />
                      <input
                        id="admin-filter-search"
                        type="search"
                        placeholder="Name or reg. no..."
                        value={search}
                        onChange={(e) => {
                          setSearch(e.target.value);
                          setPage(1);
                        }}
                        className={`${fieldClassName} pl-8`}
                      />
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="admin-filter-program"
                      className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                    >
                      Program
                    </label>
                    <select
                      id="admin-filter-program"
                      value={program}
                      onChange={(e) => {
                        setProgram(e.target.value);
                        setPage(1);
                      }}
                      className={fieldClassName}
                    >
                      <option value="All Programs">All programs</option>
                      {PROGRAM_OPTIONS.map((p) => (
                        <option key={p} value={p}>
                          {p}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="admin-filter-branch"
                      className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                    >
                      Branch
                    </label>
                    <select
                      id="admin-filter-branch"
                      value={branch}
                      onChange={(e) => {
                        setBranch(e.target.value);
                        setPage(1);
                      }}
                      className={`${fieldClassName} truncate`}
                    >
                      <option value="All Branches">All branches</option>
                      {BRANCH_OPTIONS.map((b) => (
                        <option key={b} value={b}>
                          {b}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="admin-filter-batch"
                      className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                    >
                      Batch (passing year)
                    </label>
                    <select
                      id="admin-filter-batch"
                      value={batch}
                      onChange={(e) => {
                        setBatch(e.target.value);
                        setPage(1);
                      }}
                      className={`${fieldClassName} tabular-nums`}
                    >
                      <option value="All Batches">All batches</option>
                      {BATCH_OPTIONS.map((b) => (
                        <option key={b} value={String(b)}>
                          {b}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="admin-filter-status"
                      className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
                    >
                      Verification status
                    </label>
                    <select
                      id="admin-filter-status"
                      value={verificationStatus}
                      onChange={(e) => {
                        setVerificationStatus(e.target.value);
                        setPage(1);
                      }}
                      className={fieldClassName}
                    >
                      <option value="All">All statuses</option>
                      <option value="Verified">Verified only (ranked)</option>
                      <option value="Pending">Pending review (unranked)</option>
                    </select>
                  </div>
                </div>

                {hasActiveFilters && (
                  <div className="mt-3 pt-3 border-t border-hairline flex items-center justify-between text-xs text-ink-muted">
                    <span className="tabular-nums">
                      {total} matching {total === 1 ? 'student' : 'students'}
                    </span>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={handleResetFilters}
                    >
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Reset filters</span>
                    </Button>
                  </div>
                )}
              </div>
            </search>

            {/* Directory Table */}
            <div className="mt-5 rounded-lg border border-hairline bg-surface overflow-hidden">
              <div
                tabIndex={0}
                role="region"
                aria-label="Student directory"
                className="overflow-x-auto"
              >
                <table className="w-full text-left border-collapse">
                  <thead className="bg-canvas-soft border-b border-hairline text-[13px] text-ink-secondary">
                    <tr>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold whitespace-nowrap"
                      >
                        Student
                      </th>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold whitespace-nowrap"
                      >
                        Reg. no.
                      </th>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold whitespace-nowrap"
                      >
                        Program
                      </th>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold whitespace-nowrap"
                      >
                        Branch
                      </th>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold whitespace-nowrap"
                      >
                        Batch
                      </th>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold text-right whitespace-nowrap"
                      >
                        CGPA
                      </th>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold text-right whitespace-nowrap"
                      >
                        Score
                      </th>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold text-center whitespace-nowrap"
                      >
                        Status
                      </th>
                      <th
                        scope="col"
                        className="py-3 px-4 font-semibold text-right whitespace-nowrap"
                      >
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-hairline text-[13px]">
                    {isLoading ? (
                      <tr>
                        <td colSpan={9} className="py-12 text-center text-ink-muted">
                          <div className="inline-flex items-center gap-2">
                            <div className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent" />
                            <span>Loading student records...</span>
                          </div>
                        </td>
                      </tr>
                    ) : students.length === 0 ? (
                      <tr>
                        <td colSpan={9} className="py-12 text-center text-ink-muted">
                          <p>No students match the selected filters.</p>
                          {hasActiveFilters && (
                            <Button
                              type="button"
                              variant="utility"
                              size="sm"
                              onClick={handleResetFilters}
                              className="mt-3"
                            >
                              Clear filters
                            </Button>
                          )}
                        </td>
                      </tr>
                    ) : (
                      students.map((s) => (
                        <tr
                          key={s.id}
                          className="hover:bg-canvas-soft/60 transition-colors duration-150"
                        >
                          <th scope="row" className="py-3 px-4 font-medium text-ink">
                            <span>{s.name}</span>
                            {s.github_username && (
                              <span className="block text-xs text-ink-muted font-normal">
                                @{s.github_username}
                              </span>
                            )}
                          </th>
                          <td className="py-3 px-4 tabular-nums text-ink-secondary font-medium whitespace-nowrap">
                            {s.registration_number}
                          </td>
                          <td className="py-3 px-4 text-ink-secondary whitespace-nowrap">
                            {s.program || 'BTech'}
                          </td>
                          <td
                            className="py-3 px-4 text-ink-secondary whitespace-nowrap"
                            title={s.branch}
                          >
                            {getBranchShortLabel(s.branch)}
                          </td>
                          <td className="py-3 px-4 tabular-nums text-ink-secondary whitespace-nowrap">
                            {s.batch || 2028}
                          </td>
                          <td className="py-3 px-4 text-right tabular-nums font-medium text-ink whitespace-nowrap">
                            {s.cgpa.toFixed(2)}
                          </td>
                          <td className="py-3 px-4 text-right tabular-nums font-semibold text-primary whitespace-nowrap">
                            {s.composite_score.toFixed(1)}
                          </td>
                          <td className="py-3 px-4 text-center whitespace-nowrap">
                            {s.is_verified ? (
                              <Badge variant="green">
                                <CheckCircle className="h-3 w-3" aria-hidden="true" />
                                <span>Verified</span>
                              </Badge>
                            ) : (
                              <Badge variant="orange">
                                <Clock className="h-3 w-3" aria-hidden="true" />
                                <span>Pending</span>
                              </Badge>
                            )}
                          </td>
                          <td className="py-3 px-4 text-right whitespace-nowrap">
                            <div className="inline-flex items-center justify-end gap-1.5">
                              <Button
                                variant="utility"
                                size="sm"
                                onClick={() => setSelectedStudentId(s.id)}
                                title="Inspect credentials and proofs"
                              >
                                <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                                <span>Inspect</span>
                              </Button>
                              <Button
                                variant={s.is_verified ? 'utility' : 'primary'}
                                size="sm"
                                onClick={() => handleToggleVerify(s)}
                                isLoading={togglingId === s.id}
                              >
                                {s.is_verified ? 'Revoke' : 'Verify'}
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleDelete(s)}
                                aria-label={`Delete ${s.name}`}
                                title="Remove student"
                                className="text-ink-muted hover:text-[#b91c1c]"
                              >
                                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                              </Button>
                            </div>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              {/* Pagination Footer */}
              <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-4 py-3 border-t border-hairline bg-canvas-soft text-[13px] text-ink-muted">
                <div className="flex flex-wrap items-center gap-4">
                  <span className="tabular-nums">
                    Showing {students.length ? (page - 1) * pageSize + 1 : 0}–
                    {Math.min(page * pageSize, total)} of {total} students
                  </span>
                  <div className="flex items-center gap-2">
                    <label htmlFor="admin-page-size" className="text-ink-secondary">
                      Per page
                    </label>
                    <select
                      id="admin-page-size"
                      value={pageSize}
                      onChange={(e) => {
                        setPageSize(Number(e.target.value));
                        setPage(1);
                      }}
                      className="rounded-xs border border-hairline bg-surface px-2 py-1 text-xs text-ink tabular-nums focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value={10}>10</option>
                      <option value={25}>25</option>
                      <option value={50}>50</option>
                    </select>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <span className="text-ink-secondary tabular-nums">
                    Page {page} of {totalPages}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <Button
                      variant="utility"
                      size="sm"
                      disabled={page <= 1 || isLoading}
                      onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                      title="Previous page"
                    >
                      <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Previous</span>
                    </Button>
                    <Button
                      variant="utility"
                      size="sm"
                      disabled={page >= totalPages || isLoading}
                      onClick={() => setPage((prev) => Math.min(totalPages, prev + 1))}
                      title="Next page"
                    >
                      <span>Next</span>
                      <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              </div>
            </div>
          </>
        )}

        {/* Student Inspection Modal */}
        <StudentInspectionModal
          studentId={selectedStudentId}
          onClose={() => setSelectedStudentId(null)}
          onStatusChanged={fetchStudents}
        />

        {/* Placement CSV Export Modal */}
        <PlacementExportModal
          isOpen={isExportModalOpen}
          onClose={() => setIsExportModalOpen(false)}
        />
      </div>
    </div>
  );
};
