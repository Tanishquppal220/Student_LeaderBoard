import React from 'react';
import { Trophy, Target } from 'lucide-react';
import { Button } from '../ui/Button';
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
    <div className="fixed bottom-4 left-4 right-4 z-40 max-w-4xl mx-auto animate-in slide-in-from-bottom-4 duration-300">
      <div className="rounded-xl border border-primary/30 bg-surface/95 backdrop-blur-md p-4 shadow-level-3 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-primary/10 text-primary border border-primary/20 flex items-center justify-center shrink-0">
            <Trophy className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center space-x-2 flex-wrap">
              <span className="text-xs uppercase font-bold tracking-eyebrow text-ink-muted">
                Your Live Standing
              </span>
              <span className="text-xs font-mono font-bold text-primary px-2 py-0.5 rounded-full bg-primary/10 border border-primary/20">
                Rank #{rankData.overall_rank} of {rankData.total_verified}
              </span>
              {rankData.cohort_rank && (
                <span className="text-xs font-medium text-ink-secondary">
                  • #{rankData.cohort_rank} in {rankData.program} {rankData.branch}{' '}
                  {rankData.batch}
                </span>
              )}
            </div>
            <div className="flex items-center space-x-3 mt-1 text-xs text-ink-muted">
              <span>
                {dimensionName}:{' '}
                <strong className="text-ink font-mono">
                  {rankData.dimension_score.toFixed(1)} pts
                </strong>
              </span>
              {rankData.points_to_next !== null &&
              rankData.points_to_next !== undefined ? (
                <span className="inline-flex items-center text-sticker-orange font-medium">
                  <Target className="h-3 w-3 mr-1" />
                  {rankData.points_to_next.toFixed(1)} pts to Rank #
                  {(rankData.cohort_rank || rankData.overall_rank) - 1}
                </span>
              ) : rankData.cohort_rank === 1 ? (
                <span className="text-sticker-green font-semibold">
                  👑 Leading your cohort at #1!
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
          Jump to My Row
        </Button>
      </div>
    </div>
  );
};
