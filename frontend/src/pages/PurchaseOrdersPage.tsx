import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Receipt, Download, Eye } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useToast } from '@/hooks/useToast';
import type { PurchaseOrder } from '@/lib/types';
import { formatDateTime, formatMoney } from '@/lib/utils';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Modal,
  PageHeader,
  Skeleton,
  StatusBadge,
} from '@/components/ui';

export function PurchaseOrdersPage() {
  const { toast } = useToast();
  const [selected, setSelected] = useState<PurchaseOrder | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const { data: orders = [], isLoading, error, refetch } = useQuery({
    queryKey: ['purchase-orders'],
    queryFn: api.listPurchaseOrders,
    retry: 1,
  });

  const handleDownload = async (po: PurchaseOrder) => {
    setDownloadingId(po.id);
    try {
      await api.downloadPurchaseOrderPdf(po.id, po.po_number);
      toast({ title: `Downloaded ${po.po_number}.pdf`, variant: 'success' });
    } catch (err) {
      toast({
        title: 'PDF download failed',
        description: err instanceof ApiError ? err.message : 'Unable to download PO PDF.',
        variant: 'error',
      });
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Purchase Orders"
        description="Download official ReportLab PDF purchase orders generated from approved requests."
      />

      {error && (
        <ErrorBanner
          message={error instanceof Error ? error.message : 'Unable to load purchase orders.'}
          onRetry={() => refetch()}
        />
      )}

      <Card>
        {isLoading ? (
          <div className="p-5 space-y-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-14" />
            ))}
          </div>
        ) : orders.length === 0 ? (
          <EmptyState
            icon={<Receipt className="h-5 w-5" />}
            title="No purchase orders generated yet"
            description="When a finance manager approves a purchase request, an official Purchase Order PDF is automatically issued here."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-100 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left font-medium">PO Number</th>
                  <th className="px-5 py-3 text-left font-medium">Vendor</th>
                  <th className="px-5 py-3 text-left font-medium">Department</th>
                  <th className="px-5 py-3 text-left font-medium">PR Ref</th>
                  <th className="px-5 py-3 text-left font-medium">Status</th>
                  <th className="px-5 py-3 text-right font-medium">Total</th>
                  <th className="px-5 py-3 text-right font-medium">Issued</th>
                  <th className="px-5 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {orders.map((po) => (
                  <tr key={po.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 font-semibold text-navy-900 whitespace-nowrap">
                      {po.po_number}
                    </td>
                    <td className="px-5 py-3.5 text-slate-800">{po.vendor_name}</td>
                    <td className="px-5 py-3.5 text-slate-600 whitespace-nowrap">
                      {po.department_name} ({po.department_code})
                    </td>
                    <td className="px-5 py-3.5 whitespace-nowrap">
                      <Link
                        to={`/purchase-requests/${po.purchase_request_id}`}
                        className="text-xs font-medium text-emerald-700 hover:underline"
                      >
                        {po.request_number}
                      </Link>
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge status={po.status} />
                    </td>
                    <td className="px-5 py-3.5 text-right font-semibold text-slate-900 tabular-nums whitespace-nowrap">
                      {formatMoney(po.total, po.currency)}
                    </td>
                    <td className="px-5 py-3.5 text-right text-xs text-slate-500 whitespace-nowrap">
                      {formatDateTime(po.issued_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <Button variant="ghost" size="sm" onClick={() => setSelected(po)}>
                          <Eye className="h-3.5 w-3.5" />
                          Details
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          loading={downloadingId === po.id}
                          onClick={() => handleDownload(po)}
                        >
                          <Download className="h-3.5 w-3.5" />
                          PDF
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.po_number ?? 'Purchase Order'}
        description={selected ? `Issued by ${selected.issued_by_name} on ${formatDateTime(selected.issued_at)}` : undefined}
        size="lg"
      >
        {selected && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs bg-slate-50 border border-slate-200 rounded-md p-4">
              <div>
                <p className="text-slate-500 font-medium uppercase text-[10px]">Vendor</p>
                <p className="font-semibold text-slate-900 mt-1">{selected.vendor_name}</p>
                {selected.vendor_email && <p className="text-slate-600">{selected.vendor_email}</p>}
                {selected.vendor_address && <p className="text-slate-600">{selected.vendor_address}</p>}
              </div>
              <div>
                <p className="text-slate-500 font-medium uppercase text-[10px]">Department / Reference</p>
                <p className="font-semibold text-slate-900 mt-1">
                  {selected.department_name} ({selected.department_code})
                </p>
                <p className="text-slate-600">PR: {selected.request_number}</p>
                <p className="text-slate-600">{selected.request_title}</p>
              </div>
            </div>

            {selected.line_items.length > 0 && (
              <div className="overflow-x-auto border border-slate-200 rounded-md">
                <table className="w-full text-xs">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="px-3 py-2 text-left font-medium">Description</th>
                      <th className="px-3 py-2 text-right font-medium">Qty</th>
                      <th className="px-3 py-2 text-right font-medium">Unit Price</th>
                      <th className="px-3 py-2 text-right font-medium">Line Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {selected.line_items.map((li) => (
                      <tr key={li.id}>
                        <td className="px-3 py-2 text-slate-800">{li.description}</td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-600">{li.quantity}</td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-600">
                          {formatMoney(li.unit_price, selected.currency)}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums font-medium text-slate-900">
                          {formatMoney(li.line_total, selected.currency)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="flex flex-col items-end space-y-1 text-xs">
              <div className="flex justify-between w-56 text-slate-600">
                <span>Subtotal</span>
                <span className="tabular-nums">{formatMoney(selected.subtotal, selected.currency)}</span>
              </div>
              <div className="flex justify-between w-56 text-slate-600">
                <span>Tax / GST</span>
                <span className="tabular-nums">{formatMoney(selected.tax, selected.currency)}</span>
              </div>
              <div className="flex justify-between w-56 pt-1.5 border-t border-slate-200 text-sm font-semibold text-navy-900">
                <span>Total</span>
                <span className="tabular-nums">{formatMoney(selected.total, selected.currency)}</span>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <Button variant="secondary" onClick={() => setSelected(null)}>Close</Button>
              <Button
                loading={downloadingId === selected.id}
                onClick={() => handleDownload(selected)}
              >
                <Download className="h-3.5 w-3.5" />
                Download PDF
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
