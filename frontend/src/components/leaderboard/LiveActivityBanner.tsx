import React, { useEffect, useState } from 'react';
import { Zap, Trophy, Sliders, X, CheckCircle2 } from 'lucide-react';
import type { LeaderboardEvent } from '../../types';

interface LiveActivityBannerProps {
  event: LeaderboardEvent | null;
  onDismiss?: () => void;
}

export const LiveActivityBanner: React.FC<LiveActivityBannerProps> = ({
  event,
  onDismiss,
}) => {
  const [visible, setVisible] = useState(false);
  const [currentEvent, setCurrentEvent] = useState<LeaderboardEvent | null>(null);

  useEffect(() => {
    if (!event) return;

    // Filter out internal non-user-facing events
    if (event.type === 'CONNECTED' || event.type === 'PONG') return;

    setCurrentEvent(event);
    setVisible(true);

    const timer = setTimeout(() => {
      setVisible(false);
      if (onDismiss) onDismiss();
    }, 5000);

    return () => clearTimeout(timer);
  }, [event, onDismiss]);

  if (!visible || !currentEvent) return null;

  const renderContent = () => {
    switch (currentEvent.type) {
      case 'PODIUM_CHANGED':
        return {
          icon: <Trophy className="h-4 w-4 text-amber-500 animate-bounce" />,
          title: 'Podium Shake-up!',
          desc: (
            <span>
              <strong>{currentEvent.student_name}</strong> surged to{' '}
              <span className="font-semibold text-amber-600 dark:text-amber-400">
                Rank #{currentEvent.podium_rank || currentEvent.new_rank}
              </span>{' '}
              with {currentEvent.new_score} pts!
            </span>
          ),
          border: 'border-amber-200 dark:border-amber-800/60',
          bg: 'bg-amber-50/90 dark:bg-amber-950/40 text-amber-950 dark:text-amber-200',
        };
      case 'SCORE_UPDATED':
        return {
          icon: <Zap className="h-4 w-4 text-emerald-500 animate-pulse" />,
          title: 'Live Score Update',
          desc: (
            <span>
              <strong>{currentEvent.student_name}</strong> updated their score to{' '}
              <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                {currentEvent.new_score} pts
              </span>
              {currentEvent.rank_delta && currentEvent.rank_delta > 0
                ? ` (climbed +${currentEvent.rank_delta} ranks to #${currentEvent.new_rank})`
                : currentEvent.new_rank
                  ? ` (Rank #${currentEvent.new_rank})`
                  : ''}
            </span>
          ),
          border: 'border-emerald-200 dark:border-emerald-800/60',
          bg: 'bg-emerald-50/90 dark:bg-emerald-950/40 text-emerald-950 dark:text-emerald-200',
        };
      case 'FORMULA_UPDATED':
        return {
          icon: <Sliders className="h-4 w-4 text-blue-500" />,
          title: 'Formula Revision Active',
          desc: (
            <span>
              Institutional scoring weights revised (v{currentEvent.version}). All
              student ranks recalculated.
            </span>
          ),
          border: 'border-blue-200 dark:border-blue-800/60',
          bg: 'bg-blue-50/90 dark:bg-blue-950/40 text-blue-950 dark:text-blue-200',
        };
      case 'STUDENT_VERIFIED':
        return {
          icon: <CheckCircle2 className="h-4 w-4 text-indigo-500" />,
          title: 'Student Verified',
          desc: (
            <span>
              <strong>{currentEvent.student_name}</strong> was verified and entered the
              leaderboard.
            </span>
          ),
          border: 'border-indigo-200 dark:border-indigo-800/60',
          bg: 'bg-indigo-50/90 dark:bg-indigo-950/40 text-indigo-950 dark:text-indigo-200',
        };
      default:
        return {
          icon: <Zap className="h-4 w-4 text-neutral-500" />,
          title: 'Leaderboard Update',
          desc: <span>{currentEvent.message || 'Rankings refreshed'}</span>,
          border: 'border-neutral-200 dark:border-neutral-800',
          bg: 'bg-neutral-50 dark:bg-neutral-900 text-neutral-900 dark:text-neutral-100',
        };
    }
  };

  const content = renderContent();

  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex items-center justify-between gap-3 rounded-xl border px-3.5 py-2.5 shadow-xs transition-all duration-300 animate-in fade-in slide-in-from-top-2 ${content.border} ${content.bg}`}
    >
      <div className="flex items-center gap-2.5 text-xs sm:text-sm">
        <div className="shrink-0">{content.icon}</div>
        <div>
          <span className="font-semibold">{content.title}: </span>
          <span className="opacity-90">{content.desc}</span>
        </div>
      </div>
      <button
        type="button"
        onClick={() => setVisible(false)}
        className="shrink-0 rounded-md p-1 opacity-60 hover:opacity-100 hover:bg-black/5 dark:hover:bg-white/10 transition-colors"
        aria-label="Dismiss notification"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
};
