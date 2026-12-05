import React from 'react';
import { ArrowUpRight, ChevronLeft, ChevronRight, UserCheck } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { RankShiftBadge } from './RankShiftBadge';
import { getBranchShortLabel } from '../../constants/academics';
import type { LeaderboardSortBy, LeaderboardStudentItem } from '../../types';

interface LeaderboardTableProps {
  students: LeaderboardStudentItem[];
  isLoading: boolean;
  page: number;
  pageSize?: number;
  pages: number;
  total: number;
  dimensionName: string;
  sortBy?: LeaderboardSortBy;
  isCustomCriteria?: boolean;
  currentStudentId?: string;
  rankDeltas?: Record<string, number>;
  recentlyUpdatedId?: string | null;
  onPageChange: (newPage: number) => void;
  onSelectStudent: (student: LeaderboardStudentItem) => void;
  onResetFilters?: () => void;
}

export const LeaderboardTable: React.FC<LeaderboardTableProps> = ({
  students,
  isLoading,
  page,
  pageSize = 20,
  pages,
  total,
  dimensionName,
  sortBy = 'dimension',
  isCustomCriteria = false,
  currentStudentId,
  rankDeltas,
  recentlyUpdatedId,
  onPageChange,
  onSelectStudent,
  onResetFilters,
}) => {
  const startIdx = (page - 1) * pageSize + 1;
  const endIdx = Math.min(page * pageSize, total);

  const scoreColumnLabel = isCustomCriteria
    ? 'Custom score'
    : sortBy === 'github'
      ? 'GitHub score'
      : sortBy === 'leetcode'
        ? 'LeetCode score'
        : sortBy === 'composite'
          ? 'Composite score'
          : `${dimensionName} score`;

  const getDisplayScore = (student: LeaderboardStudentItem): number => {
    if (isCustomCriteria) return student.dimension_score;
    if (sortBy === 'github') return student.github_score;
    if (sortBy === 'leetcode') return student.leetcode_score;
    if (sortBy === 'composite') return student.composite_score;
    return student.dimension_score;
  };

  return (
    <div className="rounded-lg border border-hairline bg-surface overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-[13px] border-collapse">
          <thead className="bg-canvas-soft border-b border-hairline text-[13px] font-semibold text-ink-secondary">
            <tr>
              <th scope="col" className="py-3 px-4 w-20 text-center">
                Rank
              </th>
              <th scope="col" className="py-3 px-4">
                Student
              </th>
              <th scope="col" className="py-3 px-4">
                Registration no.
              </th>
              <th scope="col" className="py-3 px-4">
                Cohort
              </th>
              <th scope="col" className="py-3 px-4 text-right">
                CGPA
              </th>
              <th scope="col" className="py-3 px-4 text-right">
                {scoreColumnLabel}
              </th>
              <th scope="col" className="py-3 px-4">
                Highlights
              </th>
              <th scope="col" className="py-3 px-4 text-right">
                Portfolio
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {isLoading ? (
              Array.from({ length: 6 }).map((_, idx) => (
                <tr key={idx} className="animate-pulse">
                  <td className="py-3.5 px-4 text-center">
                    <div className="h-5 w-8 rounded-xs bg-canvas-soft mx-auto" />
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="flex items-center gap-2.5">
                      <div className="h-8 w-8 rounded-full bg-canvas-soft shrink-0" />
                      <div className="space-y-1.5">
                        <div className="h-3.5 w-32 rounded-xs bg-canvas-soft" />
                        <div className="h-3 w-20 rounded-xs bg-canvas-soft" />
                      </div>
                    </div>
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="h-3.5 w-24 rounded-xs bg-canvas-soft" />
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="h-5 w-28 rounded-xs bg-canvas-soft" />
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="h-3.5 w-10 rounded-xs bg-canvas-soft ml-auto" />
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="h-4 w-14 rounded-xs bg-canvas-soft ml-auto" />
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="h-5 w-24 rounded-xs bg-canvas-soft" />
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="h-7 w-16 rounded-md bg-canvas-soft ml-auto" />
                  </td>
                </tr>
              ))
            ) : students.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-14 px-6 text-center">
                  <div className="max-w-md mx-auto">
                    <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-md border border-hairline bg-canvas-soft text-ink-muted">
                      <UserCheck className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <p className="text-sm font-semibold text-ink">
                      No verified students match these filters
                    </p>
                    <p className="text-[13px] text-ink-muted mt-1 leading-relaxed">
                      Try lowering the minimum CGPA cutoff, switching the specialization
                      chip, or clearing your search query.
                    </p>
                    {onResetFilters && (
                      <div className="mt-4">
                        <Button variant="utility" size="sm" onClick={onResetFilters}>
                          Reset all filters
                        </Button>
                      </div>
                    )}
                  </div>
                </td>
              </tr>
            ) : (
              students.map((student) => {
                const isCurrent = student.id === currentStudentId;
                const isRecentlyUpdated = student.id === recentlyUpdatedId;
                const delta = rankDeltas?.[student.id];
                const initials =
                  student.name
                    .split(' ')
                    .filter(Boolean)
                    .map((n) => n[0])
                    .join('')
                    .slice(0, 2)
                    .toUpperCase() || '?';

                return (
                  <tr
                    key={student.id}
                    id={`student-row-${student.id}`}
                    tabIndex={0}
                    onClick={() => onSelectStudent(student)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        onSelectStudent(student);
                      }
                    }}
                    className={`cursor-pointer transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-primary ${
                      isRecentlyUpdated
                        ? 'bg-sticker-green/10'
                        : isCurrent
                          ? 'bg-primary/[0.05] hover:bg-primary/[0.08]'
                          : 'hover:bg-canvas-soft/75'
                    }`}
                  >
                    {/* Rank Number */}
                    <td className="py-3.5 px-4 text-center tabular-nums">
                      <div className="inline-flex items-center justify-center gap-1.5">
                        <span
                          className={`inline-flex items-center justify-center min-w-[2rem] rounded-xs px-1.5 py-0.5 text-[13px] font-semibold ${
                            student.rank === 1
                              ? 'bg-primary/10 text-primary-active'
                              : student.rank <= 3
                                ? 'bg-canvas-soft text-ink'
                                : 'text-ink-secondary'
                          }`}
                        >
                          #{student.rank}
                        </span>
                        <RankShiftBadge delta={delta} />
                      </div>
                    </td>

                    {/* Student Name & Handles */}
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-2.5">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-hairline bg-canvas-soft text-xs font-semibold text-ink-secondary">
                          {initials}
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <span className="font-semibold text-ink truncate">
                              {student.name}
                            </span>
                            {isCurrent && (
                              <span className="inline-flex items-center rounded-xs bg-primary px-1.5 py-0.5 text-xs font-medium text-on-primary">
                                You
                              </span>
                            )}
                          </div>
                          {(student.github_username || student.leetcode_username) && (
                            <div className="flex items-center gap-2 mt-0.5 text-xs text-ink-muted">
                              {student.github_username && (
                                <span className="truncate max-w-[120px]">
                                  gh/{student.github_username}
                                </span>
                              )}
                              {student.leetcode_username && (
                                <span className="truncate max-w-[120px]">
                                  lc/{student.leetcode_username}
                                </span>
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                    </td>

                    {/* Registration No */}
                    <td className="py-3.5 px-4 text-ink-secondary tabular-nums whitespace-nowrap">
                      {student.registration_number}
                    </td>

                    {/* Academic Cohort */}
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <Badge variant="sky">{student.program}</Badge>
                        <span
                          title={student.branch}
                          className="text-[13px] text-ink-secondary font-medium whitespace-nowrap"
                        >
                          {getBranchShortLabel(student.branch)}
                        </span>
                        <Badge variant="purple" className="tabular-nums">
                          {student.batch}
                        </Badge>
                      </div>
                    </td>

                    {/* CGPA */}
                    <td className="py-3.5 px-4 text-right font-medium text-ink tabular-nums">
                      {student.cgpa.toFixed(2)}
                    </td>

                    {/* Dimension / Active Metric Score */}
                    <td className="py-3.5 px-4 text-right tabular-nums whitespace-nowrap">
                      <span className="text-sm font-semibold text-primary-active">
                        {getDisplayScore(student).toFixed(1)}
                      </span>
                      <span className="text-xs text-ink-muted ml-1">pts</span>
                    </td>

                    {/* Highlights */}
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1 flex-wrap">
                        {student.top_badges.length > 0 ? (
                          student.top_badges.map((badge) => (
                            <span
                              key={badge}
                              className="inline-flex items-center rounded-xs border border-hairline bg-canvas-soft px-2 py-0.5 text-xs font-medium text-ink-secondary whitespace-nowrap"
                            >
                              {badge}
                            </span>
                          ))
                        ) : (
                          <span className="text-xs text-ink-faint">—</span>
                        )}
                      </div>
                    </td>

                    {/* Action */}
                    <td className="py-3.5 px-4 text-right whitespace-nowrap">
                      <Button
                        variant="utility"
                        size="sm"
                        aria-label={`View portfolio for ${student.name}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectStudent(student);
                        }}
                      >
                        <span>View</span>
                        <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      {!isLoading && total > 0 && (
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-4 py-3 bg-canvas-soft/60 border-t border-hairline text-[13px] text-ink-muted">
          <span className="tabular-nums">
            Showing <strong className="font-semibold text-ink">{startIdx}</strong>–
            <strong className="font-semibold text-ink">{endIdx}</strong> of{' '}
            <strong className="font-semibold text-ink">{total}</strong> verified
            students
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="utility"
              size="sm"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
            >
              <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Previous</span>
            </Button>
            <span className="px-2 font-medium text-ink tabular-nums">
              Page {page} of {Math.max(1, pages)}
            </span>
            <Button
              variant="utility"
              size="sm"
              disabled={page >= pages}
              onClick={() => onPageChange(page + 1)}
            >
              <span>Next</span>
              <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};
