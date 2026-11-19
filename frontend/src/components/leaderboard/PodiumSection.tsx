import React from 'react';
import { Crown, Medal, Award, User, ExternalLink } from 'lucide-react';
import { Badge } from '../ui/Badge';
import type { LeaderboardStudentItem, PodiumResponse } from '../../types';

interface PodiumSectionProps {
  podium: PodiumResponse | null;
  dimensionName: string;
  onSelectStudent: (student: LeaderboardStudentItem) => void;
}

export const PodiumSection: React.FC<PodiumSectionProps> = ({
  podium,
  dimensionName,
  onSelectStudent,
}) => {
  if (!podium || (!podium.rank_1 && !podium.rank_2 && !podium.rank_3)) {
    return null;
  }

  const renderCard = (
    student: LeaderboardStudentItem | null,
    rank: 1 | 2 | 3,
    extraClasses = ''
  ) => {
    if (!student) {
      return (
        <div
          className={`flex flex-col items-center justify-center p-6 rounded-2xl border border-dashed border-hairline bg-surface/50 text-center min-h-[220px] ${extraClasses}`}
        >
          <div className="w-12 h-12 rounded-full bg-canvas-soft border border-hairline flex items-center justify-center text-ink-muted mb-3">
            #{rank}
          </div>
          <span className="text-xs font-semibold text-ink-muted">Awaiting Ranker</span>
          <span className="text-[11px] text-ink-faint mt-0.5">
            Verified podium slot
          </span>
        </div>
      );
    }

    const isGold = rank === 1;
    const isSilver = rank === 2;
    const isBronze = rank === 3;

    return (
      <div
        onClick={() => onSelectStudent(student)}
        className={`group relative cursor-pointer flex flex-col items-center p-6 rounded-2xl border transition-all duration-300 hover:-translate-y-1 hover:shadow-level-2 ${
          isGold
            ? 'border-amber-400/80 bg-gradient-to-b from-amber-500/10 via-surface to-surface shadow-level-1 sm:-translate-y-3 z-10'
            : isSilver
              ? 'border-slate-300 bg-surface'
              : 'border-orange-300/80 bg-surface'
        } ${extraClasses}`}
      >
        {/* Top Floating Rank Icon */}
        <div className="absolute -top-4 flex items-center justify-center">
          {isGold && (
            <div className="flex items-center space-x-1 px-3 py-1 rounded-full bg-amber-400 text-ink text-xs font-bold shadow-sm">
              <Crown className="h-3.5 w-3.5 fill-current" />
              <span>Rank #1</span>
            </div>
          )}
          {isSilver && (
            <div className="flex items-center space-x-1 px-2.5 py-0.5 rounded-full bg-slate-200 text-slate-800 text-[11px] font-bold shadow-sm">
              <Medal className="h-3.5 w-3.5 text-slate-600" />
              <span>Rank #2</span>
            </div>
          )}
          {isBronze && (
            <div className="flex items-center space-x-1 px-2.5 py-0.5 rounded-full bg-orange-200 text-orange-900 text-[11px] font-bold shadow-sm">
              <Award className="h-3.5 w-3.5 text-orange-700" />
              <span>Rank #3</span>
            </div>
          )}
        </div>

        {/* Avatar or Initial circle */}
        <div className="mt-2 relative">
          <div
            className={`w-16 h-16 rounded-full flex items-center justify-center font-bold text-lg border-2 shadow-sm ${
              isGold
                ? 'bg-amber-100 text-amber-900 border-amber-400'
                : isSilver
                  ? 'bg-slate-100 text-slate-800 border-slate-300'
                  : 'bg-orange-100 text-orange-900 border-orange-300'
            }`}
          >
            {student.name
              .split(' ')
              .map((n) => n[0])
              .join('')
              .slice(0, 2)
              .toUpperCase() || <User className="h-7 w-7" />}
          </div>
        </div>

        {/* Name and Degree */}
        <div className="mt-3 text-center w-full">
          <h3 className="font-bold text-ink text-base tracking-heading-3 group-hover:text-primary transition-colors truncate">
            {student.name}
          </h3>
          <p className="text-xs text-ink-muted mt-0.5 font-mono">
            {student.registration_number}
          </p>
          <div className="flex items-center justify-center gap-1.5 mt-2 flex-wrap">
            <Badge variant="sky">{student.program}</Badge>
            <Badge variant="default">{student.branch}</Badge>
            <Badge variant="purple">{student.batch}</Badge>
          </div>
        </div>

        {/* Score Pill */}
        <div className="mt-4 pt-3 border-t border-hairline w-full text-center">
          <span className="text-[10px] uppercase font-semibold text-ink-muted tracking-eyebrow block">
            {dimensionName} Score
          </span>
          <span
            className={`font-mono text-2xl font-black ${
              isGold
                ? 'text-amber-600'
                : isSilver
                  ? 'text-slate-700'
                  : 'text-orange-600'
            }`}
          >
            {student.dimension_score.toFixed(1)}
            <span className="text-xs font-normal text-ink-muted ml-0.5">pts</span>
          </span>
        </div>

        {/* Badges */}
        {student.top_badges.length > 0 && (
          <div className="flex flex-wrap items-center justify-center gap-1 mt-2.5">
            {student.top_badges.map((b) => (
              <span
                key={b}
                className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-canvas-soft border border-hairline text-ink-secondary"
              >
                {b}
              </span>
            ))}
          </div>
        )}

        {/* View Profile Hover Prompt */}
        <span className="mt-3 text-[11px] font-medium text-primary inline-flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
          View Showcase <ExternalLink className="h-3 w-3" />
        </span>
      </div>
    );
  };

  return (
    <div className="mb-10">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-end max-w-4xl mx-auto pt-6">
        {/* Silver Pedestal (Rank 2) - Left */}
        <div className="order-2 md:order-1">{renderCard(podium.rank_2, 2)}</div>

        {/* Gold Pedestal (Rank 1) - Center */}
        <div className="order-1 md:order-2">{renderCard(podium.rank_1, 1)}</div>

        {/* Bronze Pedestal (Rank 3) - Right */}
        <div className="order-3 md:order-3">{renderCard(podium.rank_3, 3)}</div>
      </div>
    </div>
  );
};
