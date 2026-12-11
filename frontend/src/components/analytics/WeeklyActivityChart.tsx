import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

interface WeeklyPoint {
  date: string;
  label: string;
  received: number;
  categorized: number;
  drafts: number;
}

export function WeeklyActivityChart({ data }: { data: WeeklyPoint[] }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/70">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
            Weekly Email Activity
          </h3>
          <p className="text-xs text-slate-500 dark:text-zinc-400">
            7-day trend across received, AI-categorized, and drafted replies
          </p>
        </div>
      </div>

      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
            <defs>
              <linearGradient id="receivedFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="draftsFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#10b981" stopOpacity={0.28} />
                <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.18} />
            <XAxis
              dataKey="label"
              tick={{ fontSize: 12, fill: '#94a3b8' }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              allowDecimals={false}
              tick={{ fontSize: 12, fill: '#94a3b8' }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#18181b',
                border: '1px solid #27272a',
                borderRadius: '10px',
                color: '#f4f4f5',
                fontSize: '12px',
              }}
            />
            <Area
              type="monotone"
              dataKey="received"
              name="Received"
              stroke="#6366f1"
              strokeWidth={2}
              fill="url(#receivedFill)"
            />
            <Area
              type="monotone"
              dataKey="categorized"
              name="Categorized"
              stroke="#0ea5e9"
              strokeWidth={2}
              fillOpacity={0}
            />
            <Area
              type="monotone"
              dataKey="drafts"
              name="AI Drafts"
              stroke="#10b981"
              strokeWidth={2}
              fill="url(#draftsFill)"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
