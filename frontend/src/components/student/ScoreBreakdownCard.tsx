import React, { useEffect, useState } from 'react';
import { Award, TrendingUp, Info } from 'lucide-react';
import { apiClient } from '../../api/client';
import { Badge } from '../ui/Badge';
import type { StudentScoreBreakdown } from '../../types';

interface ScoreBreakdownCardProps {
  lastUpdated?: number;
}

const CATEGORY_COLORS: Record<string, string> = {
  cgpa: 'bg-primary',
  projects: 'bg-sticker-teal',
  hackathons: 'bg-sticker-orange',
  certifications: 'bg-sticker-sky',
  internships: 'bg-sticker-indigo',
  github: 'bg-ink',
  leetcode: 'bg-sticker-orange',
  publications: 'bg-sticker-purple',
  moocs_workshops: 'bg-sticker-green',
};

export const ScoreBreakdownCard: React.FC<ScoreBreakdownCardProps> = ({
  lastUpdated,
}) => {
  const [breakdown, setBreakdown] = useState<StudentScoreBreakdown | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    const fetchBreakdown = async () => {
      try {
        setIsLoading(true);
        const res = await apiClient.get<StudentScoreBreakdown>('/scoring/breakdown/me');
        if (isMounted) {
          setBreakdown(res.data);
        }
      } catch (err: unknown) {
        console.error('Failed to load score breakdown:', err);
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    fetchBreakdown();
    return () => {
      isMounted = false;
    };
  }, [lastUpdated]);

  if (isLoading && !breakdown) {
    return (
      <div className="mt-8 rounded-xl border border-hairline bg-surface p-6 text-center text-xs text-ink-muted">
        Loading score breakdown...
      </div>
    );
  }

  if (!breakdown) return null;

  const getTier = (score: number) => {
    if (score >= 80) return { label: 'Diamond Tier', variant: 'sky' as const };
    if (score >= 60) return { label: 'Gold Tier', variant: 'orange' as const };
    if (score >= 40) return { label: 'Silver Tier', variant: 'purple' as const };
    return { label: 'Bronze Tier', variant: 'default' as const };
  };

  const tier = getTier(breakdown.composite_score);

  return (
    <div className="mt-8 rounded-xl border border-hairline bg-surface p-6 sm:p-8 shadow-level-1">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-6 border-b border-hairline gap-3">
        <div>
          <div className="flex items-center space-x-2">
            <h2 className="text-xl font-bold tracking-heading-2 text-ink flex items-center gap-2">
              <Award className="h-5 w-5 text-sticker-green" />
              Institutional Score Composition
            </h2>
            <Badge variant={tier.variant}>{tier.label}</Badge>
          </div>
          <p className="text-xs text-ink-muted mt-1">
            Transparent breakdown of your weighted points computed via
            diminishing-returns saturation curves.
          </p>
        </div>

        <div className="rounded-lg bg-canvas-soft border border-hairline px-4 py-2.5 text-right flex items-center gap-3">
          <TrendingUp className="h-5 w-5 text-sticker-green" />
          <div>
            <span className="text-[10px] uppercase font-semibold text-ink-muted block">
              Total Score
            </span>
            <span className="text-2xl font-bold text-ink font-mono">
              {breakdown.composite_score.toFixed(1)}
              <span className="text-xs text-ink-muted font-normal ml-1">/ 100 pts</span>
            </span>
          </div>
        </div>
      </div>

      {/* Dimensional Breakdown Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-4 pt-6">
        {Object.entries(breakdown.dimensions).map(([key, dim]) => {
          const colorClass = CATEGORY_COLORS[key] || 'bg-primary';
          return (
            <div
              key={key}
              className="p-3 rounded-lg bg-canvas-soft border border-hairline"
            >
              <div className="flex items-center justify-between text-xs mb-1.5">
                <span className="font-semibold text-ink">{dim.name}</span>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] text-ink-muted font-mono">
                    Weight: {dim.weight}%
                  </span>
                  <span className="font-mono font-bold text-ink">
                    +{dim.points_earned.toFixed(2)} pts
                  </span>
                </div>
              </div>

              {/* Progress bar */}
              <div className="h-2 w-full rounded-full bg-surface border border-hairline overflow-hidden">
                <div
                  className={`h-full transition-all duration-500 rounded-full ${colorClass}`}
                  style={{ width: `${Math.min(100, Math.max(0, dim.normalized))}%` }}
                />
              </div>

              <div className="flex justify-between items-center text-[10px] text-ink-muted mt-1 font-mono">
                <span>Proficiency: {dim.normalized.toFixed(1)}%</span>
                <span>Max: {dim.weight.toFixed(1)} pts</span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-6 p-3 rounded-lg bg-canvas-soft border border-hairline flex items-center gap-2 text-xs text-ink-muted">
        <Info className="h-4 w-4 shrink-0 text-primary" />
        <span>
          Diminishing returns curves ensure fair progression: consistent quality across
          varied categories yields higher ranks than spamming low-effort items in a
          single category.
        </span>
      </div>
    </div>
  );
};
