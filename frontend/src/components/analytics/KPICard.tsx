import type { ReactNode } from 'react';

interface KPICardProps {
  title: string;
  value: number | string;
  subtitle: string;
  icon: ReactNode;
  accentClass?: string;
}

export function KPICard({
  title,
  value,
  subtitle,
  icon,
  accentClass = 'bg-brand-500/10 text-brand-600 dark:text-brand-400',
}: KPICardProps) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-slate-300 dark:border-zinc-800 dark:bg-zinc-900/70 dark:hover:border-zinc-700">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500 dark:text-zinc-400">{title}</p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-slate-900 dark:text-zinc-100">
            {value}
          </p>
        </div>
        <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${accentClass}`}>
          {icon}
        </div>
      </div>
      <p className="mt-2 text-xs text-slate-500 dark:text-zinc-400">{subtitle}</p>
    </div>
  );
}
