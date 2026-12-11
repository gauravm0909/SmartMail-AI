import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Bell, Bot, CheckCircle2, Chrome, Link2Off, Save, ShieldCheck, Sparkles } from 'lucide-react';
import { Skeleton } from '@/components/ui/Skeleton';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { apiRequest } from '@/lib/api';
import type {
  AIProvider,
  GmailStatus,
  NotificationPreferences,
  SettingsResponse,
} from '@/types';

export function SettingsPage() {
  const { refreshUser } = useAuth();
  const { showToast } = useToast();

  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [fullName, setFullName] = useState('');
  const [aiProvider, setAiProvider] = useState<AIProvider>('gemini');
  const [notifications, setNotifications] = useState<NotificationPreferences>({
    email_alerts: true,
    urgent_digest: true,
    rule_notifications: true,
    draft_ready: true,
  });

  const loadSettings = useCallback(async () => {
    setLoading(true);
    try {
      const [settingsRes, gmailRes] = await Promise.all([
        apiRequest<SettingsResponse>('/settings'),
        apiRequest<GmailStatus>('/gmail/status'),
      ]);
      setSettings(settingsRes);
      setGmailStatus(gmailRes);
      setFullName(settingsRes.user.full_name);
      setAiProvider(settingsRes.user.ai_provider_preference);
      setNotifications(settingsRes.user.notification_preferences);
    } catch (err) {
      showToast('error', 'Failed to load settings', (err as Error).message);
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  const handleSaveSettings = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await apiRequest<SettingsResponse>('/settings', {
        method: 'PATCH',
        body: JSON.stringify({
          full_name: fullName,
          ai_provider_preference: aiProvider,
          notification_preferences: notifications,
        }),
      });
      setSettings(updated);
      await refreshUser();
      showToast('success', 'Settings saved', `Active AI provider: ${aiProvider.toUpperCase()}`);
    } catch (err) {
      showToast('error', 'Save failed', (err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleConnectRealGmail = async () => {
    try {
      const res = await apiRequest<{ auth_url: string | null; mode: string; message: string }>(
        '/gmail/connect-url',
      );
      if (res.mode === 'oauth' && res.auth_url) {
        window.location.href = res.auth_url;
      } else {
        showToast('info', 'OAuth credentials unset', res.message);
      }
    } catch (err) {
      showToast('error', 'Gmail OAuth error', (err as Error).message);
    }
  };

  const handleConnectDemoGmail = async () => {
    try {
      await apiRequest('/gmail/connect-demo', { method: 'POST' });
      showToast('success', 'Demo Gmail connected', 'Synced sample inbox.');
      await loadSettings();
    } catch (err) {
      showToast('error', 'Failed to connect Demo Gmail', (err as Error).message);
    }
  };

  const handleDisconnectGmail = async () => {
    try {
      await apiRequest('/gmail/disconnect', { method: 'DELETE' });
      showToast('info', 'Gmail disconnected', 'Encrypted OAuth tokens were purged.');
      await loadSettings();
    } catch (err) {
      showToast('error', 'Disconnect failed', (err as Error).message);
    }
  };

  if (loading || !settings) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-56" />
        <Skeleton className="h-44 w-full rounded-2xl" />
        <Skeleton className="h-64 w-full rounded-2xl" />
      </div>
    );
  }

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-zinc-100">
          Settings & Security
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-zinc-400">
          Manage your Gmail OAuth connection, AI model provider, and notification preferences.
        </p>
      </div>

      {/* Connected Gmail Account Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/70">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Chrome className="h-4 w-4 text-brand-500" />
              <h2 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
                Connected Gmail Account
              </h2>
            </div>
            {gmailStatus?.connected && gmailStatus.account ? (
              <div className="space-y-1 pt-1">
                <p className="flex items-center gap-1.5 text-sm font-medium text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" />
                  {gmailStatus.account.gmail_address}
                  {gmailStatus.account.is_demo && (
                    <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-300">
                      DEMO SANDBOX
                    </span>
                  )}
                </p>
                <p className="text-xs text-slate-500 dark:text-zinc-400">
                  Minimal scopes granted: gmail.readonly, gmail.labels, gmail.send (explicit
                  confirm only)
                </p>
              </div>
            ) : (
              <p className="text-xs text-slate-500 dark:text-zinc-400">
                No Gmail account connected. Connect via Google OAuth 2.0 or use Safe Demo Mode.
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {gmailStatus?.connected ? (
              <button
                onClick={handleDisconnectGmail}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100 dark:border-rose-900/50 dark:bg-rose-950/40 dark:text-rose-300"
              >
                <Link2Off className="h-3.5 w-3.5" />
                Disconnect Gmail
              </button>
            ) : (
              <>
                <button
                  onClick={handleConnectRealGmail}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-zinc-700 dark:text-zinc-200"
                >
                  <Chrome className="h-3.5 w-3.5 text-brand-500" />
                  Connect Google OAuth
                </button>
                {gmailStatus?.demo_mode_enabled && (
                  <button
                    onClick={handleConnectDemoGmail}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-brand-700"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Connect Demo Gmail
                  </button>
                )}
              </>
            )}
          </div>
        </div>
      </div>

      {/* Preferences Form */}
      <form
        onSubmit={handleSaveSettings}
        className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/70"
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-zinc-300">
              Full Name
            </label>
            <input
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
            />
          </div>

          <div>
            <label className="mb-1 flex items-center gap-1.5 text-xs font-medium text-slate-700 dark:text-zinc-300">
              <Bot className="h-3.5 w-3.5 text-brand-500" />
              Preferred AI Provider
            </label>
            <select
              value={aiProvider}
              onChange={(e) => setAiProvider(e.target.value as AIProvider)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
            >
              <option value="gemini">
                Google Gemini ({settings.gemini_configured ? 'API Key Configured' : 'Mock Fallback'})
              </option>
              <option value="claude">
                Anthropic Claude ({settings.claude_configured ? 'API Key Configured' : 'Mock Fallback'})
              </option>
              <option value="mock">Local Safe Mock AI</option>
            </select>
          </div>
        </div>

        <div className="border-t border-slate-200 pt-4 dark:border-zinc-800">
          <div className="mb-3 flex items-center gap-2">
            <Bell className="h-4 w-4 text-brand-500" />
            <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
              Notification Preferences
            </h3>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {(
              [
                ['email_alerts', 'Real-time important email alerts'],
                ['urgent_digest', 'Urgent & deadline escalation digest'],
                ['rule_notifications', 'Automation rule execution notifications'],
                ['draft_ready', 'Notify when AI reply draft is ready for review'],
              ] as const
            ).map(([key, label]) => (
              <label
                key={key}
                className="flex cursor-pointer items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs dark:border-zinc-800"
              >
                <span className="font-medium text-slate-700 dark:text-zinc-300">{label}</span>
                <input
                  type="checkbox"
                  checked={notifications[key]}
                  onChange={(e) =>
                    setNotifications((prev) => ({ ...prev, [key]: e.target.checked }))
                  }
                  className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                />
              </label>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4 dark:border-zinc-800">
          <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-zinc-400">
            <ShieldCheck className="h-4 w-4 text-emerald-500" />
            OAuth tokens are encrypted at rest with Fernet; API keys remain strictly server-side.
          </div>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-brand-700 disabled:opacity-50"
          >
            <Save className="h-3.5 w-3.5" />
            {saving ? 'Saving...' : 'Save Preferences'}
          </button>
        </div>
      </form>
    </div>
  );
}
