import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { formatMoney, formatPercent, statusLabel } from '@/lib/utils';
import { StatusBadge, SourceBadge } from '@/components/ui';
import App from '@/App';

describe('Indian currency and formatting helpers', () => {
  it('formats INR with Indian lakh grouping', () => {
    expect(formatMoney('600000.00', 'INR')).toBe('₹6,00,000.00');
    expect(formatMoney('247800.00', 'INR')).toBe('₹2,47,800.00');
    expect(formatMoney('17700.00', 'INR')).toBe('₹17,700.00');
  });

  it('handles null/empty gracefully', () => {
    expect(formatMoney(null, 'INR')).toBe('—');
    expect(formatMoney(undefined, 'INR')).toBe('—');
  });

  it('formats percentages and status labels', () => {
    expect(formatPercent(25)).toBe('25%');
    expect(formatPercent(33.33)).toBe('33.3%');
    expect(statusLabel('PENDING_APPROVAL')).toBe('Pending Approval');
  });
});

describe('Badge components', () => {
  it('renders status and source badges clearly', () => {
    render(
      <div>
        <StatusBadge status="APPROVED" />
        <StatusBadge status="PENDING_APPROVAL" />
        <SourceBadge source="MCP_CLAUDE" />
        <SourceBadge source="WEB_UI" />
      </div>,
    );
    expect(screen.getByText('Approved')).toBeInTheDocument();
    expect(screen.getByText('Pending Approval')).toBeInTheDocument();
    expect(screen.getByText('Claude MCP')).toBeInTheDocument();
    expect(screen.getByText('Web UI')).toBeInTheDocument();
  });
});

describe('Authentication and protected routing', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('redirects unauthenticated users to the SpendPilot login screen', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /sign in to spendpilot/i })).toBeInTheDocument();
    });
    expect(screen.getByLabelText(/work email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
  });

  it('displays server error on invalid credentials', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: { code: 'UNAUTHORIZED', message: 'Invalid email or password' },
        }),
        { status: 401, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    render(<App />);
    await waitFor(() => {
      expect(screen.getByLabelText(/work email/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/work email/i), {
      target: { value: 'wrong@spendpilot.demo' },
    });
    fireEvent.change(screen.getByLabelText(/password/i), {
      target: { value: 'wrongpass' },
    });
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Invalid email or password');
    });
  });
});
