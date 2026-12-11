import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  FileEdit,
  Inbox,
  MailCheck,
  MailOpen,
  RefreshCw,
  Sparkles,
  Tag,
} from 'lucide-react';
import { CategoryBreakdownChart } from '@/components/analytics/CategoryBreakdownChart';
import { KPICard } from '@/components/analytics/KPICard';
import { WeeklyActivityChart } from '@/components/analytics/WeeklyActivityChart';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/context/ToastContext';
import { apiRequest } from '@/lib/api';
import type { AnalyticsOverview, GmailStatus, SyncEmailsResponse } from '@/types';

export function DashboardPage() {
  const { showToast } = useToast();
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);

  const loadDashboard = useCallback(async () => {
    try {
      const [overview, status] = await Promise.all([
        apiRequest<AnalyticsOverview>('/analytics/overview'),
        apiRequest<GmailStatus>('/gmail/status'),
      ]);
      setAnalytics(overview);
      setGmailStatus(status);
    } catch (err) {
      showToast('error', 'Failed to load dashboard', (err as Error).message);
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleConnectDemo = async () => {
    setSyncing(true);
    try {
      await apiRequest('/gmail/connect-demo', { method: 'POST' });
      await apiRequest('/rules/seed-defaults', { method: 'POST' });
      await apiRequest('/rules/run', { method: 'POST' });
      showToast('success', 'Demo Gmail connected', 'Synced sample inbox and ran AI classification.');
      await loadDashboard();
    } catch (err) {
      showToast('error', 'Connection failed', (err as Error).message);
    } finally {
      setSyncing(false);
    }
  };

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await apiRequest<SyncEmailsResponse>('/gmail/sync', { method: 'POST' });
      showToast(
        'success',
        'Inbox synced',
        `${res.synced_count} checked, ${res.new_count} new, ${res.rules_triggered} rules applied.`,
      );
      await loadDashboard();
    } catch (err) {
      showToast('error', 'Sync failed', (err as Error).message);
    } finally {
      setSyncing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-zinc-100">
            Analytics Overview
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-zinc-400">
            Real-time intelligence across synced Gmail messages, AI triage, and automation drafts.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          {gmailStatus?.connected ? (
            <button
              onClick={handleSync}
              disabled={syncing}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
              {syncing ? 'Syncing...' : 'Sync Gmail'}
            </button>
          ) : null}
          <Link
            to="/inbox"
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-700"
          >
            <Inbox className="h-3.5 w-3.5" />
            Open Smart Inbox
          </Link>
        </div>
      </div>

      {/* Gmail Connection Banner */}
      {!loading && gmailStatus && !gmailStatus.connected && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-brand-200 bg-gradient-to-r from-brand-50 to-indigo-50/70 p-5 dark:border-brand-500/30 dark:from-brand-950/40 dark:to-zinc-900">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
                Connect your Gmail account to unlock AI triage
              </h2>
              <p className="mt-0.5 text-xs text-slate-600 dark:text-zinc-400">
                Link Google OAuth in Settings, or launch the Safe Demo Gmail Inbox with sample
                threads, AI summaries, and starter automation rules.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleConnectDemo}
              disabled={syncing}
              className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-50"
            >
              {syncing ? 'Setting up...' : 'Connect Demo Gmail'}
            </button>
            <Link
              to="/settings"
              className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
            >
              OAuth Settings
            </Link>
          </div>
        </div>
      )}

      {/* KPI Grid */}
      {loading || !analytics ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full rounded-2xl" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <KPICard
            title="Total Processed"
            value={analytics.total_emails}
            subtitle={gmailStatus?.account?.gmail_address || 'No Gmail linked'}
            icon={<MailCheck className="h-4 w-4" />}
          />
          <KPICard
            title="Important & Urgent"
            value={analytics.important_emails}
            subtitle="High-priority messages"
            icon={<AlertTriangle className="h-4 w-4" />}
            accentClass="bg-rose-500/10 text-rose-600 dark:text-rose-400"
          />
          <KPICard
            title="Unread Emails"
            value={analytics.unread_emails}
            subtitle="Awaiting review"
            icon={<MailOpen className="h-4 w-4" />}
            accentClass="bg-amber-500/10 text-amber-600 dark:text-amber-400"
          />
          <KPICard
            title="Emails Categorized"
            value={analytics.categorized_emails}
            subtitle={`${analytics.active_rules_count} active rules`}
            icon={<Tag className="h-4 w-4" />}
            accentClass="bg-sky-500/10 text-sky-600 dark:text-sky-400"
          />
          <KPICard
            title="AI Drafts"
            value={analytics.ai_drafts_count}
            subtitle={`${analytics.sent_drafts_count} confirmed & sent`}
            icon={<FileEdit className="h-4 w-4" />}
            accentClass="bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
          />
        </div>
      )}

      {/* Charts */}
      {analytics && (
        <div className="grid gap-6 lg:grid-cols-2">
          <WeeklyActivityChart data={analytics.weekly_activity} />
          <CategoryBreakdownChart data={analytics.category_breakdown} />
        </div>
      )}

      {/* Recent Activity Audit Feed */}
      {analytics && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/70">
          <div className="mb-4 flex items-center gap-2">
            <Activity className="h-4 w-4 text-brand-500" />
            <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
              Recent AI & Automation Activity
            </h3>
          </div>
          {analytics.recent_activity.length === 0 ? (
            <p className="text-xs text-slate-500 dark:text-zinc-400">
              No activity recorded yet. Sync your inbox to begin.
            </p>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-zinc-800">
              {analytics.recent_activity.map((item) => (
                <div key={item.id} className="flex items-center justify-between gap-4 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-slate-800 dark:text-zinc-200">
                      {item.description}
                    </p>
                    <p className="text-[11px] uppercase tracking-wider text-slate-400">
                      {item.event_type.replace('_', ' ')}
                    </p>
                  </div>
                  <span className="shrink-0 text-[11px] text-slate-400">
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
