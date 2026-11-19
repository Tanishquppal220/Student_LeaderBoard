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
    'inline-flex items-center justify-center font-medium transition-all duration-150 focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed select-none';

  const variants = {
    // Notion primary blue pill
    primary:
      'bg-primary text-white rounded-full hover:bg-primary-active active:scale-95 shadow-sm',
    // Notion secondary pill
    secondary:
      'bg-surface text-ink border border-hairline rounded-full hover:bg-canvas-soft active:scale-95 shadow-sm',
    // Notion 8px utility button for nav, tables, dialogs
    utility:
      'bg-surface text-ink border border-hairline rounded-md hover:bg-canvas-soft active:bg-gray-100',
    // Danger utility button
    danger:
      'bg-red-50 text-red-600 border border-red-200 rounded-md hover:bg-red-100 active:bg-red-200',
    // Ghost
    ghost: 'text-ink-secondary hover:text-ink hover:bg-canvas-soft rounded-md',
  };

  const sizes = {
    sm: 'text-xs px-2.5 py-1',
    md:
      variant === 'utility' || variant === 'danger'
        ? 'text-sm px-3.5 py-1.5'
        : 'text-sm px-4 py-2',
    lg: 'text-base px-6 py-2.5',
  };

  return (
    <button
      className={`${baseStyles} ${variants[variant]} ${sizes[size]} ${className}`}
      disabled={disabled || isLoading}
      {...props}
    >
      {isLoading ? (
        <span className="flex items-center space-x-2">
          <svg
            className="animate-spin h-4 w-4 text-current"
            viewBox="0 0 24 24"
            fill="none"
          >
            <circle
              className="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              strokeWidth="4"
            ></circle>
            <path
              className="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8v8H4z"
            ></path>
          </svg>
          <span>Loading...</span>
        </span>
      ) : (
        children
      )}
    </button>
  );
};
