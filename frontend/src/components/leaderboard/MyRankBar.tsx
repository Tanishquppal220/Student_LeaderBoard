import React from 'react';
import { ArrowDown, Target } from 'lucide-react';
import { Button } from '../ui/Button';
import { getBranchShortLabel } from '../../constants/academics';
import type { MyRankResponse } from '../../types';

interface MyRankBarProps {
  rankData: MyRankResponse | null;
  dimensionName: string;
  onJumpToRow: () => void;
}

export const MyRankBar: React.FC<MyRankBarProps> = ({
  rankData,
  dimensionName,
  onJumpToRow,
}) => {
  if (!rankData || rankData.overall_rank === null) {
    return null;
  }

  return (
    <div className="fixed bottom-4 left-4 right-4 z-40 max-w-4xl mx-auto">
      <div className="rounded-lg border border-hairline bg-surface p-3.5 sm:px-4 sm:py-3 shadow-level-2 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div className="flex items-start sm:items-center gap-3 min-w-0">
          <div className="inline-flex h-9 px-2.5 items-center justify-center rounded-md border border-primary/25 bg-primary/10 text-primary-active text-[13px] font-semibold tabular-nums shrink-0">
            #{rankData.overall_rank}
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap text-[13px]">
              <span className="font-semibold text-ink">Your standing</span>
              <span className="text-ink-muted tabular-nums">
                Rank #{rankData.overall_rank} of {rankData.total_verified} verified
              </span>
              {rankData.cohort_rank && (
                <span className="text-ink-secondary tabular-nums">
                  · #{rankData.cohort_rank} in {rankData.program}{' '}
                  {getBranchShortLabel(rankData.branch)} {rankData.batch}
                </span>
              )}
            </div>
            <div className="flex items-center gap-3 mt-0.5 text-[13px] text-ink-muted flex-wrap">
              <span className="tabular-nums">
                {dimensionName}:{' '}
                <strong className="font-semibold text-ink">
                  {rankData.dimension_score.toFixed(1)} pts
                </strong>
              </span>
              {rankData.points_to_next !== null &&
              rankData.points_to_next !== undefined ? (
                <span className="inline-flex items-center gap-1 text-[#9e3a00] font-medium tabular-nums">
                  <Target className="h-3.5 w-3.5" aria-hidden="true" />
                  {rankData.points_to_next.toFixed(1)} pts to Rank #
                  {(rankData.cohort_rank || rankData.overall_rank) - 1}
                </span>
              ) : rankData.cohort_rank === 1 ? (
                <span className="text-[#0f7a26] font-medium">
                  Leading your cohort at #1
                </span>
              ) : null}
            </div>
          </div>
        </div>

        <Button
          variant="primary"
          size="sm"
          onClick={onJumpToRow}
          className="shrink-0 w-full sm:w-auto"
        >
          <span>Jump to my row</span>
          <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </div>
    </div>
  );
};
