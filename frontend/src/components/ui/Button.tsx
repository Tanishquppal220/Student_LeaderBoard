import React from 'react';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'utility' | 'danger' | 'ghost';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
}

export const Button: React.FC<ButtonProps> = ({
  children,
  variant = 'primary',
  size = 'md',
  isLoading = false,
  className = '',
  disabled,
  ...props
}) => {
  const baseStyles =
    'inline-flex items-center justify-center gap-2 font-medium transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-50 disabled:cursor-not-allowed select-none cursor-pointer';

  const variants: Record<NonNullable<ButtonProps['variant']>, string> = {
    // Notion primary blue pill for marketing / primary CTAs
    primary:
      'bg-primary text-on-primary border border-transparent rounded-full hover:bg-primary-active active:bg-primary-active',
    // Notion secondary pill
    secondary:
      'bg-surface text-ink border border-hairline rounded-full hover:bg-canvas-soft active:bg-[#eceae8]',
    // Notion 8px utility button for nav, tables, dialogs
    utility:
      'bg-surface text-ink border border-hairline rounded-md hover:bg-canvas-soft active:bg-[#eceae8]',
    // Danger utility button
    danger:
      'bg-[#fef2f2] text-[#b91c1c] border border-[#fecaca] rounded-md hover:bg-[#fee2e2] active:bg-[#fecaca]',
    // Quiet ghost action
    ghost:
      'bg-transparent text-ink-secondary border border-transparent rounded-md hover:text-ink hover:bg-canvas-soft active:bg-[#eceae8]',
  };

  const isCompact =
    variant === 'utility' || variant === 'danger' || variant === 'ghost';

  const sizes: Record<NonNullable<ButtonProps['size']>, string> = {
    sm: isCompact
      ? 'text-[13px] leading-5 px-3 py-1'
      : 'text-[13px] leading-5 px-3.5 py-1.5',
    md: isCompact ? 'text-sm px-3.5 py-1.5' : 'text-[15px] leading-6 px-5 py-2',
    lg: isCompact ? 'text-sm px-4 py-2' : 'text-base px-6 py-2.5',
  };

  return (
    <button
      className={`${baseStyles} ${variants[variant]} ${sizes[size]} ${className}`}
      disabled={disabled || isLoading}
      {...props}
    >
      {isLoading ? (
        <span className="inline-flex items-center gap-2">
          <svg
            className="animate-spin h-4 w-4 text-current"
            viewBox="0 0 24 24"
            fill="none"
            aria-hidden="true"
          >
            <circle
              className="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              strokeWidth="4"
            />
            <path
              className="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8v8H4z"
            />
          </svg>
          <span>Loading...</span>
        </span>
      ) : (
        children
      )}
    </button>
  );
};
