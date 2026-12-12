import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  Wallet,
  TrendingUp,
  PiggyBank,
  Gauge,
  FileText,
  Clock,
  CheckCircle2,
  XCircle,
  Receipt,
  ArrowRight,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';
import { api } from '@/lib/api';
import { formatDateTime, formatMoney, formatPercent } from '@/lib/utils';
import {
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Skeleton,
  SourceBadge,
} from '@/components/ui';

const STATUS_COLORS = {
  Draft: '#64748b',
  Pending: '#d97706',
  Approved: '#059669',
  Rejected: '#e11d48',
};

export function DashboardPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: api.dashboardSummary,
    retry: 1,
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Overview Dashboard" description="Loading live procurement metrics…" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Skeleton className="h-72 lg:col-span-2" />
          <Skeleton className="h-72" />
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="space-y-6">
        <PageHeader title="Overview Dashboard" />
        <ErrorBanner
          message={error instanceof Error ? error.message : 'Failed to load dashboard summary.'}
          onRetry={() => refetch()}
        />
      </div>
    );
  }

  const budgetChartData = data.departments.map((d) => ({
    name: d.code,
    fullName: d.name,
    Spent: Number(d.spent_budget),
    Available: Number(d.available_budget),
    utilization: d.utilization_percent,
  }));

  const statusChartData = [
    { name: 'Draft', value: data.draft_requests, color: STATUS_COLORS.Draft },
    { name: 'Pending', value: data.pending_approvals, color: STATUS_COLORS.Pending },
    { name: 'Approved', value: data.approved_requests, color: STATUS_COLORS.Approved },
    { name: 'Rejected', value: data.rejected_requests, color: STATUS_COLORS.Rejected },
  ].filter((item) => item.value > 0);

  const primaryKpis = [
    {
      label: 'Total Allocated Budget',
      value: formatMoney(data.total_budget, data.currency),
      sub: `${data.departments.length} departments`,
      icon: Wallet,
      accent: 'text-navy-900 bg-slate-100',
    },
    {
      label: 'Total Spending',
      value: formatMoney(data.total_spent, data.currency),
      sub: `${data.total_purchase_orders} PO${data.total_purchase_orders === 1 ? '' : 's'} issued`,
      icon: TrendingUp,
      accent: 'text-emerald-700 bg-emerald-50',
    },
    {
      label: 'Remaining Budget',
      value: formatMoney(data.total_available, data.currency),
      sub: 'Available for approvals',
      icon: PiggyBank,
      accent: 'text-navy-900 bg-slate-100',
    },
    {
      label: 'Budget Utilization',
      value: formatPercent(data.overall_utilization_percent),
      sub: 'Across all cost centers',
      icon: Gauge,
      accent: 'text-emerald-700 bg-emerald-50',
    },
  ];

  const countKpis = [
    { label: 'Total Requests', value: data.total_requests, icon: FileText, tone: 'text-slate-700' },
    { label: 'Pending Approvals', value: data.pending_approvals, icon: Clock, tone: 'text-amber-700' },
    { label: 'Approved', value: data.approved_requests, icon: CheckCircle2, tone: 'text-emerald-700' },
    { label: 'Rejected', value: data.rejected_requests, icon: XCircle, tone: 'text-rose-700' },
    { label: 'Purchase Orders', value: data.total_purchase_orders, icon: Receipt, tone: 'text-navy-900' },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overview Dashboard"
        description="Real-time budget utilization, purchase request pipeline, and procurement activity."
        actions={
          <Link
            to="/purchase-requests"
            className="inline-flex items-center gap-1.5 rounded-md bg-navy-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-navy-800 transition-colors"
          >
            View Purchase Requests
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        }
      />

      {/* Primary Financial KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {primaryKpis.map(({ label, value, sub, icon: Icon, accent }) => (
          <Card key={label} className="p-4">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-xs font-medium text-slate-500">{label}</p>
                <p className="text-xl font-semibold text-slate-900 mt-1 tabular-nums truncate">
                  {value}
                </p>
                <p className="text-[11px] text-slate-500 mt-1">{sub}</p>
              </div>
              <div className={`p-2 rounded-md shrink-0 ${accent}`}>
                <Icon className="h-4 w-4" />
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Request & PO Counts Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        {countKpis.map(({ label, value, icon: Icon, tone }) => (
          <Card key={label} className="px-4 py-3 flex items-center justify-between">
            <div>
              <p className="text-[11px] font-medium text-slate-500">{label}</p>
              <p className={`text-lg font-semibold mt-0.5 tabular-nums ${tone}`}>{value}</p>
            </div>
            <Icon className={`h-4 w-4 opacity-70 ${tone}`} />
          </Card>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Department Budget Utilization"
            description={`Spent vs remaining budget (${data.currency})`}
          />
          <div className="p-4 h-72">
            {budgetChartData.length === 0 ? (
              <EmptyState
                icon={<Wallet className="h-5 w-5" />}
                title="No departments configured"
                description="Add departments to visualize budget utilization."
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={budgetChartData} margin={{ top: 10, right: 16, left: 8, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis
                    tick={{ fontSize: 11, fill: '#64748b' }}
                    tickFormatter={(v) => `₹${(Number(v) / 100000).toFixed(1)}L`}
                  />
                  <Tooltip
                    formatter={(value: number) => formatMoney(value, data.currency)}
                    labelFormatter={(label) => {
                      const dept = budgetChartData.find((d) => d.name === label);
                      return dept ? `${dept.fullName} (${dept.name})` : label;
                    }}
                    contentStyle={{
                      fontSize: '12px',
                      borderRadius: '6px',
                      border: '1px solid #e2e8f0',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar dataKey="Spent" stackId="a" fill="#0f172a" radius={[0, 0, 0, 0]} />
                  <Bar dataKey="Available" stackId="a" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Purchase Request Status"
            description={`${data.mcp_created_requests} created via Claude MCP`}
          />
          <div className="p-4 h-72">
            {statusChartData.length === 0 ? (
              <EmptyState
                icon={<FileText className="h-5 w-5" />}
                title="No requests yet"
                description="Create a purchase request or send one from Claude via MCP."
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={statusChartData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="46%"
                    innerRadius={52}
                    outerRadius={80}
                    paddingAngle={2}
                  >
                    {statusChartData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      fontSize: '12px',
                      borderRadius: '6px',
                      border: '1px solid #e2e8f0',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>
      </div>

      {/* Recent Activity */}
      <Card>
        <CardHeader
          title="Recent Procurement Activity"
          description="Latest deterministic actions recorded in the audit trail"
          action={
            <Link to="/audit-logs" className="text-xs font-medium text-emerald-700 hover:underline">
              View all logs
            </Link>
          }
        />
        {data.recent_audit_logs.length === 0 ? (
          <EmptyState
            icon={<FileText className="h-5 w-5" />}
            title="No recent activity"
            description="Actions such as MCP request creation, edits, approvals, and PO generation appear here."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-100 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-2.5 text-left font-medium">Action</th>
                  <th className="px-5 py-2.5 text-left font-medium">Actor</th>
                  <th className="px-5 py-2.5 text-left font-medium">Source</th>
                  <th className="px-5 py-2.5 text-left font-medium">Resource</th>
                  <th className="px-5 py-2.5 text-right font-medium">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.recent_audit_logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-medium text-slate-900 whitespace-nowrap">
                      {log.action.replace(/_/g, ' ')}
                    </td>
                    <td className="px-5 py-3 text-slate-600 whitespace-nowrap">{log.actor_label}</td>
                    <td className="px-5 py-3">
                      <SourceBadge
                        source={log.actor_type === 'MCP_CLIENT' ? 'MCP_CLAUDE' : 'WEB_UI'}
                      />
                    </td>
                    <td className="px-5 py-3 text-slate-500 capitalize whitespace-nowrap">
                      {log.entity_type.replace(/_/g, ' ')}
                    </td>
                    <td className="px-5 py-3 text-right text-xs text-slate-500 whitespace-nowrap">
                      {formatDateTime(log.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
