import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { History, Search } from 'lucide-react';
import { api } from '@/lib/api';
import { formatDateTime } from '@/lib/utils';
import {
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  PageHeader,
  Select,
  Skeleton,
  SourceBadge,
} from '@/components/ui';

export function AuditLogsPage() {
  const [search, setSearch] = useState('');
  const [actorFilter, setActorFilter] = useState('');
  const [entityFilter, setEntityFilter] = useState('');

  const { data: logs = [], isLoading, error, refetch } = useQuery({
    queryKey: ['audit-logs', entityFilter],
    queryFn: () =>
      api.listAuditLogs({
        entity_type: entityFilter || undefined,
        limit: 200,
      }),
    retry: 1,
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return logs.filter((log) => {
      if (actorFilter && log.actor_type !== actorFilter) return false;
      if (!q) return true;
      return (
        log.action.toLowerCase().includes(q) ||
        log.actor_label.toLowerCase().includes(q) ||
        log.entity_type.toLowerCase().includes(q) ||
        JSON.stringify(log.details_json).toLowerCase().includes(q)
      );
    });
  }, [logs, search, actorFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit Logs"
        description="Read-only immutable trail of procurement, budget, authentication, and Claude MCP events."
      />

      {error && (
        <ErrorBanner
          message={error instanceof Error ? error.message : 'Unable to load audit logs.'}
          onRetry={() => refetch()}
        />
      )}

      <Card>
        <div className="px-5 py-3.5 border-b border-slate-100 grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <Input
              placeholder="Search action, actor, or details…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <Select value={actorFilter} onChange={(e) => setActorFilter(e.target.value)}>
            <option value="">All Actor Types</option>
            <option value="MCP_CLIENT">Claude MCP</option>
            <option value="USER">Web UI User</option>
            <option value="SYSTEM">System</option>
          </Select>
          <Select value={entityFilter} onChange={(e) => setEntityFilter(e.target.value)}>
            <option value="">All Resources</option>
            <option value="purchase_request">Purchase Request</option>
            <option value="purchase_order">Purchase Order</option>
            <option value="department">Department</option>
            <option value="auth">Authentication</option>
          </Select>
        </div>

        {isLoading ? (
          <div className="p-5 space-y-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-12" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={<History className="h-5 w-5" />}
            title="No audit events found"
            description="Adjust your filters to view recorded procurement and MCP events."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-100 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left font-medium">Action</th>
                  <th className="px-5 py-3 text-left font-medium">Actor</th>
                  <th className="px-5 py-3 text-left font-medium">Source</th>
                  <th className="px-5 py-3 text-left font-medium">Resource</th>
                  <th className="px-5 py-3 text-left font-medium">Summary</th>
                  <th className="px-5 py-3 text-right font-medium">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-medium text-slate-900 whitespace-nowrap">
                      {log.action.replace(/_/g, ' ')}
                    </td>
                    <td className="px-5 py-3 text-slate-700 whitespace-nowrap">
                      {log.actor_label}
                    </td>
                    <td className="px-5 py-3">
                      <SourceBadge
                        source={log.actor_type === 'MCP_CLIENT' ? 'MCP_CLAUDE' : 'WEB_UI'}
                      />
                    </td>
                    <td className="px-5 py-3 text-slate-600 capitalize whitespace-nowrap">
                      {log.entity_type.replace(/_/g, ' ')}
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-500 max-w-xs truncate font-mono">
                      {Object.keys(log.details_json).length > 0
                        ? JSON.stringify(log.details_json)
                        : '—'}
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
