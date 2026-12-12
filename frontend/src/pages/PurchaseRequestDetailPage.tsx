import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  Plus,
  Pencil,
  Send,
  Download,
  Award,
  Trash2,
  Info,
} from 'lucide-react';
import { BudgetValidationCard } from '@/components/BudgetValidationCard';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import type { QuoteLineItemInput, VendorQuote } from '@/lib/types';
import { cn, formatDateTime, formatMoney } from '@/lib/utils';
import {
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  Input,
  Label,
  Modal,
  Skeleton,
  SourceBadge,
  StatusBadge,
  Textarea,
} from '@/components/ui';

export function PurchaseRequestDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { hasRole } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const canEdit = hasRole('ADMIN', 'MANAGER', 'REQUESTER');
  const canApprove = hasRole('ADMIN', 'MANAGER');

  const [editPrOpen, setEditPrOpen] = useState(false);
  const [prTitle, setPrTitle] = useState('');
  const [prCategory, setPrCategory] = useState('');
  const [prDesc, setPrDesc] = useState('');
  const [prNotes, setPrNotes] = useState('');

  const [quoteModalOpen, setQuoteModalOpen] = useState(false);
  const [editingQuote, setEditingQuote] = useState<VendorQuote | null>(null);
  const [vName, setVName] = useState('');
  const [vEmail, setVEmail] = useState('');
  const [vRef, setVRef] = useState('');
  const [vDelivery, setVDelivery] = useState('');
  const [vPayment, setVPayment] = useState('');
  const [vWarranty, setVWarranty] = useState('');
  const [vTax, setVTax] = useState('0.00');
  const [vSubtotal, setVSubtotal] = useState('');
  const [vNotes, setVNotes] = useState('');
  const [vLineItems, setVLineItems] = useState<QuoteLineItemInput[]>([]);
  const [formError, setFormError] = useState<string | null>(null);

  const [approveOpen, setApproveOpen] = useState(false);
  const [rejectOpen, setRejectOpen] = useState(false);
  const [rejectionReason, setRejectionReason] = useState('');

  const {
    data: pr,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['purchase-request', id],
    queryFn: () => api.getPurchaseRequest(id!),
    enabled: Boolean(id),
    retry: 1,
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['purchase-request', id] });
    queryClient.invalidateQueries({ queryKey: ['purchase-requests'] });
    queryClient.invalidateQueries({ queryKey: ['departments'] });
    queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
    queryClient.invalidateQueries({ queryKey: ['purchase-orders'] });
    queryClient.invalidateQueries({ queryKey: ['audit-logs'] });
  };

  const updatePrMutation = useMutation({
    mutationFn: (payload: Parameters<typeof api.updatePurchaseRequest>[1]) =>
      api.updatePurchaseRequest(id!, payload),
    onSuccess: () => {
      invalidateAll();
      toast({ title: 'Purchase request updated', variant: 'success' });
      setEditPrOpen(false);
    },
    onError: (err) => {
      toast({
        title: 'Update failed',
        description: err instanceof ApiError ? err.message : 'Unable to update request.',
        variant: 'error',
      });
    },
  });

  const saveQuoteMutation = useMutation({
    mutationFn: async (payload: Parameters<typeof api.addQuote>[1]) => {
      if (editingQuote) {
        return api.updateQuote(editingQuote.id, payload);
      }
      return api.addQuote(id!, payload);
    },
    onSuccess: () => {
      invalidateAll();
      toast({
        title: editingQuote ? 'Vendor quotation updated' : 'Vendor quotation added',
        variant: 'success',
      });
      setQuoteModalOpen(false);
    },
    onError: (err) => {
      setFormError(err instanceof ApiError ? err.message : 'Failed to save quotation.');
    },
  });

  const submitMutation = useMutation({
    mutationFn: () => api.submitPurchaseRequest(id!),
    onSuccess: () => {
      invalidateAll();
      toast({
        title: 'Submitted for approval',
        description: 'A finance manager can now review and approve this request.',
        variant: 'success',
      });
    },
    onError: (err) => {
      toast({
        title: 'Cannot submit request',
        description: err instanceof ApiError ? err.message : 'Submission failed.',
        variant: 'error',
      });
    },
  });

  const approveMutation = useMutation({
    mutationFn: () => api.approvePurchaseRequest(id!),
    onSuccess: (updated) => {
      invalidateAll();
      setApproveOpen(false);
      toast({
        title: 'Purchase request approved',
        description: updated.purchase_order
          ? `Purchase Order ${updated.purchase_order.po_number} issued.`
          : 'Budget updated.',
        variant: 'success',
      });
    },
    onError: (err) => {
      toast({
        title: 'Approval blocked',
        description: err instanceof ApiError ? err.message : 'Approval failed.',
        variant: 'error',
      });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: () => api.rejectPurchaseRequest(id!, rejectionReason.trim()),
    onSuccess: () => {
      invalidateAll();
      setRejectOpen(false);
      setRejectionReason('');
      toast({ title: 'Purchase request rejected', variant: 'info' });
    },
    onError: (err) => {
      toast({
        title: 'Rejection failed',
        description: err instanceof ApiError ? err.message : 'Rejection failed.',
        variant: 'error',
      });
    },
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-32" />
        <Skeleton className="h-64" />
      </div>
    );
  }

  if (error || !pr) {
    return (
      <div className="space-y-4">
        <Link to="/purchase-requests" className="inline-flex items-center gap-1.5 text-xs text-slate-600 hover:text-slate-900">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Purchase Requests
        </Link>
        <ErrorBanner
          message={error instanceof Error ? error.message : 'Purchase request not found.'}
          onRetry={() => refetch()}
        />
      </div>
    );
  }

  const isEditable =
    canEdit && (pr.status === 'DRAFT' || pr.status === 'PENDING_APPROVAL');
  const lowestMinor =
    pr.quotes.length > 0 ? Math.min(...pr.quotes.map((q) => q.total_minor)) : null;
  const highestMinor =
    pr.quotes.length > 1 ? Math.max(...pr.quotes.map((q) => q.total_minor)) : null;
  const potentialSavingsMinor =
    lowestMinor !== null && highestMinor !== null && highestMinor > lowestMinor
      ? highestMinor - lowestMinor
      : 0;

  const openEditPr = () => {
    setPrTitle(pr.title);
    setPrCategory(pr.category);
    setPrDesc(pr.description || '');
    setPrNotes(pr.recommendation_notes || '');
    setEditPrOpen(true);
  };

  const openAddQuote = () => {
    setFormError(null);
    setEditingQuote(null);
    setVName('');
    setVEmail('');
    setVRef('');
    setVDelivery('');
    setVPayment('Net 30');
    setVWarranty('');
    setVTax('0.00');
    setVSubtotal('');
    setVNotes('');
    setVLineItems([{ description: '', quantity: '1', unit_price: '' }]);
    setQuoteModalOpen(true);
  };

  const openEditQuote = (q: VendorQuote) => {
    setFormError(null);
    setEditingQuote(q);
    setVName(q.vendor_name);
    setVEmail(q.vendor_email || '');
    setVRef(q.quote_reference || '');
    setVDelivery(q.delivery_days !== null ? String(q.delivery_days) : '');
    setVPayment(q.payment_terms || '');
    setVWarranty(q.warranty_terms || '');
    setVTax(q.tax);
    setVSubtotal(q.subtotal);
    setVNotes(q.notes || '');
    setVLineItems(
      q.line_items.map((li) => ({
        description: li.description,
        quantity: li.quantity,
        unit_price: li.unit_price,
      })),
    );
    setQuoteModalOpen(true);
  };

  const handleSaveQuote = (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const cleanedItems = vLineItems.filter((li) => li.description.trim() && li.unit_price.trim());
    if (cleanedItems.length === 0 && !vSubtotal.trim()) {
      setFormError('Add at least one line item or enter a subtotal.');
      return;
    }
    saveQuoteMutation.mutate({
      vendor_name: vName.trim(),
      vendor_email: vEmail.trim() || null,
      quote_reference: vRef.trim() || null,
      currency: pr.currency,
      subtotal: cleanedItems.length === 0 ? vSubtotal.trim() : null,
      tax: vTax.trim() || '0.00',
      delivery_days: vDelivery.trim() ? Number(vDelivery) : null,
      payment_terms: vPayment.trim() || null,
      warranty_terms: vWarranty.trim() || null,
      notes: vNotes.trim() || null,
      line_items: cleanedItems,
    });
  };

  const handleDownloadPdf = async () => {
    if (!pr.purchase_order) return;
    try {
      await api.downloadPurchaseOrderPdf(pr.purchase_order.id, pr.purchase_order.po_number);
      toast({ title: `Downloaded ${pr.purchase_order.po_number}.pdf`, variant: 'success' });
    } catch (err) {
      toast({
        title: 'PDF download failed',
        description: err instanceof ApiError ? err.message : 'Unable to download PDF.',
        variant: 'error',
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <Link
            to="/purchase-requests"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900 mb-2"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Purchase Requests
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-semibold text-slate-900 tracking-tight">
              {pr.request_number}
            </h1>
            <StatusBadge status={pr.status} />
            <SourceBadge source={pr.source} />
          </div>
          <p className="text-sm text-slate-600 mt-1">{pr.title}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isEditable && (
            <Button variant="secondary" size="sm" onClick={openEditPr}>
              <Pencil className="h-3.5 w-3.5" />
              Edit Details
            </Button>
          )}
          {canEdit && pr.status === 'DRAFT' && (
            <Button
              variant="emerald"
              size="sm"
              loading={submitMutation.isPending}
              disabled={!pr.selected_quote_id}
              title={!pr.selected_quote_id ? 'Select a preferred vendor first' : undefined}
              onClick={() => submitMutation.mutate()}
            >
              <Send className="h-3.5 w-3.5" />
              Submit for Approval
            </Button>
          )}
          {canApprove && pr.status === 'PENDING_APPROVAL' && (
            <>
              <Button variant="danger" size="sm" onClick={() => setRejectOpen(true)}>
                Reject
              </Button>
              <Button
                variant="emerald"
                size="sm"
                disabled={!pr.budget_check.sufficient || !pr.selected_quote_id}
                onClick={() => setApproveOpen(true)}
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Approve & Issue PO
              </Button>
            </>
          )}
          {pr.purchase_order && (
            <Button variant="primary" size="sm" onClick={handleDownloadPdf}>
              <Download className="h-3.5 w-3.5" />
              Download {pr.purchase_order.po_number}.pdf
            </Button>
          )}
        </div>
      </div>

      {/* Overview & Budget Validation Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="lg:col-span-2 p-5 space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
            <div>
              <p className="text-slate-500">Department</p>
              <p className="font-semibold text-slate-900 mt-0.5">
                {pr.department_name} ({pr.department_code})
              </p>
            </div>
            <div>
              <p className="text-slate-500">Category</p>
              <p className="font-semibold text-slate-900 mt-0.5">{pr.category}</p>
            </div>
            <div>
              <p className="text-slate-500">Requested Amount</p>
              <p className="font-semibold text-slate-900 mt-0.5 tabular-nums">
                {formatMoney(pr.approved_amount ?? pr.estimated_amount, pr.currency)}
              </p>
            </div>
            <div>
              <p className="text-slate-500">Created On</p>
              <p className="font-medium text-slate-700 mt-0.5">{formatDateTime(pr.created_at)}</p>
            </div>
          </div>

          {pr.description && (
            <div className="pt-3 border-t border-slate-100">
              <p className="text-xs font-medium text-slate-500 mb-1">Business Justification</p>
              <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">
                {pr.description}
              </p>
            </div>
          )}

          {pr.recommendation_notes && (
            <div className="rounded-md border border-sky-200 bg-sky-50/70 px-3.5 py-2.5 flex items-start gap-2.5">
              <Info className="h-4 w-4 text-sky-700 shrink-0 mt-0.5" />
              <div className="text-xs text-sky-900 leading-relaxed">
                <span className="font-semibold">External Comparison Note: </span>
                {pr.recommendation_notes}
              </div>
            </div>
          )}

          {pr.status === 'APPROVED' && (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-900">
              Approved by <strong>{pr.approved_by_name}</strong> on{' '}
              {formatDateTime(pr.approved_at)} · Final amount:{' '}
              <strong>{formatMoney(pr.approved_amount, pr.currency)}</strong>
            </div>
          )}
          {pr.status === 'REJECTED' && (
            <div className="rounded-md border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-900">
              Rejected by <strong>{pr.rejected_by_name}</strong> on{' '}
              {formatDateTime(pr.rejected_at)}
              {pr.rejection_reason && <> — Reason: {pr.rejection_reason}</>}
            </div>
          )}
        </Card>

        {/* Status-aware Budget Panel */}
        <BudgetValidationCard pr={pr} potentialSavingsMinor={potentialSavingsMinor} />
      </div>

      {/* Vendor Quotation Comparison */}
      <Card>
        <CardHeader
          title="Vendor Quotation Comparison"
          description={
            pr.quotes.length > 0
              ? 'Select a preferred vendor manually before submitting. Lowest quote is highlighted only—never auto-approved.'
              : 'No quotations attached yet.'
          }
          action={
            isEditable && (
              <Button size="sm" variant="secondary" onClick={openAddQuote}>
                <Plus className="h-3.5 w-3.5" />
                Add Vendor Quote
              </Button>
            )
          }
        />

        {pr.quotes.length === 0 ? (
          <EmptyState
            icon={<Award className="h-5 w-5" />}
            title="No vendor quotations yet"
            description="Add at least one vendor quote manually or attach quotes via Claude MCP."
            action={
              isEditable && (
                <Button size="sm" onClick={openAddQuote}>
                  <Plus className="h-3.5 w-3.5" /> Add First Quote
                </Button>
              )
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-100 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left font-medium">Vendor & Terms</th>
                  <th className="px-5 py-3 text-left font-medium">Line Items</th>
                  <th className="px-5 py-3 text-right font-medium">Subtotal</th>
                  <th className="px-5 py-3 text-right font-medium">Tax / GST</th>
                  <th className="px-5 py-3 text-right font-medium">Total</th>
                  <th className="px-5 py-3 text-center font-medium">Delivery</th>
                  <th className="px-5 py-3 text-right font-medium">Selection</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pr.quotes.map((q) => {
                  const isLowest = lowestMinor !== null && q.total_minor === lowestMinor && pr.quotes.length > 1;
                  const isSelected = pr.selected_quote_id === q.id;
                  return (
                    <tr
                      key={q.id}
                      className={cn(
                        'align-top',
                        isSelected && 'bg-emerald-50/40',
                        !isSelected && 'hover:bg-slate-50/60',
                      )}
                    >
                      <td className="px-5 py-4 min-w-[210px]">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-semibold text-slate-900">{q.vendor_name}</span>
                          {isLowest && (
                            <span className="rounded bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700">
                              Lowest Cost
                            </span>
                          )}
                          {isSelected && (
                            <span className="rounded bg-navy-900 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                              Selected
                            </span>
                          )}
                        </div>
                        {q.quote_reference && (
                          <p className="text-[11px] text-slate-500 mt-0.5">Ref: {q.quote_reference}</p>
                        )}
                        <div className="text-[11px] text-slate-500 mt-1 space-y-0.5">
                          {q.payment_terms && <p>Payment: {q.payment_terms}</p>}
                          {q.warranty_terms && <p>Warranty: {q.warranty_terms}</p>}
                        </div>
                      </td>
                      <td className="px-5 py-4 min-w-[220px]">
                        {q.line_items.length === 0 ? (
                          <span className="text-xs text-slate-400">Lump sum quote</span>
                        ) : (
                          <ul className="space-y-1 text-xs text-slate-700">
                            {q.line_items.map((li) => (
                              <li key={li.id} className="flex justify-between gap-3">
                                <span className="truncate">
                                  {li.description}{' '}
                                  <span className="text-slate-400">× {li.quantity}</span>
                                </span>
                                <span className="tabular-nums text-slate-600 whitespace-nowrap">
                                  {formatMoney(li.line_total, q.currency)}
                                </span>
                              </li>
                            ))}
                          </ul>
                        )}
                      </td>
                      <td className="px-5 py-4 text-right text-slate-600 tabular-nums whitespace-nowrap">
                        {formatMoney(q.subtotal, q.currency)}
                      </td>
                      <td className="px-5 py-4 text-right text-slate-600 tabular-nums whitespace-nowrap">
                        {formatMoney(q.tax, q.currency)}
                      </td>
                      <td className="px-5 py-4 text-right font-semibold text-slate-900 tabular-nums whitespace-nowrap">
                        {formatMoney(q.total, q.currency)}
                      </td>
                      <td className="px-5 py-4 text-center text-xs text-slate-600 whitespace-nowrap">
                        {q.delivery_days !== null ? `${q.delivery_days} days` : '—'}
                      </td>
                      <td className="px-5 py-4 text-right whitespace-nowrap">
                        <div className="flex items-center justify-end gap-1.5">
                          {isEditable && (
                            <>
                              <Button
                                size="sm"
                                variant={isSelected ? 'emerald' : 'secondary'}
                                loading={updatePrMutation.isPending}
                                onClick={() =>
                                  updatePrMutation.mutate({ selected_quote_id: q.id })
                                }
                              >
                                {isSelected ? 'Selected' : 'Select'}
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                onClick={() => openEditQuote(q)}
                                aria-label={`Edit ${q.vendor_name} quote`}
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </Button>
                            </>
                          )}
                          {!isEditable && isSelected && (
                            <span className="text-xs font-medium text-emerald-700">Awarded</span>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Edit PR Modal */}
      <Modal
        open={editPrOpen}
        onClose={() => setEditPrOpen(false)}
        title="Edit Purchase Request"
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            updatePrMutation.mutate({
              title: prTitle.trim(),
              category: prCategory.trim(),
              description: prDesc.trim() || null,
              recommendation_notes: prNotes.trim() || null,
            });
          }}
          className="space-y-4"
        >
          <div>
            <Label htmlFor="ep-title" required>Title</Label>
            <Input id="ep-title" value={prTitle} onChange={(e) => setPrTitle(e.target.value)} required />
          </div>
          <div>
            <Label htmlFor="ep-cat" required>Category</Label>
            <Input id="ep-cat" value={prCategory} onChange={(e) => setPrCategory(e.target.value)} required />
          </div>
          <div>
            <Label htmlFor="ep-desc">Description</Label>
            <Textarea id="ep-desc" rows={3} value={prDesc} onChange={(e) => setPrDesc(e.target.value)} />
          </div>
          <div>
            <Label htmlFor="ep-notes">Comparison / Recommendation Notes</Label>
            <Textarea id="ep-notes" rows={2} value={prNotes} onChange={(e) => setPrNotes(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setEditPrOpen(false)}>Cancel</Button>
            <Button type="submit" loading={updatePrMutation.isPending}>Save Changes</Button>
          </div>
        </form>
      </Modal>

      {/* Add/Edit Quote Modal */}
      <Modal
        open={quoteModalOpen}
        onClose={() => setQuoteModalOpen(false)}
        title={editingQuote ? 'Edit Vendor Quotation' : 'Add Vendor Quotation'}
        description="Server calculates line totals, subtotal, and grand total deterministically."
        size="lg"
      >
        <form onSubmit={handleSaveQuote} className="space-y-4">
          {formError && (
            <p className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {formError}
            </p>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <Label htmlFor="vq-name" required>Vendor Name</Label>
              <Input id="vq-name" value={vName} onChange={(e) => setVName(e.target.value)} required />
            </div>
            <div>
              <Label htmlFor="vq-ref">Quote Reference</Label>
              <Input id="vq-ref" value={vRef} onChange={(e) => setVRef(e.target.value)} placeholder="e.g. QT-2026-101" />
            </div>
            <div>
              <Label htmlFor="vq-email">Vendor Email</Label>
              <Input id="vq-email" type="email" value={vEmail} onChange={(e) => setVEmail(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="vq-del">Delivery Days</Label>
              <Input id="vq-del" type="number" min="0" value={vDelivery} onChange={(e) => setVDelivery(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="vq-pay">Payment Terms</Label>
              <Input id="vq-pay" value={vPayment} onChange={(e) => setVPayment(e.target.value)} placeholder="Net 30" />
            </div>
            <div>
              <Label htmlFor="vq-war">Warranty Terms</Label>
              <Input id="vq-war" value={vWarranty} onChange={(e) => setVWarranty(e.target.value)} placeholder="3 Years Onsite" />
            </div>
          </div>

          <div className="space-y-2 pt-2 border-t border-slate-100">
            <div className="flex items-center justify-between">
              <Label>Line Items (recommended)</Label>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() =>
                  setVLineItems((prev) => [...prev, { description: '', quantity: '1', unit_price: '' }])
                }
              >
                <Plus className="h-3.5 w-3.5" /> Add Row
              </Button>
            </div>
            {vLineItems.map((item, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                <Input
                  className="col-span-6"
                  placeholder="Item description"
                  value={item.description}
                  onChange={(e) =>
                    setVLineItems((prev) =>
                      prev.map((row, i) => (i === idx ? { ...row, description: e.target.value } : row)),
                    )
                  }
                />
                <Input
                  className="col-span-2"
                  placeholder="Qty"
                  value={item.quantity}
                  onChange={(e) =>
                    setVLineItems((prev) =>
                      prev.map((row, i) => (i === idx ? { ...row, quantity: e.target.value } : row)),
                    )
                  }
                />
                <Input
                  className="col-span-3"
                  placeholder="Unit price"
                  value={item.unit_price}
                  onChange={(e) =>
                    setVLineItems((prev) =>
                      prev.map((row, i) => (i === idx ? { ...row, unit_price: e.target.value } : row)),
                    )
                  }
                />
                <button
                  type="button"
                  onClick={() => setVLineItems((prev) => prev.filter((_, i) => i !== idx))}
                  className="col-span-1 flex justify-center text-slate-400 hover:text-rose-600"
                  aria-label="Remove line item"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-slate-100">
            <div>
              <Label htmlFor="vq-sub">Subtotal (only if no line items)</Label>
              <Input id="vq-sub" value={vSubtotal} onChange={(e) => setVSubtotal(e.target.value)} placeholder="0.00" />
            </div>
            <div>
              <Label htmlFor="vq-tax">Tax / GST ({pr.currency})</Label>
              <Input id="vq-tax" value={vTax} onChange={(e) => setVTax(e.target.value)} placeholder="0.00" />
            </div>
          </div>

          <div>
            <Label htmlFor="vq-notes">Notes</Label>
            <Textarea id="vq-notes" rows={2} value={vNotes} onChange={(e) => setVNotes(e.target.value)} />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setQuoteModalOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saveQuoteMutation.isPending}>
              {editingQuote ? 'Update Quote' : 'Save Quote'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Approve Confirmation Modal */}
      <Modal
        open={approveOpen}
        onClose={() => setApproveOpen(false)}
        title="Confirm Purchase Approval"
        description="This action atomically deducts the department budget and generates a Purchase Order."
        size="sm"
      >
        <div className="space-y-4">
          <div className="rounded-md bg-slate-50 border border-slate-200 p-3 text-xs space-y-1.5">
            <p><strong>Request:</strong> {pr.request_number}</p>
            <p><strong>Department:</strong> {pr.department_name} ({pr.department_code})</p>
            <p>
              <strong>Approved Amount:</strong>{' '}
              {formatMoney(pr.budget_check.requested_amount, pr.currency)}
            </p>
            <p>
              <strong>Remaining Budget After:</strong>{' '}
              {formatMoney(pr.budget_check.remaining_after_purchase, pr.currency)}
            </p>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setApproveOpen(false)}>Cancel</Button>
            <Button variant="emerald" loading={approveMutation.isPending} onClick={() => approveMutation.mutate()}>
              Confirm & Issue PO
            </Button>
          </div>
        </div>
      </Modal>

      {/* Reject Confirmation Modal */}
      <Modal
        open={rejectOpen}
        onClose={() => setRejectOpen(false)}
        title="Reject Purchase Request"
        description="Rejected requests do not deduct any department budget."
        size="sm"
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (rejectionReason.trim().length < 3) return;
            rejectMutation.mutate();
          }}
          className="space-y-4"
        >
          <div>
            <Label htmlFor="rej-reason" required>Rejection Reason</Label>
            <Textarea
              id="rej-reason"
              rows={3}
              required
              minLength={3}
              value={rejectionReason}
              onChange={(e) => setRejectionReason(e.target.value)}
              placeholder="Explain why this purchase request is being rejected…"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setRejectOpen(false)}>Cancel</Button>
            <Button type="submit" variant="danger" loading={rejectMutation.isPending}>
              Confirm Rejection
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
