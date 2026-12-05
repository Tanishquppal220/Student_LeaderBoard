import React from 'react';

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, helperText, className = '', id, ...props }, ref) => {
    const generatedId = React.useId();
    const inputId = id || props.name || generatedId;
    const messageId = error || helperText ? `${inputId}-desc` : undefined;

    return (
      <div className="w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="block text-[13px] font-medium text-ink-secondary mb-1.5 leading-snug"
          >
            {label}
          </label>
        )}
        <input
          id={inputId}
          ref={ref}
          aria-invalid={error ? true : undefined}
          aria-describedby={messageId}
          className={`w-full rounded-xs border bg-surface px-3 py-1.5 text-sm text-ink placeholder:text-ink-faint transition-colors duration-150 focus:outline-none focus:ring-2 disabled:bg-canvas-soft disabled:text-ink-muted disabled:cursor-not-allowed ${
            error
              ? 'border-[#dc2626] focus:border-[#dc2626] focus:ring-[#dc2626]/20'
              : 'border-hairline hover:border-[#cfccc7] focus:border-primary focus:ring-primary/20'
          } ${className}`}
          {...props}
        />
        {error ? (
          <p id={messageId} role="alert" className="mt-1.5 text-xs text-[#b91c1c]">
            {error}
          </p>
        ) : helperText ? (
          <p id={messageId} className="mt-1.5 text-xs text-ink-muted">
            {helperText}
          </p>
        ) : null}
      </div>
    );
  }
);

Input.displayName = 'Input';
