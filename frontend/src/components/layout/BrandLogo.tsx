import React from 'react';

interface BrandLogoProps {
  showWordmark?: boolean;
}

/** Shared StudentRank brand mark and optional wordmark. */
export const BrandLogo: React.FC<BrandLogoProps> = ({ showWordmark = true }) => (
  <span className="flex items-center gap-2.5 min-w-0">
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect
        x="1.25"
        y="1.25"
        width="21.5"
        height="21.5"
        rx="5"
        fill="#ffffff"
        stroke="#e6e6e6"
        strokeWidth="1.5"
      />
      <rect x="5.5" y="6.75" width="13" height="2.25" rx="1.125" fill="#0075de" />
      <rect x="5.5" y="10.875" width="9.5" height="2.25" rx="1.125" fill="#000000" />
      <rect x="5.5" y="15" width="6.25" height="2.25" rx="1.125" fill="#615d59" />
    </svg>
    {showWordmark && (
      <span className="text-[15px] font-semibold tracking-tight text-ink truncate">
        StudentRank
      </span>
    )}
  </span>
);
