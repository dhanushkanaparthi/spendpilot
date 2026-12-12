import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { BudgetValidationCard } from '@/components/BudgetValidationCard';

const baseCheck = {
  department_code: 'ENG',
  currency: 'INR',
  requested_amount_minor: 24780000,
  available_budget_minor: 35220000,
  requested_amount: '247800.00',
  available_budget: '352200.00',
  sufficient: true,
  shortfall_minor: 0,
  shortfall: '0.00',
  remaining_after_purchase_minor: 10440000,
  remaining_after_purchase: '104400.00',
};

describe('BudgetValidationCard (status-aware regression suite)', () => {
  it('APPROVED: shows final approved amount and live remaining budget without double subtraction', () => {
    render(
      <BudgetValidationCard
        pr={{
          status: 'APPROVED',
          currency: 'INR',
          approved_amount: '247800.00',
          approved_at: '2026-12-12T19:50:00Z',
          budget_check: baseCheck,
        }}
        potentialSavingsMinor={1770000}
      />,
    );

    expect(screen.getByText('Budget Impact')).toBeInTheDocument();
    expect(screen.getByText('Budget Deducted')).toBeInTheDocument();
    expect(screen.getByText('Final Approved Amount')).toBeInTheDocument();
    expect(screen.getByText('₹2,47,800.00')).toBeInTheDocument();
    expect(screen.getByText('Current Remaining (ENG)')).toBeInTheDocument();
    expect(screen.getByText('₹3,52,200.00')).toBeInTheDocument();
    // Regression: must NOT display double-subtracted ₹1,04,400.00 or prospective badge
    expect(screen.queryByText('₹1,04,400.00')).not.toBeInTheDocument();
    expect(screen.queryByText('Within Budget')).not.toBeInTheDocument();
    expect(screen.queryByText('Insufficient Budget')).not.toBeInTheDocument();
    expect(screen.getByText(/₹17,700\.00/)).toBeInTheDocument();
  });

  it('DRAFT: shows prospective available, proposed, and projected remaining budget', () => {
    render(
      <BudgetValidationCard
        pr={{
          status: 'DRAFT',
          currency: 'INR',
          approved_amount: null,
          approved_at: null,
          budget_check: {
            ...baseCheck,
            available_budget_minor: 60000000,
            available_budget: '600000.00',
            remaining_after_purchase_minor: 35220000,
            remaining_after_purchase: '352200.00',
          },
        }}
      />,
    );

    expect(screen.getByText('Budget Validation')).toBeInTheDocument();
    expect(screen.getByText('Within Budget')).toBeInTheDocument();
    expect(screen.getByText('Current Available (ENG)')).toBeInTheDocument();
    expect(screen.getByText('₹6,00,000.00')).toBeInTheDocument();
    expect(screen.getByText('Proposed Purchase Amount')).toBeInTheDocument();
    expect(screen.getByText('₹2,47,800.00')).toBeInTheDocument();
    expect(screen.getByText('Projected Remaining Budget')).toBeInTheDocument();
    expect(screen.getByText('₹3,52,200.00')).toBeInTheDocument();
  });

  it('PENDING_APPROVAL: shows prospective validation check', () => {
    render(
      <BudgetValidationCard
        pr={{
          status: 'PENDING_APPROVAL',
          currency: 'INR',
          approved_amount: null,
          approved_at: null,
          budget_check: baseCheck,
        }}
      />,
    );

    expect(screen.getByText('Budget Validation')).toBeInTheDocument();
    expect(screen.getByText('Within Budget')).toBeInTheDocument();
    expect(screen.getByText('Projected Remaining Budget')).toBeInTheDocument();
    expect(screen.getByText('₹1,04,400.00')).toBeInTheDocument();
  });

  it('Over-budget PENDING_APPROVAL: shows Insufficient Budget badge and shortfall', () => {
    render(
      <BudgetValidationCard
        pr={{
          status: 'PENDING_APPROVAL',
          currency: 'INR',
          approved_amount: null,
          approved_at: null,
          budget_check: {
            department_code: 'ENG',
            currency: 'INR',
            requested_amount_minor: 40000000,
            available_budget_minor: 35220000,
            requested_amount: '400000.00',
            available_budget: '352200.00',
            sufficient: false,
            shortfall_minor: 4780000,
            shortfall: '47800.00',
            remaining_after_purchase_minor: -4780000,
            remaining_after_purchase: '-47800.00',
          },
        }}
      />,
    );

    expect(screen.getByText('Insufficient Budget')).toBeInTheDocument();
    expect(screen.getByText('Projected Shortfall')).toBeInTheDocument();
    expect(screen.getByText('₹47,800.00')).toBeInTheDocument();
  });

  it('REJECTED: clearly indicates no budget was deducted', () => {
    render(
      <BudgetValidationCard
        pr={{
          status: 'REJECTED',
          currency: 'INR',
          approved_amount: null,
          approved_at: null,
          budget_check: baseCheck,
        }}
      />,
    );

    expect(screen.getByText('Budget Impact')).toBeInTheDocument();
    expect(screen.getByText('No Budget Deducted')).toBeInTheDocument();
    expect(screen.getByText(/No budget was deducted from ENG/i)).toBeInTheDocument();
    expect(screen.queryByText('₹1,04,400.00')).not.toBeInTheDocument();
  });
});
