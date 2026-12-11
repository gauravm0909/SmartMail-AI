import type { EmailCategory } from '@/types';

const CATEGORY_STYLES: Record<string, string> = {
  Urgent: 'bg-rose-500/15 text-rose-600 ring-rose-500/25 dark:text-rose-400',
  Important: 'bg-amber-500/15 text-amber-700 ring-amber-500/25 dark:text-amber-400',
  Work: 'bg-indigo-500/15 text-indigo-700 ring-indigo-500/25 dark:text-indigo-400',
  Personal: 'bg-emerald-500/15 text-emerald-700 ring-emerald-500/25 dark:text-emerald-400',
  Promotions: 'bg-violet-500/15 text-violet-700 ring-violet-500/25 dark:text-violet-400',
  Spam: 'bg-slate-500/15 text-slate-600 ring-slate-500/25 dark:text-zinc-400',
  General: 'bg-sky-500/15 text-sky-700 ring-sky-500/25 dark:text-sky-400',
};

export function CategoryBadge({ category }: { category: EmailCategory | null }) {
  if (!category) {
    return (
      <span className="inline-flex items-center rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500 dark:bg-zinc-800 dark:text-zinc-400">
        Uncategorized
      </span>
    );
  }

  const classes = CATEGORY_STYLES[category.name] || CATEGORY_STYLES.General;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ring-inset ${classes}`}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ backgroundColor: category.color }}
      />
      {category.name}
    </span>
  );
}
