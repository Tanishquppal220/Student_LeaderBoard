import React from 'react';
import { ExternalLink, ChevronLeft, ChevronRight, User } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { RankShiftBadge } from './RankShiftBadge';
import type { LeaderboardStudentItem } from '../../types';

interface LeaderboardTableProps {
  students: LeaderboardStudentItem[];
  isLoading: boolean;
  page: number;
  pages: number;
  total: number;
  dimensionName: string;
  currentStudentId?: string;
  rankDeltas?: Record<string, number>;
  recentlyUpdatedId?: string | null;
  onPageChange: (newPage: number) => void;
  onSelectStudent: (student: LeaderboardStudentItem) => void;
}

export const LeaderboardTable: React.FC<LeaderboardTableProps> = ({
  students,
  isLoading,
  page,
  pages,
  total,
  dimensionName,
  currentStudentId,
  rankDeltas,
  recentlyUpdatedId,
  onPageChange,
  onSelectStudent,
}) => {
  return (
    <div className="rounded-xl border border-hairline bg-surface shadow-level-1 overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-canvas-soft border-b border-hairline uppercase tracking-eyebrow text-ink-secondary">
            <tr>
              <th className="py-3 px-4 font-semibold w-16 text-center">Rank</th>
              <th className="py-3 px-4 font-semibold">Student</th>
              <th className="py-3 px-4 font-semibold">Registration No.</th>
              <th className="py-3 px-4 font-semibold">Academic Cohort</th>
              <th className="py-3 px-4 font-semibold text-right">CGPA</th>
              <th className="py-3 px-4 font-semibold text-right">
                {dimensionName} Score
              </th>
              <th className="py-3 px-4 font-semibold text-center">Highlights</th>
              <th className="py-3 px-4 font-semibold text-right">Showcase</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {isLoading ? (
              <tr>
                <td colSpan={8} className="py-16 text-center text-ink-muted">
                  <div className="inline-flex items-center space-x-2">
                    <div className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
                    <span>Loading student rankings...</span>
                  </div>
                </td>
              </tr>
            ) : students.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-16 text-center text-ink-muted">
                  <div className="max-w-sm mx-auto">
                    <User className="h-8 w-8 mx-auto text-ink-faint mb-2" />
                    <p className="font-semibold text-ink">No ranked students found</p>
                    <p className="text-xs text-ink-faint mt-1">
                      No verified students match the selected cohort or search criteria.
                    </p>
                  </div>
                </td>
              </tr>
            ) : (
              students.map((student) => {
                const isCurrent = student.id === currentStudentId;
                const isRecentlyUpdated = student.id === recentlyUpdatedId;
                const delta = rankDeltas?.[student.id];
                return (
                  <tr
                    key={student.id}
                    id={`student-row-${student.id}`}
                    onClick={() => onSelectStudent(student)}
                    className={`cursor-pointer transition-all duration-300 ${
                      isRecentlyUpdated
                        ? 'bg-emerald-50/60 dark:bg-emerald-950/30 ring-1 ring-inset ring-emerald-400'
                        : isCurrent
                          ? 'bg-primary/5 hover:bg-primary/10 border-l-4 border-l-primary'
                          : 'hover:bg-canvas-soft/80'
                    }`}
                  >
                    {/* Rank Number */}
                    <td className="py-3.5 px-4 font-mono font-bold text-center">
                      <div className="flex items-center justify-center gap-1.5">
                        <span
                          className={`inline-flex items-center justify-center w-7 h-7 rounded-full text-xs ${
                            student.rank === 1
                              ? 'bg-amber-400/20 text-amber-800 font-black'
                              : student.rank === 2
                                ? 'bg-slate-200 text-slate-800 font-bold'
                                : student.rank === 3
                                  ? 'bg-orange-200 text-orange-900 font-bold'
                                  : 'text-ink-muted bg-canvas-soft'
                          }`}
                        >
                          #{student.rank}
                        </span>
                        <RankShiftBadge delta={delta} />
                      </div>
                    </td>

                    {/* Student Name & Handles */}
                    <td className="py-3.5 px-4 font-semibold text-ink">
                      <div className="flex items-center space-x-2.5">
                        <div className="w-8 h-8 rounded-full bg-canvas-soft border border-hairline flex items-center justify-center text-xs font-bold text-ink-secondary shrink-0">
                          {student.name
                            .split(' ')
                            .map((n) => n[0])
                            .join('')
                            .slice(0, 2)
                            .toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <span className="font-bold text-ink hover:text-primary transition-colors block truncate">
                            {student.name}
                            {isCurrent && (
                              <span className="ml-1.5 text-[10px] font-bold px-1.5 py-0.5 rounded bg-primary text-white uppercase">
                                You
                              </span>
                            )}
                          </span>
                          <div className="flex items-center gap-2 mt-0.5 text-[11px] font-mono text-ink-muted font-normal">
                            {student.github_username && (
                              <span>@{student.github_username}</span>
                            )}
                            {student.leetcode_username && (
                              <span>lc:{student.leetcode_username}</span>
                            )}
                          </div>
                        </div>
                      </div>
                    </td>

                    {/* Registration No */}
                    <td className="py-3.5 px-4 font-mono text-ink font-medium">
                      {student.registration_number}
                    </td>

                    {/* Academic Info */}
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <Badge variant="sky">{student.program}</Badge>
                        <span className="text-xs text-ink-muted font-medium truncate max-w-[140px]">
                          {student.branch}
                        </span>
                        <Badge variant="purple">{student.batch}</Badge>
                      </div>
                    </td>

                    {/* CGPA */}
                    <td className="py-3.5 px-4 text-right font-medium text-ink">
                      {student.cgpa.toFixed(2)}
                    </td>

                    {/* Dimension Score */}
                    <td className="py-3.5 px-4 text-right font-mono font-bold text-primary text-sm">
                      {student.dimension_score.toFixed(1)}
                      <span className="text-[10px] font-normal text-ink-muted ml-0.5">
                        pts
                      </span>
                    </td>

                    {/* Highlights */}
                    <td className="py-3.5 px-4 text-center">
                      <div className="flex items-center justify-center gap-1 flex-wrap">
                        {student.top_badges.map((badge) => (
                          <span
                            key={badge}
                            className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-canvas-soft border border-hairline text-ink-secondary"
                          >
                            {badge}
                          </span>
                        ))}
                      </div>
                    </td>

                    {/* Action */}
                    <td className="py-3.5 px-4 text-right">
                      <Button
                        variant="utility"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectStudent(student);
                        }}
                      >
                        <span>View</span>
                        <ExternalLink className="h-3 w-3 ml-1" />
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
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-4 py-3 bg-canvas-soft/40 border-t border-hairline text-xs text-ink-muted">
          <span>
            Showing {(page - 1) * 20 + 1} to {Math.min(page * 20, total)} of{' '}
            <strong className="text-ink">{total}</strong> verified students
          </span>
          <div className="flex items-center space-x-2">
            <Button
              variant="utility"
              size="sm"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
            >
              <ChevronLeft className="h-3.5 w-3.5 mr-1" />
              Previous
            </Button>
            <span className="px-2 font-medium text-ink">
              Page {page} of {Math.max(1, pages)}
            </span>
            <Button
              variant="utility"
              size="sm"
              disabled={page >= pages}
              onClick={() => onPageChange(page + 1)}
            >
              Next
              <ChevronRight className="h-3.5 w-3.5 ml-1" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};
