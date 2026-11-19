import React, { useState } from 'react';
import {
  Crown,
  Trophy,
  Sparkles,
  Zap,
  GraduationCap,
  BookOpen,
  GitBranch,
  Code2,
  Award,
  Layers,
  CheckCircle,
  FileText,
  Lock,
} from 'lucide-react';
import type { BadgeDefinition, BadgeTier } from '../../types';

interface BadgeGalleryProps {
  badges: BadgeDefinition[];
  isLoading?: boolean;
}

const ICON_MAP: Record<string, React.ElementType> = {
  crown: Crown,
  trophy: Trophy,
  sparkles: Sparkles,
  zap: Zap,
  'graduation-cap': GraduationCap,
  'book-open': BookOpen,
  'git-branch': GitBranch,
  'code-2': Code2,
  award: Award,
  layers: Layers,
  'check-circle': CheckCircle,
  'file-text': FileText,
};

const TIER_STYLES: Record<
  BadgeTier,
  { badgeClass: string; borderClass: string; bgClass: string; label: string }
> = {
  platinum: {
    badgeClass:
      'bg-purple-100 text-purple-900 dark:bg-purple-950/60 dark:text-purple-300 border-purple-300/80',
    borderClass: 'border-purple-200/90 dark:border-purple-800/60',
    bgClass: 'bg-purple-50/40 dark:bg-purple-950/20',
    label: 'Platinum',
  },
  gold: {
    badgeClass:
      'bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-300 border-amber-300/80',
    borderClass: 'border-amber-200/90 dark:border-amber-800/60',
    bgClass: 'bg-amber-50/40 dark:bg-amber-950/20',
    label: 'Gold',
  },
  silver: {
    badgeClass:
      'bg-slate-100 text-slate-800 dark:bg-slate-900 dark:text-slate-300 border-slate-300',
    borderClass: 'border-slate-200 dark:border-slate-800',
    bgClass: 'bg-slate-50/50 dark:bg-slate-950/30',
    label: 'Silver',
  },
  bronze: {
    badgeClass:
      'bg-orange-100 text-orange-900 dark:bg-orange-950/60 dark:text-orange-300 border-orange-300',
    borderClass: 'border-orange-200 dark:border-orange-800/60',
    bgClass: 'bg-orange-50/40 dark:bg-orange-950/20',
    label: 'Bronze',
  },
};

export const BadgeGallery: React.FC<BadgeGalleryProps> = ({ badges, isLoading }) => {
  const [filter, setFilter] = useState<
    'all' | 'earned' | 'coding' | 'academics' | 'innovation'
  >('all');

  if (isLoading) {
    return (
      <div className="py-12 text-center text-xs text-ink-muted">
        <div className="inline-flex items-center gap-2">
          <div className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          <span>Loading student achievements & badges...</span>
        </div>
      </div>
    );
  }

  const filteredBadges = badges.filter((b) => {
    if (filter === 'earned') return b.is_unlocked;
    if (filter === 'coding') return b.category === 'coding';
    if (filter === 'academics') return b.category === 'academics';
    if (filter === 'innovation') return b.category === 'innovation';
    return true;
  });

  const unlockedCount = badges.filter((b) => b.is_unlocked).length;

  return (
    <div className="space-y-4">
      {/* Filter Tabs & Counter */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline pb-3">
        <div className="flex flex-wrap gap-1.5 text-xs">
          <button
            type="button"
            onClick={() => setFilter('all')}
            className={`px-3 py-1.5 rounded-full font-semibold border transition-all ${
              filter === 'all'
                ? 'bg-primary text-white border-primary shadow-2xs'
                : 'bg-surface text-ink-muted border-hairline hover:text-ink'
            }`}
          >
            All ({badges.length})
          </button>
          <button
            type="button"
            onClick={() => setFilter('earned')}
            className={`px-3 py-1.5 rounded-full font-semibold border transition-all ${
              filter === 'earned'
                ? 'bg-emerald-600 text-white border-emerald-600 shadow-2xs'
                : 'bg-surface text-ink-muted border-hairline hover:text-ink'
            }`}
          >
            Earned ({unlockedCount})
          </button>
          <button
            type="button"
            onClick={() => setFilter('coding')}
            className={`px-3 py-1.5 rounded-full font-semibold border transition-all ${
              filter === 'coding'
                ? 'bg-primary text-white border-primary shadow-2xs'
                : 'bg-surface text-ink-muted border-hairline hover:text-ink'
            }`}
          >
            Coding
          </button>
          <button
            type="button"
            onClick={() => setFilter('academics')}
            className={`px-3 py-1.5 rounded-full font-semibold border transition-all ${
              filter === 'academics'
                ? 'bg-primary text-white border-primary shadow-2xs'
                : 'bg-surface text-ink-muted border-hairline hover:text-ink'
            }`}
          >
            Academics
          </button>
          <button
            type="button"
            onClick={() => setFilter('innovation')}
            className={`px-3 py-1.5 rounded-full font-semibold border transition-all ${
              filter === 'innovation'
                ? 'bg-primary text-white border-primary shadow-2xs'
                : 'bg-surface text-ink-muted border-hairline hover:text-ink'
            }`}
          >
            Innovation
          </button>
        </div>

        <div className="text-xs font-semibold text-ink-muted">
          <span className="font-bold text-primary font-mono">{unlockedCount}</span> of{' '}
          <span className="font-mono">{badges.length}</span> Badges Unlocked
        </div>
      </div>

      {/* Grid of Badges */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {filteredBadges.map((badge) => {
          const Icon = ICON_MAP[badge.icon] || Award;
          const tier = TIER_STYLES[badge.tier];

          return (
            <div
              key={badge.id}
              className={`relative rounded-xl border p-4 transition-all duration-200 ${
                badge.is_unlocked
                  ? `${tier.borderClass} ${tier.bgClass} shadow-2xs`
                  : 'border-hairline bg-surface/50 opacity-60 grayscale hover:grayscale-0 hover:opacity-100'
              }`}
            >
              <div className="flex items-start gap-3">
                {/* Badge Icon Circle */}
                <div
                  className={`h-10 w-10 shrink-0 rounded-xl flex items-center justify-center border shadow-xs ${
                    badge.is_unlocked
                      ? 'bg-surface text-primary border-primary/20'
                      : 'bg-canvas-soft text-ink-muted border-hairline'
                  }`}
                >
                  <Icon className="h-5 w-5" />
                </div>

                {/* Badge Content */}
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-1">
                    <h4 className="text-xs font-bold text-ink truncate">
                      {badge.name}
                    </h4>
                    <span
                      className={`text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded-full border ${tier.badgeClass}`}
                    >
                      {tier.label}
                    </span>
                  </div>

                  <p className="text-[11px] text-ink-muted mt-1 leading-snug line-clamp-2">
                    {badge.description}
                  </p>

                  <div className="mt-2.5 flex items-center justify-between gap-2 text-[10px]">
                    <span className="text-ink-muted italic truncate">
                      {badge.criteria}
                    </span>
                    {badge.is_unlocked ? (
                      <span className="inline-flex items-center gap-0.5 font-bold text-emerald-600 dark:text-emerald-400 shrink-0">
                        <CheckCircle className="h-3 w-3" /> Unlocked
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-0.5 font-medium text-ink-muted shrink-0">
                        <Lock className="h-2.5 w-2.5" /> {badge.progress_percentage}%
                      </span>
                    )}
                  </div>

                  {/* Progress bar for unearned badges */}
                  {!badge.is_unlocked && badge.progress_percentage > 0 && (
                    <div className="w-full bg-canvas-soft rounded-full h-1 mt-1.5 overflow-hidden border border-hairline">
                      <div
                        className="bg-primary h-full rounded-full transition-all duration-500"
                        style={{ width: `${badge.progress_percentage}%` }}
                      />
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
