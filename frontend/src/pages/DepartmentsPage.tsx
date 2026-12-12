import { useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Building2, Plus, Pencil, Search } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import type { Department } from '@/lib/types';
import { formatMoney, formatPercent } from '@/lib/utils';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  Label,
  Modal,
  PageHeader,
  ProgressBar,
  Skeleton,
} from '@/components/ui';

export function DepartmentsPage() {
  const { hasRole } = useAuth();
  const isAdmin = hasRole('ADMIN');
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState('');
  const [createOpen, setCreateOpen] = useState(false);
  const [editing, setEditing] = useState<Department | null>(null);

  // Create form
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [budget, setBudget] = useState('');
  const [fiscal, setFiscal] = useState('FY2026-27');
  const [formError, setFormError] = useState<string | null>(null);

  // Edit form
  const [editName, setEditName] = useState('');
  const [editBudget, setEditBudget] = useState('');
  const [editFiscal, setEditFiscal] = useState('');

  const { data = [], isLoading, error, refetch } = useQuery({
    queryKey: ['departments'],
    queryFn: api.listDepartments,
    retry: 1,
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return data;
    return data.filter(
      (d) =>
        d.name.toLowerCase().includes(q) ||
        d.code.toLowerCase().includes(q) ||
        d.fiscal_period.toLowerCase().includes(q),
    );
  }, [data, search]);

  const createMutation = useMutation({
    mutationFn: api.createDepartment,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['departments'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      toast({ title: 'Department created', variant: 'success' });
      setCreateOpen(false);
      setCode('');
      setName('');
      setBudget('');
      setFormError(null);
    },
    onError: (err) => {
      setFormError(err instanceof ApiError ? err.message : 'Failed to create department.');
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: { name?: string; total_budget?: string; fiscal_period?: string } }) =>
      api.updateDepartment(id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['departments'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      toast({ title: 'Department budget updated', variant: 'success' });
      setEditing(null);
      setFormError(null);
    },
    onError: (err) => {
      setFormError(err instanceof ApiError ? err.message : 'Failed to update department.');
    },
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const num = Number(budget);
    if (!Number.isFinite(num) || num < 0) {
      setFormError('Budget must be a valid non-negative number.');
      return;
    }
    createMutation.mutate({
      code: code.trim().toUpperCase(),
      name: name.trim(),
      currency: 'INR',
      total_budget: num.toFixed(2),
      fiscal_period: fiscal.trim(),
    });
  };

  const openEdit = (dept: Department) => {
    setFormError(null);
    setEditing(dept);
    setEditName(dept.name);
    setEditBudget(dept.total_budget);
    setEditFiscal(dept.fiscal_period);
  };

  const handleUpdate = (e: FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setFormError(null);
    const num = Number(editBudget);
    if (!Number.isFinite(num) || num < Number(editing.spent_budget)) {
      setFormError(
        `Budget cannot be lower than already spent amount (${formatMoney(editing.spent_budget, editing.currency)}).`,
      );
      return;
    }
    updateMutation.mutate({
      id: editing.id,
      payload: {
        name: editName.trim(),
        total_budget: num.toFixed(2),
        fiscal_period: editFiscal.trim(),
      },
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Departments & Budgets"
        description="Monitor allocated, spent, and remaining department budgets across your organization."
        actions={
          isAdmin && (
            <Button
              onClick={() => {
                setFormError(null);
                setCreateOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Add Department
            </Button>
          )
        }
      />

      {error && (
        <ErrorBanner
          message={error instanceof Error ? error.message : 'Unable to load departments.'}
          onRetry={() => refetch()}
        />
      )}

      <Card>
        <div className="px-5 py-3 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="relative w-full sm:w-72">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <Input
              placeholder="Search department or code…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          {!isAdmin && (
            <p className="text-xs text-slate-500">
              Read-only view · Only Administrators can modify department budgets.
            </p>
          )}
        </div>

        {isLoading ? (
          <div className="p-5 space-y-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-14" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={<Building2 className="h-5 w-5" />}
            title="No departments found"
            description="Adjust your search filter or add a new department budget."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-100 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left font-medium">Department</th>
                  <th className="px-5 py-3 text-left font-medium">Fiscal Period</th>
                  <th className="px-5 py-3 text-right font-medium">Allocated</th>
                  <th className="px-5 py-3 text-right font-medium">Spent</th>
                  <th className="px-5 py-3 text-right font-medium">Available</th>
                  <th className="px-5 py-3 text-left font-medium w-48">Utilization</th>
                  {isAdmin && <th className="px-5 py-3 text-right font-medium">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((dept) => (
                  <tr key={dept.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <span className="inline-flex h-7 px-2 items-center justify-center rounded bg-slate-100 text-xs font-semibold text-navy-900">
                          {dept.code}
                        </span>
                        <span className="font-medium text-slate-900">{dept.name}</span>
                      </div>
                    </td>
                    <td className="px-5 py-3.5 text-slate-500 whitespace-nowrap">
                      {dept.fiscal_period}
                    </td>
                    <td className="px-5 py-3.5 text-right font-medium text-slate-900 tabular-nums whitespace-nowrap">
                      {formatMoney(dept.total_budget, dept.currency)}
                    </td>
                    <td className="px-5 py-3.5 text-right text-slate-600 tabular-nums whitespace-nowrap">
                      {formatMoney(dept.spent_budget, dept.currency)}
                    </td>
                    <td className="px-5 py-3.5 text-right font-medium text-emerald-700 tabular-nums whitespace-nowrap">
                      {formatMoney(dept.available_budget, dept.currency)}
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <ProgressBar percent={dept.utilization_percent} className="flex-1" />
                        <span className="text-xs text-slate-600 tabular-nums w-10 text-right">
                          {formatPercent(dept.utilization_percent)}
                        </span>
                      </div>
                    </td>
                    {isAdmin && (
                      <td className="px-5 py-3.5 text-right">
                        <Button variant="ghost" size="sm" onClick={() => openEdit(dept)}>
                          <Pencil className="h-3.5 w-3.5" />
                          Edit
                        </Button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Create Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Add Department Budget"
        description="Create a new cost center with an INR budget allocation."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {formError && (
            <p className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {formError}
            </p>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <Label htmlFor="dept-code" required>Department Code</Label>
              <Input id="dept-code" value={code} onChange={(e) => setCode(e.target.value)} placeholder="e.g. FIN" required />
            </div>
            <div>
              <Label htmlFor="dept-fiscal" required>Fiscal Period</Label>
              <Input id="dept-fiscal" value={fiscal} onChange={(e) => setFiscal(e.target.value)} required />
            </div>
          </div>
          <div>
            <Label htmlFor="dept-name" required>Department Name</Label>
            <Input id="dept-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Finance" required />
          </div>
          <div>
            <Label htmlFor="dept-budget" required>Total Budget (INR)</Label>
            <Input id="dept-budget" type="number" step="0.01" min="0" value={budget} onChange={(e) => setBudget(e.target.value)} placeholder="e.g. 500000.00" required />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit" loading={createMutation.isPending}>Create Department</Button>
          </div>
        </form>
      </Modal>

      {/* Edit Modal */}
      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title={`Edit ${editing?.name ?? 'Department'}`}
        description="Budget cannot be reduced below already spent funds."
      >
        <form onSubmit={handleUpdate} className="space-y-4">
          {formError && (
            <p className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {formError}
            </p>
          )}
          <div>
            <Label htmlFor="edit-name" required>Department Name</Label>
            <Input id="edit-name" value={editName} onChange={(e) => setEditName(e.target.value)} required />
          </div>
          <div>
            <Label htmlFor="edit-fiscal" required>Fiscal Period</Label>
            <Input id="edit-fiscal" value={editFiscal} onChange={(e) => setEditFiscal(e.target.value)} required />
          </div>
          <div>
            <Label htmlFor="edit-budget" required>Total Budget ({editing?.currency ?? 'INR'})</Label>
            <Input id="edit-budget" type="number" step="0.01" min={editing?.spent_budget ?? '0'} value={editBudget} onChange={(e) => setEditBudget(e.target.value)} required />
            {editing && (
              <p className="text-[11px] text-slate-500 mt-1">
                Currently spent: {formatMoney(editing.spent_budget, editing.currency)}
              </p>
            )}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
            <Button type="submit" loading={updateMutation.isPending}>Save Changes</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
