import React from 'react';
import { ArrowUp, ArrowDown } from 'lucide-react';

interface RankShiftBadgeProps {
  delta?: number;
}

export const RankShiftBadge: React.FC<RankShiftBadgeProps> = ({ delta }) => {
  if (!delta || delta === 0) return null;

  if (delta > 0) {
    return (
      <span
        title={`Climbed ${delta} ${delta === 1 ? 'rank' : 'ranks'}`}
        className="inline-flex items-center gap-0.5 rounded-full border border-emerald-200/80 bg-emerald-50 px-1.5 py-0.5 text-[10px] font-bold tracking-tight text-emerald-700 shadow-xs transition-all duration-300 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-400"
      >
        <ArrowUp className="h-3 w-3 stroke-[2.5]" />+{delta}
      </span>
    );
  }

  return (
    <span
      title={`Dropped ${Math.abs(delta)} ${Math.abs(delta) === 1 ? 'rank' : 'ranks'}`}
      className="inline-flex items-center gap-0.5 rounded-full border border-rose-200/80 bg-rose-50 px-1.5 py-0.5 text-[10px] font-bold tracking-tight text-rose-700 shadow-xs transition-all duration-300 dark:border-rose-800/60 dark:bg-rose-950/50 dark:text-rose-400"
    >
      <ArrowDown className="h-3 w-3 stroke-[2.5]" />
      {delta}
    </span>
  );
};
