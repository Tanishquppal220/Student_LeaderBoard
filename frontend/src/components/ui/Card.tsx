import React from 'react';

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  elevated?: boolean;
}

export const Card: React.FC<CardProps> = ({
  children,
  elevated = false,
  className = '',
  ...props
}) => {
  return (
    <div
      className={`bg-surface rounded-lg border border-hairline p-6 ${
        elevated ? 'shadow-level-2' : 'shadow-level-1'
      } ${className}`}
      {...props}
    >
      {children}
    </div>
  );
};
