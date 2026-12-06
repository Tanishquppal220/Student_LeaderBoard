import React, { useEffect, useState } from 'react';
import { Info } from 'lucide-react';
import { apiClient } from '../../api/client';
import { Badge } from '../ui/Badge';
import type { StudentScoreBreakdown } from '../../types';

interface ScoreBreakdownCardProps {
  lastUpdated?: number;
  compact?: boolean;
}

const CATEGORY_COLORS: Record<string, string> = {
  cgpa: 'bg-primary',
  projects: 'bg-sticker-teal',
  hackathons: 'bg-sticker-orange',
  certifications: 'bg-sticker-sky',
  internships: 'bg-secondary',
  github: 'bg-ink',
  leetcode: 'bg-sticker-orange',
  publications: 'bg-sticker-purple-deep',
  moocs_workshops: 'bg-sticker-green',
};

export const ScoreBreakdownCard: React.FC<ScoreBreakdownCardProps> = ({
  lastUpdated,
  compact = false,
}) => {
  const [breakdown, setBreakdown] = useState<StudentScoreBreakdown | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    const fetchBreakdown = async () => {
      try {
        setIsLoading(true);
        setLoadError(null);
        const res = await apiClient.get<StudentScoreBreakdown>('/scoring/breakdown/me');
        if (isMounted) {
          setBreakdown(res.data);
        }
      } catch (err: unknown) {
        console.error('Failed to load score breakdown:', err);
        if (isMounted) {
          setLoadError('Unable to load score breakdown right now.');
        }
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
      <div
        className="rounded-lg border border-hairline bg-surface p-6 space-y-5"
        aria-busy="true"
        aria-label="Loading score breakdown"
      >
        <div className="space-y-2 pb-4 border-b border-hairline">
          <div className="h-5 w-44 rounded-xs bg-canvas-soft animate-pulse" />
          <div className="h-4 w-80 rounded-xs bg-canvas-soft animate-pulse" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {[0, 1, 2, 3, 4, 5].map((idx) => (
            <div
              key={idx}
              className="h-20 rounded-md bg-canvas-soft border border-hairline animate-pulse"
            />
          ))}
        </div>
      </div>
    );
  }

  if (loadError && !breakdown) {
    return (
      <div
        role="alert"
        className="rounded-lg border border-hairline bg-surface p-6 text-sm text-[#991b1b]"
      >
        {loadError}
      </div>
    );
  }

  if (!breakdown) return null;

  const getTier = (score: number) => {
    if (score >= 80) return { label: 'Diamond tier', variant: 'sky' as const };
    if (score >= 60) return { label: 'Gold tier', variant: 'orange' as const };
    if (score >= 40) return { label: 'Silver tier', variant: 'purple' as const };
    return { label: 'Bronze tier', variant: 'default' as const };
  };

  const tier = getTier(breakdown.composite_score);

  return (
    <div
      className={
        compact
          ? 'rounded-lg border border-hairline bg-surface p-4 sm:p-5'
          : 'rounded-lg border border-hairline bg-surface p-6 sm:p-7'
      }
    >
      <div
        className={`flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-hairline ${
          compact ? 'pb-3.5' : 'pb-5 gap-3'
        }`}
      >
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2
              className={`font-semibold tracking-title text-ink ${
                compact ? 'text-sm' : 'text-lg'
              }`}
            >
              Score composition
            </h2>
            <Badge variant={tier.variant}>{tier.label}</Badge>
          </div>
          {!compact && (
            <p className="mt-1 text-[13px] text-ink-muted">
              Weighted points across 9 evaluation dimensions reflecting verified impact
              and consistency.
            </p>
          )}
        </div>
        <div className="text-left sm:text-right shrink-0">
          {!compact && <p className="text-xs text-ink-muted">Total score</p>}
          <p
            className={`font-bold text-ink tabular-nums ${
              compact ? 'text-base' : 'text-xl'
            }`}
          >
            {breakdown.composite_score.toFixed(1)}
            <span className="text-xs font-normal text-ink-muted ml-1">/ 100</span>
          </p>
        </div>
      </div>

      {/* Dimensional Breakdown Grid */}
      {compact ? (
        <div className="space-y-3 pt-3.5">
          {Object.entries(breakdown.dimensions).map(([key, dim]) => {
            const colorClass = CATEGORY_COLORS[key] || 'bg-primary';
            const proficiency = Math.min(100, Math.max(0, dim.normalized));
            return (
              <div key={key} className="space-y-1">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-medium text-ink truncate">
                    {dim.name}{' '}
                    <span className="text-[11px] font-normal text-ink-muted tabular-nums">
                      ({dim.weight}%)
                    </span>
                  </span>
                  <span className="font-semibold text-ink tabular-nums shrink-0">
                    +{dim.points_earned.toFixed(2)}
                    <span className="text-[11px] font-normal text-ink-muted ml-1">
                      pts
                    </span>
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-canvas-soft overflow-hidden">
                  <div
                    className={`h-full transition-[width] duration-300 rounded-full ${colorClass}`}
                    style={{ width: `${proficiency}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 pt-5">
          {Object.entries(breakdown.dimensions).map(([key, dim]) => {
            const colorClass = CATEGORY_COLORS[key] || 'bg-primary';
            const proficiency = Math.min(100, Math.max(0, dim.normalized));
            return (
              <div
                key={key}
                className="p-4 rounded-md bg-canvas-soft border border-hairline"
              >
                <div className="flex items-center justify-between gap-2 text-[13px] mb-2">
                  <span className="font-medium text-ink">{dim.name}</span>
                  <span className="font-semibold text-ink tabular-nums shrink-0">
                    +{dim.points_earned.toFixed(2)} pts
                  </span>
                </div>

                <div className="h-1.5 w-full rounded-full bg-surface border border-hairline overflow-hidden">
                  <div
                    className={`h-full transition-[width] duration-300 rounded-full ${colorClass}`}
                    style={{ width: `${proficiency}%` }}
                  />
                </div>

                <div className="flex justify-between items-center text-xs text-ink-muted mt-2 tabular-nums">
                  <span>Proficiency {dim.normalized.toFixed(1)}%</span>
                  <span>
                    Weight {dim.weight}% (max {dim.weight.toFixed(1)} pts)
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {!compact && (
        <div className="mt-5 p-3.5 rounded-md bg-canvas-soft border border-hairline flex items-start gap-2.5 text-[13px] text-ink-secondary">
          <Info className="h-4 w-4 shrink-0 text-primary mt-0.5" aria-hidden="true" />
          <span>
            Balanced multi-dimension scoring rewards consistent verified quality across
            categories rather than repetitive low-effort entries in a single track.
          </span>
        </div>
      )}
    </div>
  );
};
