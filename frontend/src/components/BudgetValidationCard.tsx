import { CheckCircle2, AlertTriangle, Ban } from 'lucide-react';
import type { PurchaseRequestDetail } from '@/lib/types';
import { cn, formatDateTime, formatMoney } from '@/lib/utils';
import { Card } from '@/components/ui';

interface BudgetValidationCardProps {
  pr: Pick<
    PurchaseRequestDetail,
    'status' | 'currency' | 'approved_amount' | 'approved_at' | 'budget_check'
  >;
  potentialSavingsMinor?: number;
}

/**
 * Status-aware budget summary panel.
 *
 * - DRAFT / PENDING_APPROVAL: shows prospective check (available, proposed, projected remaining/shortfall).
 * - APPROVED: shows final approved amount and current remaining department balance WITHOUT subtracting again.
 * - REJECTED / CANCELLED: clearly indicates no department budget was deducted.
 */
export function BudgetValidationCard({
  pr,
  potentialSavingsMinor = 0,
}: BudgetValidationCardProps) {
  const { budget_check: check, status, currency } = pr;
  const isApproved = status === 'APPROVED';
  const isRejected = status === 'REJECTED';
  const isCancelled = status === 'CANCELLED';
  const isProspective = status === 'DRAFT' || status === 'PENDING_APPROVAL';

  return (
    <Card className="p-5 flex flex-col justify-between space-y-4">
      <div>
        <div className="flex items-center justify-between gap-2 mb-3">
          <h3 className="text-sm font-semibold text-slate-900">
            {isProspective ? 'Budget Validation' : 'Budget Impact'}
          </h3>

          {isProspective &&
            (check.sufficient ? (
              <span className="inline-flex items-center gap-1 rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-medium text-emerald-700 whitespace-nowrap">
                <CheckCircle2 className="h-3 w-3" /> Within Budget
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded bg-rose-50 border border-rose-200 px-2 py-0.5 text-[11px] font-medium text-rose-700 whitespace-nowrap">
                <AlertTriangle className="h-3 w-3" /> Insufficient Budget
              </span>
            ))}

          {isApproved && (
            <span className="inline-flex items-center gap-1 rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-medium text-emerald-700 whitespace-nowrap">
              <CheckCircle2 className="h-3 w-3" /> Budget Deducted
            </span>
          )}

          {(isRejected || isCancelled) && (
            <span className="inline-flex items-center gap-1 rounded bg-slate-100 border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700 whitespace-nowrap">
              <Ban className="h-3 w-3" /> No Budget Deducted
            </span>
          )}
        </div>

        {isProspective && (
          <dl className="space-y-2 text-xs">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Current Available ({check.department_code})</dt>
              <dd className="font-medium text-slate-900 tabular-nums whitespace-nowrap">
                {formatMoney(check.available_budget, currency)}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Proposed Purchase Amount</dt>
              <dd className="font-medium text-slate-900 tabular-nums whitespace-nowrap">
                {formatMoney(check.requested_amount, currency)}
              </dd>
            </div>
            <div className="flex justify-between gap-2 pt-2 border-t border-slate-100">
              <dt className="text-slate-600 font-medium">
                {check.sufficient ? 'Projected Remaining Budget' : 'Projected Shortfall'}
              </dt>
              <dd
                className={cn(
                  'font-semibold tabular-nums whitespace-nowrap',
                  check.sufficient ? 'text-emerald-700' : 'text-rose-700',
                )}
              >
                {formatMoney(
                  check.sufficient ? check.remaining_after_purchase : check.shortfall,
                  currency,
                )}
              </dd>
            </div>
          </dl>
        )}

        {isApproved && (
          <div className="space-y-3">
            <dl className="space-y-2 text-xs">
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Final Approved Amount</dt>
                <dd className="font-semibold text-slate-900 tabular-nums whitespace-nowrap">
                  {formatMoney(pr.approved_amount ?? check.requested_amount, currency)}
                </dd>
              </div>
              <div className="flex justify-between gap-2 pt-2 border-t border-slate-100">
                <dt className="text-slate-600 font-medium">
                  Current Remaining ({check.department_code})
                </dt>
                <dd className="font-semibold text-emerald-700 tabular-nums whitespace-nowrap">
                  {formatMoney(check.available_budget, currency)}
                </dd>
              </div>
            </dl>
            <p className="rounded-md bg-slate-50 border border-slate-200 px-3 py-2 text-[11px] text-slate-600 leading-relaxed">
              This approved amount has already been deducted from the {check.department_code}{' '}
              department budget
              {pr.approved_at ? ` on ${formatDateTime(pr.approved_at)}` : ''}. The remaining
              balance above reflects the live post-approval budget.
            </p>
          </div>
        )}

        {(isRejected || isCancelled) && (
          <div className="space-y-3">
            <dl className="space-y-2 text-xs">
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Requested Amount</dt>
                <dd className="font-medium text-slate-900 tabular-nums whitespace-nowrap">
                  {formatMoney(check.requested_amount, currency)}
                </dd>
              </div>
              <div className="flex justify-between gap-2 pt-2 border-t border-slate-100">
                <dt className="text-slate-600 font-medium">
                  Current Available ({check.department_code})
                </dt>
                <dd className="font-semibold text-slate-900 tabular-nums whitespace-nowrap">
                  {formatMoney(check.available_budget, currency)}
                </dd>
              </div>
            </dl>
            <p className="rounded-md bg-slate-50 border border-slate-200 px-3 py-2 text-[11px] text-slate-600 leading-relaxed">
              This request was {isRejected ? 'rejected' : 'cancelled'}. No budget was deducted from{' '}
              {check.department_code}.
            </p>
          </div>
        )}
      </div>

      {potentialSavingsMinor > 0 && (
        <div className="rounded-md bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-900">
          <span className="font-semibold">Potential savings: </span>
          {formatMoney((potentialSavingsMinor / 100).toFixed(2), currency)} between lowest and
          highest quote.
        </div>
      )}
    </Card>
  );
}
