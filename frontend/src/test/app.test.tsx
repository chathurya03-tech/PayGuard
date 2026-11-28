import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { formatINR, mulMoney, sumMoney } from '../lib/money';
import { StatusBadge } from '../components/StatusBadge';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import { LoginPage } from '../pages/LoginPage';

describe('Money decimal.js helpers', () => {
  it('computes exact line totals without float drift', () => {
    expect(mulMoney('100', '10500.00')).toBe('1050000.00');
    expect(mulMoney('0.1', '0.2')).toBe('0.02');
    expect(sumMoney(['1050000.00', '189000.00'])).toBe('1239000.00');
  });

  it('formats INR with en-IN grouping', () => {
    expect(formatINR('1050000.00')).toContain('10,50,000.00');
  });
});

describe('UI Components', () => {
  it('renders StatusBadge', () => {
    render(<StatusBadge status="FLAGGED" />);
    expect(screen.getByText('FLAGGED')).toBeInTheDocument();
  });

  it('renders LoginPage with demo credentials', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <ToastProvider>
            <LoginPage />
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByText('LedgerPilot')).toBeInTheDocument();
    expect(screen.getByText('Sign In')).toBeInTheDocument();
  });
});
