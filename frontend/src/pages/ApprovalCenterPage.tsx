import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { CheckCircle2, XCircle, ShieldAlert, ArrowUpRight } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import type { PurchaseRequestSummary } from '@/lib/types';
import { formatDate, formatMoney } from '@/lib/utils';
import {
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  Label,
  Modal,
  PageHeader,
  Skeleton,
  SourceBadge,
  StatusBadge,
  Textarea,
} from '@/components/ui';

export function ApprovalCenterPage() {
  const { hasRole } = useAuth();
  const canApprove = hasRole('ADMIN', 'MANAGER');
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [approveTarget, setApproveTarget] = useState<PurchaseRequestSummary | null>(null);
  const [rejectTarget, setRejectTarget] = useState<PurchaseRequestSummary | null>(null);
  const [reason, setReason] = useState('');

  const {
    data: pending = [],
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['purchase-requests', 'PENDING_APPROVAL'],
    queryFn: () => api.listPurchaseRequests({ status: 'PENDING_APPROVAL', limit: 100 }),
    retry: 1,
  });

  const { data: recentReviewed = [] } = useQuery({
    queryKey: ['purchase-requests', 'APPROVED'],
    queryFn: () => api.listPurchaseRequests({ status: 'APPROVED', limit: 10 }),
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['purchase-requests'] });
    queryClient.invalidateQueries({ queryKey: ['departments'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    queryClient.invalidateQueries({ queryKey: ['purchase-orders'] });
    queryClient.invalidateQueries({ queryKey: ['audit-logs'] });
  };

  const approveMutation = useMutation({
    mutationFn: (id: string) => api.approvePurchaseRequest(id),
    onSuccess: (pr) => {
      invalidateAll();
      setApproveTarget(null);
      toast({
        title: `Approved ${pr.request_number}`,
        description: pr.purchase_order ? `Issued ${pr.purchase_order.po_number}` : undefined,
        variant: 'success',
      });
    },
    onError: (err) => {
      toast({
        title: 'Approval blocked',
        description: err instanceof ApiError ? err.message : 'Unable to approve request.',
        variant: 'error',
      });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: ({ id, text }: { id: string; text: string }) =>
      api.rejectPurchaseRequest(id, text),
    onSuccess: (pr) => {
      invalidateAll();
      setRejectTarget(null);
      setReason('');
      toast({ title: `Rejected ${pr.request_number}`, variant: 'info' });
    },
    onError: (err) => {
      toast({
        title: 'Rejection failed',
        description: err instanceof ApiError ? err.message : 'Unable to reject request.',
        variant: 'error',
      });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Approval Center"
        description="Human-in-the-loop review queue for pending purchase requests."
      />

      {!canApprove && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 flex items-start gap-2.5 text-xs text-amber-900">
          <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
          <span>
            You are viewing in read-only mode. Only authorized <strong>Finance Managers</strong>{' '}
            and <strong>Administrators</strong> can approve or reject purchase requests.
          </span>
        </div>
      )}

      {error && (
        <ErrorBanner
          message={error instanceof Error ? error.message : 'Unable to load pending approvals.'}
          onRetry={() => refetch()}
        />
      )}

      <Card>
        <CardHeader
          title={`Pending Approvals (${pending.length})`}
          description="Approvals are transaction-safe and strictly enforce department budget availability on the server."
        />
        {isLoading ? (
          <div className="p-5 space-y-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-16" />
            ))}
          </div>
        ) : pending.length === 0 ? (
          <EmptyState
            icon={<CheckCircle2 className="h-5 w-5" />}
            title="All caught up"
            description="There are no purchase requests currently waiting for approval."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-100 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left font-medium">Request</th>
                  <th className="px-5 py-3 text-left font-medium">Department</th>
                  <th className="px-5 py-3 text-left font-medium">Source</th>
                  <th className="px-5 py-3 text-right font-medium">Requested Amount</th>
                  <th className="px-5 py-3 text-center font-medium">Quotes</th>
                  <th className="px-5 py-3 text-right font-medium">Submitted</th>
                  <th className="px-5 py-3 text-right font-medium">Decision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pending.map((pr) => (
                  <tr key={pr.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 max-w-xs">
                      <Link
                        to={`/purchase-requests/${pr.id}`}
                        className="font-semibold text-navy-900 hover:text-emerald-700 inline-flex items-center gap-1"
                      >
                        {pr.request_number}
                        <ArrowUpRight className="h-3 w-3" />
                      </Link>
                      <p className="text-xs text-slate-600 truncate mt-0.5">{pr.title}</p>
                    </td>
                    <td className="px-5 py-3.5 whitespace-nowrap">
                      {pr.department_name} ({pr.department_code})
                    </td>
                    <td className="px-5 py-3.5">
                      <SourceBadge source={pr.source} />
                    </td>
                    <td className="px-5 py-3.5 text-right font-semibold text-slate-900 tabular-nums whitespace-nowrap">
                      {formatMoney(pr.estimated_amount, pr.currency)}
                    </td>
                    <td className="px-5 py-3.5 text-center text-slate-600 tabular-nums">
                      {pr.quote_count}
                    </td>
                    <td className="px-5 py-3.5 text-right text-xs text-slate-500 whitespace-nowrap">
                      {formatDate(pr.updated_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      {canApprove ? (
                        <div className="inline-flex items-center gap-2">
                          <Button
                            size="sm"
                            variant="danger"
                            onClick={() => {
                              setReason('');
                              setRejectTarget(pr);
                            }}
                          >
                            <XCircle className="h-3.5 w-3.5" />
                            Reject
                          </Button>
                          <Button
                            size="sm"
                            variant="emerald"
                            onClick={() => setApproveTarget(pr)}
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Approve
                          </Button>
                        </div>
                      ) : (
                        <Link
                          to={`/purchase-requests/${pr.id}`}
                          className="text-xs font-medium text-emerald-700 hover:underline"
                        >
                          Review
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {recentReviewed.length > 0 && (
        <Card>
          <CardHeader title="Recently Approved" description="Latest approved requests and issued POs" />
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <tbody className="divide-y divide-slate-100">
                {recentReviewed.map((pr) => (
                  <tr key={pr.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-medium text-navy-900 whitespace-nowrap">
                      <Link to={`/purchase-requests/${pr.id}`} className="hover:text-emerald-700">
                        {pr.request_number}
                      </Link>
                    </td>
                    <td className="px-5 py-3 text-slate-600 truncate max-w-sm">{pr.title}</td>
                    <td className="px-5 py-3"><StatusBadge status={pr.status} /></td>
                    <td className="px-5 py-3 text-right font-medium text-slate-900 tabular-nums whitespace-nowrap">
                      {formatMoney(pr.approved_amount ?? pr.estimated_amount, pr.currency)}
                    </td>
                    <td className="px-5 py-3 text-right text-xs text-slate-500 whitespace-nowrap">
                      {pr.po_number || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Approve Modal */}
      <Modal
        open={Boolean(approveTarget)}
        onClose={() => setApproveTarget(null)}
        title={`Approve ${approveTarget?.request_number ?? ''}`}
        description="Budget availability is verified atomically on the server before issuing a Purchase Order."
        size="sm"
      >
        {approveTarget && (
          <div className="space-y-4">
            <div className="rounded-md bg-slate-50 border border-slate-200 p-3 text-xs space-y-1">
              <p><strong>Title:</strong> {approveTarget.title}</p>
              <p><strong>Department:</strong> {approveTarget.department_name}</p>
              <p>
                <strong>Amount:</strong>{' '}
                {formatMoney(approveTarget.estimated_amount, approveTarget.currency)}
              </p>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setApproveTarget(null)}>Cancel</Button>
              <Button
                variant="emerald"
                loading={approveMutation.isPending}
                onClick={() => approveMutation.mutate(approveTarget.id)}
              >
                Confirm Approval
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Reject Modal */}
      <Modal
        open={Boolean(rejectTarget)}
        onClose={() => setRejectTarget(null)}
        title={`Reject ${rejectTarget?.request_number ?? ''}`}
        description="Provide a clear reason. No budget will be deducted."
        size="sm"
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!rejectTarget || reason.trim().length < 3) return;
            rejectMutation.mutate({ id: rejectTarget.id, text: reason.trim() });
          }}
          className="space-y-4"
        >
          <div>
            <Label htmlFor="ac-reason" required>Rejection Reason</Label>
            <Textarea
              id="ac-reason"
              rows={3}
              required
              minLength={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Explain why this request is rejected…"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setRejectTarget(null)}>Cancel</Button>
            <Button type="submit" variant="danger" loading={rejectMutation.isPending}>
              Confirm Rejection
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
