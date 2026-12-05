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

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  children: React.ReactNode;
  variant?: StickerVariant;
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({
  children,
  variant = 'default',
  className = '',
  ...props
}) => {
  const variantStyles: Record<StickerVariant, string> = {
    sky: 'bg-sticker-sky/15 text-[#0057a8] border-sticker-sky/35',
    purple: 'bg-sticker-purple/25 text-sticker-purple-deep border-sticker-purple/50',
    pink: 'bg-sticker-pink/15 text-[#9c0065] border-sticker-pink/35',
    orange: 'bg-sticker-orange/12 text-sticker-orange-deep border-sticker-orange/30',
    teal: 'bg-sticker-teal/12 text-[#115e5b] border-sticker-teal/30',
    green: 'bg-sticker-green/12 text-[#0d6820] border-sticker-green/30',
    brown: 'bg-sticker-brown/12 text-sticker-brown border-sticker-brown/25',
    indigo: 'bg-secondary/10 text-secondary border-secondary/20',
    default: 'bg-canvas-soft text-ink-secondary border-hairline',
  };

  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium leading-4 border ${variantStyles[variant]} ${className}`}
      {...props}
    >
      {children}
    </span>
  );
};
