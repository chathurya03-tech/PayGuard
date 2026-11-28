import Decimal from 'decimal.js';

export function formatINR(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '₹0.00';
  try {
    const d = new Decimal(value);
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(d.toNumber());
  } catch {
    return `₹${value}`;
  }
}

export function mulMoney(qty: string, price: string): string {
  try {
    return new Decimal(qty || 0).mul(new Decimal(price || 0)).toFixed(2, Decimal.ROUND_HALF_UP);
  } catch {
    return '0.00';
  }
}

export function sumMoney(values: string[]): string {
  return values
    .reduce((acc, v) => {
      try {
        return acc.plus(new Decimal(v || 0));
      } catch {
        return acc;
      }
    }, new Decimal(0))
    .toFixed(2, Decimal.ROUND_HALF_UP);
}
