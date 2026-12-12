import { useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { FileText, Plus, Search, ArrowUpRight } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { formatDate, formatMoney } from '@/lib/utils';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  Label,
  Modal,
  PageHeader,
  Select,
  Skeleton,
  SourceBadge,
  StatusBadge,
  Textarea,
} from '@/components/ui';

export function PurchaseRequestsPage() {
  const { hasRole } = useAuth();
  const canCreate = hasRole('ADMIN', 'MANAGER', 'REQUESTER');
  const { toast } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [deptFilter, setDeptFilter] = useState('');
  const [sourceFilter, setSourceFilter] = useState('');

  // Create modal
  const [createOpen, setCreateOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('Hardware');
  const [departmentId, setDepartmentId] = useState('');
  const [estimatedAmount, setEstimatedAmount] = useState('');
  const [description, setDescription] = useState('');
  const [formError, setFormError] = useState<string | null>(null);

  const { data: departments = [] } = useQuery({
    queryKey: ['departments'],
    queryFn: api.listDepartments,
  });

  const {
    data: requests = [],
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['purchase-requests', statusFilter, deptFilter, sourceFilter],
    queryFn: () =>
      api.listPurchaseRequests({
        status: statusFilter || undefined,
        department_id: deptFilter || undefined,
        source: sourceFilter || undefined,
        limit: 100,
      }),
    retry: 1,
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return requests;
    return requests.filter(
      (r) =>
        r.request_number.toLowerCase().includes(q) ||
        r.title.toLowerCase().includes(q) ||
        r.department_name.toLowerCase().includes(q) ||
        r.department_code.toLowerCase().includes(q) ||
        r.category.toLowerCase().includes(q),
    );
  }, [requests, search]);

  const createMutation = useMutation({
    mutationFn: api.createPurchaseRequest,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['purchase-requests'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      toast({
        title: `Created ${created.request_number}`,
        description: 'Draft purchase request saved. Add vendor quotes to compare.',
        variant: 'success',
      });
      setCreateOpen(false);
      navigate(`/purchase-requests/${created.id}`);
    },
    onError: (err) => {
      setFormError(err instanceof ApiError ? err.message : 'Failed to create purchase request.');
    },
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const dept = departmentId || departments[0]?.id;
    if (!dept) {
      setFormError('Please select a department.');
      return;
    }
    const amt = estimatedAmount.trim();
    if (amt && (!Number.isFinite(Number(amt)) || Number(amt) < 0)) {
      setFormError('Estimated amount must be a valid non-negative number.');
      return;
    }
    createMutation.mutate({
      title: title.trim(),
      category: category.trim(),
      department_id: dept,
      currency: 'INR',
      description: description.trim() || undefined,
      estimated_amount: amt ? Number(amt).toFixed(2) : undefined,
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Purchase Requests"
        description="Track, edit, compare vendor quotations, and submit procurement requests."
        actions={
          canCreate && (
            <Button
              onClick={() => {
                setFormError(null);
                setDepartmentId(departments[0]?.id || '');
                setCreateOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              New Request
            </Button>
          )
        }
      />

      {error && (
        <ErrorBanner
          message={error instanceof Error ? error.message : 'Unable to load purchase requests.'}
          onRetry={() => refetch()}
        />
      )}

      <Card>
        <div className="px-5 py-3.5 border-b border-slate-100 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <Input
              placeholder="Search ID, title, department…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="DRAFT">Draft</option>
            <option value="PENDING_APPROVAL">Pending Approval</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
            <option value="CANCELLED">Cancelled</option>
          </Select>
          <Select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}>
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.code})
              </option>
            ))}
          </Select>
          <Select value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)}>
            <option value="">All Sources</option>
            <option value="MCP_CLAUDE">Claude MCP</option>
            <option value="WEB_UI">Web UI</option>
          </Select>
        </div>

        {isLoading ? (
          <div className="p-5 space-y-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-14" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={<FileText className="h-5 w-5" />}
            title="No purchase requests found"
            description="Adjust your filters or create a new draft purchase request."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-100 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left font-medium">Request</th>
                  <th className="px-5 py-3 text-left font-medium">Department</th>
                  <th className="px-5 py-3 text-left font-medium">Source</th>
                  <th className="px-5 py-3 text-left font-medium">Status</th>
                  <th className="px-5 py-3 text-right font-medium">Amount</th>
                  <th className="px-5 py-3 text-center font-medium">Quotes</th>
                  <th className="px-5 py-3 text-right font-medium">Created</th>
                  <th className="px-5 py-3 text-right font-medium">Open</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((pr) => (
                  <tr key={pr.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 max-w-xs">
                      <Link
                        to={`/purchase-requests/${pr.id}`}
                        className="font-semibold text-navy-900 hover:text-emerald-700"
                      >
                        {pr.request_number}
                      </Link>
                      <p className="text-xs text-slate-600 truncate mt-0.5">{pr.title}</p>
                    </td>
                    <td className="px-5 py-3.5 whitespace-nowrap">
                      <span className="text-slate-800">{pr.department_name}</span>
                      <span className="text-xs text-slate-400 ml-1">({pr.department_code})</span>
                    </td>
                    <td className="px-5 py-3.5">
                      <SourceBadge source={pr.source} />
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge status={pr.status} />
                    </td>
                    <td className="px-5 py-3.5 text-right font-medium text-slate-900 tabular-nums whitespace-nowrap">
                      {formatMoney(pr.approved_amount ?? pr.estimated_amount, pr.currency)}
                    </td>
                    <td className="px-5 py-3.5 text-center text-slate-600 tabular-nums">
                      {pr.quote_count}
                    </td>
                    <td className="px-5 py-3.5 text-right text-xs text-slate-500 whitespace-nowrap">
                      {formatDate(pr.created_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <Link
                        to={`/purchase-requests/${pr.id}`}
                        className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline whitespace-nowrap"
                      >
                        View
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Draft Purchase Request"
        description="Starts in DRAFT status. Add vendor quotations on the next screen."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {formError && (
            <p className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {formError}
            </p>
          )}
          <div>
            <Label htmlFor="pr-title" required>Request Title</Label>
            <Input
              id="pr-title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Engineering Laptop Refresh"
              required
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <Label htmlFor="pr-dept" required>Department</Label>
              <Select
                id="pr-dept"
                value={departmentId}
                onChange={(e) => setDepartmentId(e.target.value)}
                required
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.code})
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="pr-cat" required>Category</Label>
              <Input
                id="pr-cat"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                placeholder="Hardware, Software, Cloud…"
                required
              />
            </div>
          </div>
          <div>
            <Label htmlFor="pr-est">Estimated Amount (INR, optional)</Label>
            <Input
              id="pr-est"
              type="number"
              step="0.01"
              min="0"
              value={estimatedAmount}
              onChange={(e) => setEstimatedAmount(e.target.value)}
              placeholder="Updated automatically when quotes are added"
            />
          </div>
          <div>
            <Label htmlFor="pr-desc">Business Justification</Label>
            <Textarea
              id="pr-desc"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Scope, quantity, and business need…"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={createMutation.isPending}>
              Create Draft
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
