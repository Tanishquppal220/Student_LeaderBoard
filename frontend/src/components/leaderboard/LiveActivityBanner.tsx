import React, { useEffect, useRef, useState } from 'react';
import { Sliders, X, CheckCircle2, ArrowUpRight, Activity } from 'lucide-react';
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
  const onDismissRef = useRef(onDismiss);

  useEffect(() => {
    onDismissRef.current = onDismiss;
  }, [onDismiss]);

  useEffect(() => {
    if (!event) return;
    if (event.type === 'CONNECTED' || event.type === 'PONG') return;

    setCurrentEvent(event);
    setVisible(true);

    const timer = setTimeout(() => {
      setVisible(false);
      if (onDismissRef.current) onDismissRef.current();
    }, 5000);

    return () => clearTimeout(timer);
  }, [event]);

  if (!visible || !currentEvent) return null;

  const renderContent = () => {
    switch (currentEvent.type) {
      case 'PODIUM_CHANGED':
        return {
          icon: <ArrowUpRight className="h-4 w-4 text-primary" aria-hidden="true" />,
          title: 'Top 3 updated',
          desc: (
            <span>
              <strong className="font-semibold text-ink">
                {currentEvent.student_name}
              </strong>{' '}
              moved to{' '}
              <span className="font-semibold text-primary tabular-nums">
                Rank #{currentEvent.podium_rank || currentEvent.new_rank}
              </span>{' '}
              with <span className="tabular-nums">{currentEvent.new_score} pts</span>.
            </span>
          ),
        };
      case 'SCORE_UPDATED':
        return {
          icon: <Activity className="h-4 w-4 text-sticker-green" aria-hidden="true" />,
          title: 'Score updated',
          desc: (
            <span>
              <strong className="font-semibold text-ink">
                {currentEvent.student_name}
              </strong>{' '}
              updated to{' '}
              <span className="font-semibold text-[#0f7a26] tabular-nums">
                {currentEvent.new_score} pts
              </span>
              {currentEvent.rank_delta && currentEvent.rank_delta > 0 ? (
                <span className="tabular-nums">
                  {' '}
                  (climbed +{currentEvent.rank_delta} to #{currentEvent.new_rank})
                </span>
              ) : currentEvent.new_rank ? (
                <span className="tabular-nums"> (Rank #{currentEvent.new_rank})</span>
              ) : null}
              .
            </span>
          ),
        };
      case 'FORMULA_UPDATED':
        return {
          icon: <Sliders className="h-4 w-4 text-primary" aria-hidden="true" />,
          title: 'Scoring formula updated',
          desc: (
            <span className="tabular-nums">
              Institutional weights revised (v{currentEvent.version}). Student ranks
              recalculated.
            </span>
          ),
        };
      case 'STUDENT_VERIFIED':
        return {
          icon: (
            <CheckCircle2 className="h-4 w-4 text-sticker-green" aria-hidden="true" />
          ),
          title: 'Student verified',
          desc: (
            <span>
              <strong className="font-semibold text-ink">
                {currentEvent.student_name}
              </strong>{' '}
              was verified and added to public rankings.
            </span>
          ),
        };
      default:
        return {
          icon: <Activity className="h-4 w-4 text-ink-muted" aria-hidden="true" />,
          title: 'Rankings refreshed',
          desc: <span>{currentEvent.message || 'Leaderboard data updated.'}</span>,
        };
    }
  };

  const content = renderContent();

  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-between gap-3 rounded-md border border-hairline bg-surface px-3.5 py-2.5 shadow-level-1 text-[13px] text-ink-secondary"
    >
      <div className="flex items-center gap-2.5 min-w-0">
        <div className="shrink-0">{content.icon}</div>
        <p className="truncate sm:whitespace-normal">
          <span className="font-semibold text-ink">{content.title}: </span>
          {content.desc}
        </p>
      </div>
      <button
        type="button"
        onClick={() => {
          setVisible(false);
          if (onDismissRef.current) onDismissRef.current();
        }}
        className="shrink-0 rounded-md p-1 text-ink-muted hover:text-ink hover:bg-canvas-soft transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary cursor-pointer"
        aria-label="Dismiss notification"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
};
