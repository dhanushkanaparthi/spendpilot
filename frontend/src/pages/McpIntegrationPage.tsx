import { useQuery } from '@tanstack/react-query';
import { ShieldCheck, CheckCircle2, XCircle, Copy, Server, Lock } from 'lucide-react';
import { api } from '@/lib/api';
import { useToast } from '@/hooks/useToast';
import {
  Button,
  Card,
  CardHeader,
  ErrorBanner,
  PageHeader,
  Skeleton,
} from '@/components/ui';

const READ_ONLY_TOOLS = new Set([
  'list_departments',
  'check_department_budget',
  'list_purchase_requests',
  'get_purchase_request',
]);

const TOOL_DESCRIPTIONS: Record<string, string> = {
  list_departments: 'List departments, codes, currency, and remaining available budgets.',
  check_department_budget: 'Check whether a proposed purchase fits within remaining budget.',
  list_purchase_requests: 'List purchase requests with optional status and department filters.',
  get_purchase_request: 'Fetch full PR details, vendor quotes, selection, and PO status.',
  create_purchase_request: 'Create a persistent DRAFT purchase request (source=MCP_CLAUDE) with quotes.',
  add_vendor_quote: 'Add a competing vendor quotation to an existing DRAFT request only.',
};

export function McpIntegrationPage() {
  const { toast } = useToast();

  const healthQuery = useQuery({
    queryKey: ['health'],
    queryFn: api.health,
    retry: 1,
  });

  const infoQuery = useQuery({
    queryKey: ['mcp-info'],
    queryFn: api.getMcpInfo,
    retry: 1,
  });

  const copyEndpoint = async (value: string) => {
    try {
      await navigator.clipboard.writeText(value);
      toast({ title: 'Copied endpoint URL', variant: 'success' });
    } catch {
      toast({ title: 'Unable to copy to clipboard', variant: 'error' });
    }
  };

  if (infoQuery.isLoading || healthQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="MCP Integration" description="Loading server configuration…" />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Skeleton className="h-44" />
          <Skeleton className="h-44" />
        </div>
        <Skeleton className="h-64" />
      </div>
    );
  }

  const info = infoQuery.data;
  const health = healthQuery.data;
  const normalizedEndpoint = info?.endpoint?.replace(/\/+$/, '') || '';

  return (
    <div className="space-y-6">
      <PageHeader
        title="MCP Integration"
        description="Remote Model Context Protocol configuration and security boundaries for Claude."
      />

      {infoQuery.error && (
        <ErrorBanner
          message={
            infoQuery.error instanceof Error
              ? infoQuery.error.message
              : 'Unable to load MCP metadata.'
          }
          onRetry={() => infoQuery.refetch()}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Server className="h-4 w-4 text-navy-900" />
              <h2 className="text-sm font-semibold text-slate-900">Server Status</h2>
            </div>
            {health?.status === 'healthy' && health.database_connected ? (
              <span className="inline-flex items-center gap-1 rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                <CheckCircle2 className="h-3 w-3" /> Backend Healthy
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded bg-rose-50 border border-rose-200 px-2 py-0.5 text-[11px] font-medium text-rose-700">
                <XCircle className="h-3 w-3" /> Unreachable / Degraded
              </span>
            )}
          </div>

          <dl className="space-y-2.5 text-xs">
            <div className="flex justify-between">
              <dt className="text-slate-500">Server Name</dt>
              <dd className="font-medium text-slate-900">{info?.server_name ?? 'SpendPilot Procurement MCP'}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Transport</dt>
              <dd className="font-mono text-slate-800">{info?.transport ?? 'streamable-http'}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Database Connected</dt>
              <dd className="font-medium text-slate-900">
                {health?.database_connected ? 'Yes (Supabase PostgreSQL)' : 'No'}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Auth Header Configured</dt>
              <dd className="font-medium text-slate-900">
                {info?.auth.configured ? 'Yes (Bearer token required)' : 'No'}
              </dd>
            </div>
            <div className="pt-2 border-t border-slate-100">
              <dt className="text-slate-500 mb-1.5">Remote MCP Endpoint</dt>
              <div className="flex items-center gap-2">
                <code className="flex-1 rounded bg-slate-100 px-2.5 py-1.5 text-[11px] font-mono text-slate-800 truncate">
                  {normalizedEndpoint}
                </code>
                {normalizedEndpoint && (
                  <Button size="sm" variant="secondary" onClick={() => copyEndpoint(normalizedEndpoint)}>
                    <Copy className="h-3.5 w-3.5" />
                    Copy
                  </Button>
                )}
              </div>
            </div>
          </dl>

          <p className="text-[11px] text-slate-500 leading-relaxed">
            Note: Live Claude session connection state is managed inside your external Claude
            account and cannot be polled from this browser page.
          </p>
        </Card>

        <Card className="p-5 space-y-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-emerald-700" />
            <h2 className="text-sm font-semibold text-slate-900">Security & Human Boundaries</h2>
          </div>
          <ul className="space-y-2 text-xs text-slate-700">
            {(info?.security_guardrails ?? []).map((rule) => (
              <li key={rule} className="flex items-start gap-2">
                <Lock className="h-3.5 w-3.5 text-emerald-600 shrink-0 mt-0.5" />
                <span>{rule}</span>
              </li>
            ))}
          </ul>
          <div className="rounded-md bg-slate-50 border border-slate-200 p-3 text-xs text-slate-600 space-y-1">
            <p className="font-semibold text-slate-900">Connecting from Claude</p>
            <p>
              Add a custom remote connector pointing to the endpoint URL shown on the left with
              Bearer token authentication configured privately in Claude. Never paste secret tokens
              into frontend code or chat logs.
            </p>
          </div>
        </Card>
      </div>

      {/* Tool Classification Table */}
      <Card>
        <CardHeader
          title="Exposed MCP Tools"
          description="Read-only and draft-write classifications enforced on the server"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-100 text-[11px] uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-5 py-3 text-left font-medium">Tool Name</th>
                <th className="px-5 py-3 text-left font-medium">Classification</th>
                <th className="px-5 py-3 text-left font-medium">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(info?.tools ?? []).map((tool) => {
                const isReadOnly = READ_ONLY_TOOLS.has(tool);
                return (
                  <tr key={tool} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-mono text-xs font-semibold text-navy-900 whitespace-nowrap">
                      {tool}
                    </td>
                    <td className="px-5 py-3 whitespace-nowrap">
                      <span
                        className={
                          isReadOnly
                            ? 'inline-flex rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700'
                            : 'inline-flex rounded border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-700'
                        }
                      >
                        {isReadOnly ? 'Read-Only' : 'Write (Draft Only)'}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-600">
                      {TOOL_DESCRIPTIONS[tool] ?? 'Deterministic SpendPilot procurement tool.'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
