import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

interface CategorySlice {
  category: string;
  count: number;
  color: string;
}

export function CategoryBreakdownChart({ data }: { data: CategorySlice[] }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/70">
      <div className="mb-4">
        <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
          AI Category Distribution
        </h3>
        <p className="text-xs text-slate-500 dark:text-zinc-400">
          Messages grouped across all 7 SmartMail categories
        </p>
      </div>

      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 12, bottom: 0 }}>
            <XAxis
              type="number"
              allowDecimals={false}
              tick={{ fontSize: 12, fill: '#94a3b8' }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              type="category"
              dataKey="category"
              width={86}
              tick={{ fontSize: 12, fill: '#94a3b8' }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              cursor={{ fill: 'rgba(148, 163, 184, 0.08)' }}
              contentStyle={{
                backgroundColor: '#18181b',
                border: '1px solid #27272a',
                borderRadius: '10px',
                color: '#f4f4f5',
                fontSize: '12px',
              }}
            />
            <Bar dataKey="count" name="Emails" radius={[0, 6, 6, 0]} barSize={18}>
              {data.map((entry, idx) => (
                <Cell key={idx} fill={entry.color} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
