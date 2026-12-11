import { CalendarClock, CheckSquare, Clock, Sparkles } from 'lucide-react';
import type { AISummary } from '@/types';

interface SummaryPanelProps {
  summary: AISummary | null;
  loading: boolean;
  onSummarize: () => void;
}

export function SummaryPanel({ summary, loading, onSummarize }: SummaryPanelProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-brand-600 dark:text-brand-400" />
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-zinc-200">
            AI Thread Summary & Insights
          </h4>
        </div>
        <button
          onClick={onSummarize}
          disabled={loading}
          className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-200 dark:hover:bg-zinc-700"
        >
          {loading ? 'Analyzing...' : summary ? 'Refresh Summary' : 'Summarize Thread'}
        </button>
      </div>

      {!summary ? (
        <p className="mt-2.5 text-xs text-slate-500 dark:text-zinc-400">
          Generate a structured summary to extract action items, deadlines, and important dates from
          this conversation.
        </p>
      ) : (
        <div className="mt-3 space-y-3">
          <p className="text-sm leading-relaxed text-slate-700 dark:text-zinc-200">
            {summary.summary}
          </p>

          <div className="grid gap-3 sm:grid-cols-2">
            {summary.action_items.length > 0 && (
              <div className="rounded-lg border border-slate-200/80 bg-white p-3 dark:border-zinc-800 dark:bg-zinc-950/60">
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-800 dark:text-zinc-200">
                  <CheckSquare className="h-3.5 w-3.5 text-emerald-500" />
                  Action Items
                </div>
                <ul className="space-y-1 text-xs text-slate-600 dark:text-zinc-300">
                  {summary.action_items.map((item, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-emerald-500" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {(summary.deadlines.length > 0 || summary.important_dates.length > 0) && (
              <div className="rounded-lg border border-slate-200/80 bg-white p-3 dark:border-zinc-800 dark:bg-zinc-950/60">
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-800 dark:text-zinc-200">
                  <Clock className="h-3.5 w-3.5 text-amber-500" />
                  Deadlines & Dates
                </div>
                {summary.deadlines.length > 0 && (
                  <ul className="space-y-1 text-xs text-slate-600 dark:text-zinc-300">
                    {summary.deadlines.map((dl, idx) => (
                      <li key={idx} className="flex items-start gap-1.5">
                        <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-amber-500" />
                        <span>{dl}</span>
                      </li>
                    ))}
                  </ul>
                )}
                {summary.important_dates.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {summary.important_dates.map((dt, idx) => (
                      <span
                        key={idx}
                        className="inline-flex items-center gap-1 rounded-md bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-700 dark:text-amber-300"
                      >
                        <CalendarClock className="h-3 w-3" />
                        {dt}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
