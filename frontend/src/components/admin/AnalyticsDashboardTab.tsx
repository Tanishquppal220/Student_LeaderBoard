import React, { useEffect, useState } from 'react';
import {
  Users,
  Trophy,
  Award,
  GitBranch,
  RefreshCw,
  BarChart3,
  TrendingUp,
} from 'lucide-react';
import { apiClient } from '../../api/client';
import type { AnalyticsDashboardResponse } from '../../types';

export const AnalyticsDashboardTab: React.FC = () => {
  const [data, setData] = useState<AnalyticsDashboardResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const fetchAnalytics = async () => {
    try {
      setIsLoading(true);
      const res =
        await apiClient.get<AnalyticsDashboardResponse>('/analytics/dashboard');
      setData(res.data);
    } catch (err) {
      console.error('Failed to load institutional analytics:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchAnalytics();
  }, []);

  if (isLoading) {
    return (
      <div className="py-20 text-center text-ink-muted">
        <div className="inline-flex items-center gap-2">
          <div className="h-5 w-5 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          <span className="text-sm font-semibold">
            Aggregating institutional data...
          </span>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="py-12 text-center text-xs text-ink-muted">
        <p>No analytics data available.</p>
        <button
          type="button"
          onClick={fetchAnalytics}
          className="mt-3 px-3 py-1.5 rounded-lg border border-hairline bg-surface text-primary font-semibold hover:bg-canvas-soft inline-flex items-center gap-1.5"
        >
          <RefreshCw className="h-3 w-3" /> Retry
        </button>
      </div>
    );
  }

  const { overview, branches, batches, distribution, dimensions } = data;

  return (
    <div className="space-y-6">
      {/* KPI Cards Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Verified */}
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
              Verification Rate
            </span>
            <Users className="h-4 w-4 text-primary" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-black text-ink">
              {overview.verified_percentage}%
            </span>
            <span className="text-xs text-ink-muted">
              ({overview.verified_students} of {overview.total_students})
            </span>
          </div>
          <div className="mt-3 w-full bg-canvas-soft rounded-full h-1.5 overflow-hidden border border-hairline">
            <div
              className="bg-primary h-full rounded-full transition-all duration-500"
              style={{ width: `${overview.verified_percentage}%` }}
            />
          </div>
        </div>

        {/* Average Composite Score */}
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
              Institutional Average
            </span>
            <TrendingUp className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-black text-emerald-600">
              {overview.average_composite_score.toFixed(1)}
            </span>
            <span className="text-xs text-ink-muted">pts</span>
          </div>
          <p className="mt-2 text-[11px] text-ink-muted">
            Average CGPA:{' '}
            <strong className="text-ink">{overview.average_cgpa.toFixed(2)}</strong>
          </p>
        </div>

        {/* Highest Score */}
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
              Top Student Score
            </span>
            <Trophy className="h-4 w-4 text-amber-500" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-black text-amber-600">
              {overview.top_composite_score.toFixed(1)}
            </span>
            <span className="text-xs text-ink-muted">pts (#1 in College)</span>
          </div>
          <p className="mt-2 text-[11px] text-ink-muted">
            Normalized across 9 weighted parameters
          </p>
        </div>

        {/* Platform Adoption */}
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-ink-muted uppercase tracking-eyebrow">
              Platform Integration
            </span>
            <GitBranch className="h-4 w-4 text-indigo-500" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-black text-indigo-600">
              {overview.total_github_connected + overview.total_leetcode_connected}
            </span>
            <span className="text-xs text-ink-muted">Accounts</span>
          </div>
          <p className="mt-2 text-[11px] text-ink-muted">
            {overview.total_github_connected} GitHub •{' '}
            {overview.total_leetcode_connected} LeetCode
          </p>
        </div>
      </div>

      {/* Grid: Branch Comparison & Score Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Branch Comparative Analytics */}
        <div className="rounded-xl border border-hairline bg-surface p-5 shadow-2xs space-y-4">
          <div className="flex items-center justify-between border-b border-hairline pb-3">
            <div>
              <h3 className="text-sm font-bold text-ink flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-primary" /> Branch Performance
                Comparison
              </h3>
              <p className="text-[11px] text-ink-muted mt-0.5">
                Average composite and technical scores across engineering departments
              </p>
            </div>
            <button
              type="button"
              onClick={fetchAnalytics}
              className="text-xs text-primary hover:underline flex items-center gap-1"
            >
              <RefreshCw className="h-3 w-3" /> Refresh
            </button>
          </div>

          <div className="space-y-3.5">
            {branches.map((b) => (
              <div key={b.branch} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-bold text-ink truncate">{b.branch}</span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-canvas-soft border border-hairline text-ink-muted shrink-0">
                      {b.student_count === 1
                        ? '1 student'
                        : `${b.student_count} students`}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <span className="text-[11px] text-ink-muted">
                      Top:{' '}
                      <strong className="text-ink font-mono">
                        {Number(b.top_score || 0).toFixed(1)}
                      </strong>
                    </span>
                    <span className="font-mono font-black text-primary text-xs">
                      {b.avg_composite_score.toFixed(1)} pts
                    </span>
                  </div>
                </div>

                {/* Progress Bar */}
                <div className="w-full bg-canvas-soft rounded-full h-2.5 overflow-hidden border border-hairline flex">
                  <div
                    className="bg-primary h-full rounded-full transition-all duration-700"
                    style={{ width: `${Math.min(100, b.avg_composite_score)}%` }}
                  />
                </div>

                <div className="flex items-center gap-4 text-[10px] text-ink-muted">
                  <span>CGPA: {b.avg_cgpa.toFixed(2)}</span>
                  <span>GitHub: {b.avg_github_score.toFixed(1)} pts</span>
                  <span>LeetCode: {b.avg_leetcode_score.toFixed(1)} pts</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Score Distribution Histogram */}
        <div className="rounded-xl border border-hairline bg-surface p-5 shadow-2xs space-y-4">
          <div className="border-b border-hairline pb-3">
            <h3 className="text-sm font-bold text-ink flex items-center gap-2">
              <Award className="h-4 w-4 text-amber-500" /> Score Distribution Histogram
            </h3>
            <p className="text-[11px] text-ink-muted mt-0.5">
              Verified student population breakdown across 5 achievement tiers
            </p>
          </div>

          <div className="space-y-3">
            {distribution.map((d) => (
              <div key={d.bracket} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-ink">{d.label}</span>
                  <div className="flex items-center gap-2">
                    <span className="text-ink-muted">
                      {d.student_count === 1
                        ? '1 student'
                        : `${d.student_count} students`}
                    </span>
                    <span className="font-mono font-bold text-primary">
                      {d.percentage}%
                    </span>
                  </div>
                </div>

                <div className="w-full bg-canvas-soft rounded-full h-2 overflow-hidden border border-hairline">
                  <div
                    className="bg-emerald-500 h-full rounded-full transition-all duration-500"
                    style={{ width: `${d.percentage}%` }}
                  />
                </div>
              </div>
            ))}
          </div>

          {/* Batch Progression Highlights */}
          <div className="mt-6 pt-4 border-t border-hairline">
            <h4 className="text-xs font-bold uppercase tracking-eyebrow text-ink-muted mb-2.5">
              Batch Progression Trends
            </h4>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {batches.map((batch) => (
                <div
                  key={batch.batch}
                  className="rounded-lg border border-hairline bg-canvas-soft/60 p-2.5 text-center"
                >
                  <span className="text-[10px] font-bold text-ink-muted uppercase block">
                    Class of {batch.batch}
                  </span>
                  <span className="font-mono text-base font-black text-ink block mt-0.5">
                    {batch.avg_composite_score.toFixed(1)}
                  </span>
                  <span className="text-[10px] text-ink-muted block mt-0.5">
                    {batch.student_count} verified
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Institutional Dimension Averages */}
      <div className="rounded-xl border border-hairline bg-surface p-5 shadow-2xs">
        <h3 className="text-sm font-bold text-ink mb-1">
          College-Wide Dimension Benchmark
        </h3>
        <p className="text-[11px] text-ink-muted mb-4">
          Baseline average scores achieved across all verified institutional accounts
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          {dimensions.map((dim) => (
            <div
              key={dim.dimension}
              className="rounded-lg border border-hairline bg-canvas-soft p-3 text-center"
            >
              <span className="text-[10px] font-semibold text-ink-muted block truncate">
                {dim.label}
              </span>
              <span className="font-mono text-xl font-bold text-primary block mt-1">
                {dim.average_score.toFixed(1)}
              </span>
              <span className="text-[10px] text-ink-muted block mt-0.5">pts</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
