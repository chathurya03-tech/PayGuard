import React from 'react';

export function formatINR(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '₹0.00';
  const num = typeof value === 'number' ? value : Number(value);
  if (Number.isNaN(num)) return `₹${value}`;
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

export const Money: React.FC<{ value: string | number | null | undefined; className?: string }> = ({
  value,
  className = '',
}) => <span className={`tabular-nums ${className}`}>{formatINR(value)}</span>;
