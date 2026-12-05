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
        className="inline-flex items-center gap-0.5 rounded-sm border border-sticker-green/30 bg-sticker-green/10 px-1.5 py-0.5 text-xs font-medium tabular-nums text-[#0f7a26]"
      >
        <ArrowUp className="h-3 w-3" aria-hidden="true" />+{delta}
      </span>
    );
  }

  return (
    <span
      title={`Dropped ${Math.abs(delta)} ${Math.abs(delta) === 1 ? 'rank' : 'ranks'}`}
      className="inline-flex items-center gap-0.5 rounded-sm border border-[#fecaca] bg-[#fef2f2] px-1.5 py-0.5 text-xs font-medium tabular-nums text-[#b91c1c]"
    >
      <ArrowDown className="h-3 w-3" aria-hidden="true" />
      {delta}
    </span>
  );
};
