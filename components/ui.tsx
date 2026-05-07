'use client';

import { ReactNode } from 'react';

interface CardProps {
  children: ReactNode;
  className?: string;
}

export function Card({ children, className = '' }: CardProps) {
  return (
    <div className={`bg-foreground/5 border border-foreground/10 rounded-lg p-6 ${className}`}>
      {children}
    </div>
  );
}

export function Button({
  children,
  variant = 'primary',
  disabled = false,
  className = '',
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' }) {
  const baseClasses =
    'px-4 py-2 rounded-lg font-semibold transition-opacity disabled:opacity-50 disabled:cursor-not-allowed';
  const variantClasses =
    variant === 'primary'
      ? 'bg-primary text-primary-foreground hover:opacity-90'
      : 'bg-secondary text-secondary-foreground hover:opacity-90';

  return (
    <button
      disabled={disabled}
      className={`${baseClasses} ${variantClasses} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Input({
  label,
  error,
  className = '',
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & {
  label?: string;
  error?: string;
}) {
  return (
    <div className="space-y-2">
      {label && <label className="block text-sm font-medium">{label}</label>}
      <input
        className={`px-4 py-2 bg-foreground/10 border border-foreground/20 rounded-lg text-foreground placeholder:text-foreground/50 focus:outline-none focus:border-primary w-full ${className}`}
        {...props}
      />
      {error && <p className="text-red-400 text-sm">{error}</p>}
    </div>
  );
}

export function Alert({
  type = 'info',
  message,
}: {
  type?: 'success' | 'error' | 'info' | 'warning';
  message: string;
}) {
  const colorMap = {
    success: 'bg-green-500/10 border-green-500/20 text-green-400',
    error: 'bg-red-500/10 border-red-500/20 text-red-400',
    info: 'bg-blue-500/10 border-blue-500/20 text-blue-400',
    warning: 'bg-yellow-500/10 border-yellow-500/20 text-yellow-400',
  };

  return (
    <div className={`${colorMap[type]} border rounded-lg p-4`}>
      {message}
    </div>
  );
}

export function Badge({ children, variant = 'primary' }: { children: ReactNode; variant?: 'primary' | 'secondary' }) {
  const variantClasses =
    variant === 'primary' ? 'bg-primary/20 text-primary' : 'bg-secondary/20 text-secondary';
  return <span className={`px-2 py-1 rounded text-xs font-semibold ${variantClasses}`}>{children}</span>;
}
