import { cn } from '@/lib/utils';

export function BrandLogo({
  collapsed = false,
  light = false,
}: {
  collapsed?: boolean;
  light?: boolean;
}) {
  return (
    <div className="flex items-center gap-2.5 select-none">
      <div
        className={cn(
          'flex h-8 w-8 shrink-0 items-center justify-center rounded-md font-bold text-sm',
          light ? 'bg-emerald-500 text-navy-950' : 'bg-navy-900 text-white',
        )}
      >
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4">
          <path d="M4 17l5-5 4 4 7-9" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M16 7h4v4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
      {!collapsed && (
        <div className="flex flex-col leading-tight">
          <span
            className={cn(
              'text-sm font-bold tracking-tight',
              light ? 'text-white' : 'text-slate-900',
            )}
          >
            Spend<span className={light ? 'text-emerald-400' : 'text-emerald-600'}>Pilot</span>
          </span>
          <span
            className={cn(
              'text-[10px] tracking-wide',
              light ? 'text-slate-400' : 'text-slate-500',
            )}
          >
            Procurement Control
          </span>
        </div>
      )}
    </div>
  );
}
