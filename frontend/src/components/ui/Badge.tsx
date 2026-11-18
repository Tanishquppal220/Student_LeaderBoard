import React from 'react';

export type StickerVariant =
  | 'sky'
  | 'purple'
  | 'pink'
  | 'orange'
  | 'teal'
  | 'green'
  | 'brown'
  | 'indigo'
  | 'default';

interface BadgeProps {
  children: React.ReactNode;
  variant?: StickerVariant;
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({
  children,
  variant = 'default',
  className = '',
}) => {
  const variantStyles: Record<StickerVariant, string> = {
    sky: 'bg-sticker-sky/15 text-[#0060b9] border-sticker-sky/30',
    purple: 'bg-sticker-purple/25 text-[#4a157d] border-sticker-purple/40',
    pink: 'bg-sticker-pink/15 text-[#b30077] border-sticker-pink/30',
    orange: 'bg-sticker-orange/15 text-[#9e3a00] border-sticker-orange/30',
    teal: 'bg-sticker-teal/15 text-[#146b68] border-sticker-teal/30',
    green: 'bg-sticker-green/15 text-[#0f7a26] border-sticker-green/30',
    brown: 'bg-sticker-brown/15 text-[#523410] border-sticker-brown/30',
    indigo: 'bg-secondary/10 text-secondary border-secondary/20',
    default: 'bg-canvas-soft text-ink-secondary border-hairline',
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${variantStyles[variant]} ${className}`}
    >
      {children}
    </span>
  );
};
