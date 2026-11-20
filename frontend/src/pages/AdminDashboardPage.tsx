import React, { useEffect, useState, useCallback } from 'react';
import {
  Shield,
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

export const AdminDashboardPage: React.FC = () => {
  const { success, error } = useToast();
  const [activeTab, setActiveTab] = useState<
    'directory' | 'scoring' | 'analytics' | 'triage'
  >('directory');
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
        `Are you sure you want to delete ${student.name} (${regDisplay})? This action cannot be undone.`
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

  return (
    <div className="min-h-[calc(100vh-3.5rem)] bg-canvas-soft py-8 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        {/* Header */}
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-6 border-b border-hairline">
          <div>
            <div className="flex items-center space-x-2.5">
              <Shield className="h-6 w-6 text-secondary" />
              <h1 className="text-2xl font-bold tracking-heading-2 text-ink">
                Admin Student Governance
              </h1>
            </div>
            <p className="text-sm text-ink-muted mt-1">
              Verify credentials, inspect portfolio proofs, and enforce leaderboard
              integrity.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setIsExportModalOpen(true)}
              className="inline-flex items-center gap-1.5"
            >
              <FileSpreadsheet className="h-3.5 w-3.5" />
              Export Placement CSV
            </Button>
            <Button
              variant="utility"
              size="sm"
              onClick={fetchStudents}
              isLoading={isLoading}
            >
              <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
              Refresh Records
            </Button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="flex border-b border-hairline mt-6 space-x-6">
          <button
            onClick={() => setActiveTab('directory')}
            className={`pb-3 text-sm font-semibold flex items-center gap-2 border-b-2 transition-colors cursor-pointer ${
              activeTab === 'directory'
                ? 'border-primary text-primary'
                : 'border-transparent text-ink-muted hover:text-ink'
            }`}
          >
            <Users className="h-4 w-4" />
            Student Directory
          </button>
          <button
            onClick={() => setActiveTab('scoring')}
            className={`pb-3 text-sm font-semibold flex items-center gap-2 border-b-2 transition-colors cursor-pointer ${
              activeTab === 'scoring'
                ? 'border-primary text-primary'
                : 'border-transparent text-ink-muted hover:text-ink'
            }`}
          >
            <Sliders className="h-4 w-4" />
            Scoring Formula
          </button>
          <button
            onClick={() => setActiveTab('analytics')}
            className={`pb-3 text-sm font-semibold flex items-center gap-2 border-b-2 transition-colors cursor-pointer ${
              activeTab === 'analytics'
                ? 'border-primary text-primary'
                : 'border-transparent text-ink-muted hover:text-ink'
            }`}
          >
            <BarChart3 className="h-4 w-4" />
            Analytics & Insights
          </button>
          <button
            onClick={() => setActiveTab('triage')}
            className={`pb-3 text-sm font-semibold flex items-center gap-2 border-b-2 transition-colors cursor-pointer ${
              activeTab === 'triage'
                ? 'border-primary text-primary'
                : 'border-transparent text-ink-muted hover:text-ink'
            }`}
          >
            <ShieldAlert className="h-4 w-4 text-amber-600" />
            🛡️ AI Triage Queue
          </button>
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
            <div className="mt-6 p-4 rounded-xl border border-hairline bg-surface shadow-level-1">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-ink-secondary mb-1 uppercase tracking-eyebrow">
                    Search Students
                  </label>
                  <div className="relative">
                    <Search className="h-3.5 w-3.5 text-ink-muted absolute left-3 top-2.5" />
                    <input
                      type="text"
                      placeholder="Filter name or reg no..."
                      value={search}
                      onChange={(e) => {
                        setSearch(e.target.value);
                        setPage(1);
                      }}
                      className="w-full rounded-xs border border-hairline bg-surface pl-8 pr-3 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-ink-secondary mb-1 uppercase tracking-eyebrow">
                    Program
                  </label>
                  <select
                    value={program}
                    onChange={(e) => {
                      setProgram(e.target.value);
                      setPage(1);
                    }}
                    className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    {PROGRAM_OPTIONS.map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-ink-secondary mb-1 uppercase tracking-eyebrow">
                    Branch
                  </label>
                  <select
                    value={branch}
                    onChange={(e) => {
                      setBranch(e.target.value);
                      setPage(1);
                    }}
                    className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary truncate"
                  >
                    {BRANCH_OPTIONS.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-ink-secondary mb-1 uppercase tracking-eyebrow">
                    Batch (Passing Year)
                  </label>
                  <select
                    value={batch}
                    onChange={(e) => {
                      setBatch(e.target.value);
                      setPage(1);
                    }}
                    className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    {BATCH_OPTIONS.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-ink-secondary mb-1 uppercase tracking-eyebrow">
                    Verification Status
                  </label>
                  <select
                    value={verificationStatus}
                    onChange={(e) => {
                      setVerificationStatus(e.target.value);
                      setPage(1);
                    }}
                    className="w-full rounded-xs border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  >
                    <option value="All">All Statuses</option>
                    <option value="Verified">Verified Only (Ranked)</option>
                    <option value="Pending">Pending Review (Unranked)</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Database Table */}
            <div className="mt-6 rounded-xl border border-hairline bg-surface shadow-level-1 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-canvas-soft border-b border-hairline uppercase tracking-eyebrow text-ink-secondary">
                    <tr>
                      <th className="py-3 px-3.5 font-semibold">Student Name</th>
                      <th className="py-3 px-3.5 font-semibold">Registration No.</th>
                      <th className="py-3 px-3.5 font-semibold">Program</th>
                      <th className="py-3 px-3.5 font-semibold">Branch</th>
                      <th className="py-3 px-3.5 font-semibold">Batch</th>
                      <th className="py-3 px-3.5 font-semibold text-right">CGPA</th>
                      <th className="py-3 px-3.5 font-semibold text-right">Score</th>
                      <th className="py-3 px-3.5 font-semibold text-center">Status</th>
                      <th className="py-3 px-3.5 font-semibold text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-hairline">
                    {isLoading ? (
                      <tr>
                        <td colSpan={9} className="py-12 text-center text-ink-muted">
                          <div className="inline-flex items-center space-x-2">
                            <div className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
                            <span>Querying student records...</span>
                          </div>
                        </td>
                      </tr>
                    ) : students.length === 0 ? (
                      <tr>
                        <td colSpan={9} className="py-12 text-center text-ink-muted">
                          No students matching the selected criteria.
                        </td>
                      </tr>
                    ) : (
                      students.map((s) => (
                        <tr
                          key={s.id}
                          className="hover:bg-canvas-soft/70 transition-colors"
                        >
                          <td className="py-3 px-3.5 font-semibold text-ink">
                            {s.name}
                            {s.github_username && (
                              <span className="block font-mono text-[11px] text-ink-muted font-normal">
                                @{s.github_username}
                              </span>
                            )}
                          </td>
                          <td className="py-3 px-3.5 font-mono text-ink font-medium">
                            {s.registration_number}
                          </td>
                          <td className="py-3 px-3.5">
                            <Badge variant="sky">{s.program || 'BTech'}</Badge>
                          </td>
                          <td className="py-3 px-3.5 text-ink-muted font-medium">
                            {s.branch}
                          </td>
                          <td className="py-3 px-3.5">
                            <Badge variant="purple">{s.batch || 2028}</Badge>
                          </td>
                          <td className="py-3 px-3.5 text-right font-medium text-ink">
                            {s.cgpa.toFixed(2)}
                          </td>
                          <td className="py-3 px-3.5 text-right font-bold text-primary">
                            {s.composite_score.toFixed(1)}
                          </td>
                          <td className="py-3 px-3.5 text-center">
                            {s.is_verified ? (
                              <Badge variant="green">
                                <CheckCircle className="h-3 w-3 mr-1 inline" />
                                Verified
                              </Badge>
                            ) : (
                              <Badge variant="orange">
                                <Clock className="h-3 w-3 mr-1 inline" />
                                Pending
                              </Badge>
                            )}
                          </td>
                          <td className="py-3 px-3.5 text-right">
                            <div className="flex items-center justify-end space-x-2">
                              <Button
                                variant="utility"
                                size="sm"
                                onClick={() => setSelectedStudentId(s.id)}
                                title="Inspect credentials and proofs"
                              >
                                <Eye className="h-3.5 w-3.5 mr-1" />
                                Inspect
                              </Button>
                              <Button
                                variant={s.is_verified ? 'ghost' : 'primary'}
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
                                title="Remove student"
                              >
                                <Trash2 className="h-3.5 w-3.5 text-ink-muted hover:text-red-500" />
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
              <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-4 py-3 border-t border-hairline bg-canvas-soft text-xs text-ink-muted">
                <div className="flex items-center space-x-4">
                  <span>
                    Showing {students.length ? (page - 1) * pageSize + 1 : 0} to{' '}
                    {Math.min(page * pageSize, total)} of {total} registered students
                  </span>
                  <div className="flex items-center space-x-1.5">
                    <span className="text-ink-secondary">Per page:</span>
                    <select
                      value={pageSize}
                      onChange={(e) => {
                        setPageSize(Number(e.target.value));
                        setPage(1);
                      }}
                      className="rounded-xs border border-hairline bg-surface px-2 py-0.5 text-xs text-ink focus:border-primary focus:outline-none"
                    >
                      <option value={10}>10</option>
                      <option value={25}>25</option>
                      <option value={50}>50</option>
                    </select>
                  </div>
                </div>

                <div className="flex items-center space-x-2">
                  <span className="text-ink-secondary">
                    Page {page} of {totalPages}
                  </span>
                  <div className="flex items-center space-x-1">
                    <Button
                      variant="utility"
                      size="sm"
                      disabled={page <= 1 || isLoading}
                      onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                      title="Previous page"
                    >
                      <ChevronLeft className="h-3.5 w-3.5 mr-0.5" />
                      Previous
                    </Button>
                    <Button
                      variant="utility"
                      size="sm"
                      disabled={page >= totalPages || isLoading}
                      onClick={() => setPage((prev) => Math.min(totalPages, prev + 1))}
                      title="Next page"
                    >
                      Next
                      <ChevronRight className="h-3.5 w-3.5 ml-0.5" />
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
