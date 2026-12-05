import React from 'react';
import { ArrowUpRight } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { getBranchShortLabel } from '../../constants/academics';
import type { LeaderboardStudentItem, PodiumResponse } from '../../types';

interface PodiumSectionProps {
  podium: PodiumResponse | null;
  dimensionName: string;
  onSelectStudent: (student: LeaderboardStudentItem) => void;
}

export const PodiumSection: React.FC<PodiumSectionProps> = ({
  podium,
  dimensionName,
  onSelectStudent,
}) => {
  if (!podium || (!podium.rank_1 && !podium.rank_2 && !podium.rank_3)) {
    return null;
  }

  const slots: Array<{ rank: 1 | 2 | 3; student: LeaderboardStudentItem | null }> = [
    { rank: 1, student: podium.rank_1 },
    { rank: 2, student: podium.rank_2 },
    { rank: 3, student: podium.rank_3 },
  ];

  const getRankTagClass = (rank: 1 | 2 | 3) => {
    if (rank === 1) {
      return 'bg-primary/10 text-primary-active border-primary/25';
    }
    return 'bg-canvas-soft text-ink-secondary border-hairline';
  };

  return (
    <section aria-label="Top 3 verified candidates">
      <div className="flex items-center justify-between mb-2.5">
        <h2 className="text-[13px] font-semibold text-ink-secondary">
          Top 3 in active view
        </h2>
        <span className="text-xs text-ink-muted">
          Ranked by {dimensionName.toLowerCase()}
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {slots.map(({ rank, student }) => {
          if (!student) {
            return (
              <div
                key={rank}
                className="flex flex-col justify-between rounded-lg border border-dashed border-hairline bg-surface/60 p-4 min-h-[164px]"
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center rounded-xs border border-hairline bg-canvas-soft px-2 py-0.5 text-xs font-semibold tabular-nums text-ink-muted">
                    #{rank}
                  </span>
                </div>
                <div className="pt-4">
                  <p className="text-[13px] font-medium text-ink-muted">
                    Open rank slot
                  </p>
                  <p className="text-xs text-ink-faint mt-0.5">
                    No additional verified candidate matches these filters.
                  </p>
                </div>
              </div>
            );
          }

          const initials =
            student.name
              .split(' ')
              .filter(Boolean)
              .map((n) => n[0])
              .join('')
              .slice(0, 2)
              .toUpperCase() || '?';

          return (
            <button
              key={student.id}
              type="button"
              onClick={() => onSelectStudent(student)}
              className="group text-left flex flex-col justify-between rounded-lg border border-hairline bg-surface p-4 transition-colors duration-150 hover:border-[#cfccc7] hover:bg-[#fcfcfb] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary cursor-pointer"
            >
              <div>
                {/* Top row: Rank tag & Score */}
                <div className="flex items-start justify-between gap-3">
                  <span
                    className={`inline-flex items-center rounded-xs border px-2 py-0.5 text-xs font-semibold tabular-nums ${getRankTagClass(
                      rank
                    )}`}
                  >
                    #{rank}
                  </span>
                  <div className="text-right">
                    <span className="text-xl font-bold tracking-heading-3 text-ink tabular-nums">
                      {student.dimension_score.toFixed(1)}
                    </span>
                    <span className="ml-1 text-xs text-ink-muted">pts</span>
                  </div>
                </div>

                {/* Student Identity */}
                <div className="mt-3 flex items-center gap-3 min-w-0">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-hairline bg-canvas-soft text-xs font-semibold text-ink-secondary">
                    {initials}
                  </div>
                  <div className="min-w-0">
                    <h3 className="text-[15px] font-semibold text-ink truncate group-hover:text-primary transition-colors duration-150">
                      {student.name}
                    </h3>
                    <p className="text-xs text-ink-muted tabular-nums truncate">
                      {student.registration_number}
                    </p>
                  </div>
                </div>

                {/* Cohort metadata */}
                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <Badge variant="sky">{student.program}</Badge>
                  <Badge variant="default">{getBranchShortLabel(student.branch)}</Badge>
                  <Badge variant="purple" className="tabular-nums">
                    {student.batch}
                  </Badge>
                  <span className="text-xs text-ink-secondary tabular-nums ml-auto">
                    CGPA {student.cgpa.toFixed(2)}
                  </span>
                </div>
              </div>

              {/* Footer affordance */}
              <div className="mt-3.5 pt-2.5 border-t border-hairline flex items-center justify-between gap-2 text-xs">
                <span className="text-ink-muted truncate">
                  {student.top_badges.find((b) => !b.startsWith('Rank #')) ||
                    `${dimensionName} leader`}
                </span>
                <span className="inline-flex items-center gap-1 font-medium text-primary-active shrink-0">
                  View portfolio
                  <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
};
