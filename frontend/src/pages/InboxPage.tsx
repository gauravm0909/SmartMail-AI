import { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  FileEdit,
  Inbox,
  MailOpen,
  RefreshCw,
  Reply,
  Search,
  Sparkles,
  Star,
  Trash2,
} from 'lucide-react';
import { CategoryBadge } from '@/components/inbox/CategoryBadge';
import { ReplyComposerModal } from '@/components/inbox/ReplyComposerModal';
import { SummaryPanel } from '@/components/inbox/SummaryPanel';
import { EmptyState } from '@/components/ui/EmptyState';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/context/ToastContext';
import { apiRequest } from '@/lib/api';
import type {
  Draft,
  EmailCategory,
  EmailDetail,
  EmailListResponse,
  EmailMetadata,
  GmailStatus,
  SyncEmailsResponse,
} from '@/types';

export function InboxPage() {
  const { showToast } = useToast();

  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [categories, setCategories] = useState<EmailCategory[]>([]);
  const [emails, setEmails] = useState<EmailMetadata[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<EmailDetail | null>(null);
  const [drafts, setDrafts] = useState<Draft[]>([]);

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [unreadOnly, setUnreadOnly] = useState(false);

  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [classifying, setClassifying] = useState(false);

  const [composerOpen, setComposerOpen] = useState(false);
  const [editingDraft, setEditingDraft] = useState<Draft | null>(null);

  const loadEmails = useCallback(async () => {
    setLoadingList(true);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set('search', search.trim());
      if (categoryFilter !== 'All') params.set('category', categoryFilter);
      if (unreadOnly) params.set('is_read', 'false');

      const [listRes, statusRes, catsRes] = await Promise.all([
        apiRequest<EmailListResponse>(`/gmail/emails?${params.toString()}`),
        apiRequest<GmailStatus>('/gmail/status'),
        apiRequest<EmailCategory[]>('/gmail/categories'),
      ]);
      setEmails(listRes.items);
      setUnreadCount(listRes.unread_count);
      setGmailStatus(statusRes);
      setCategories(catsRes);

      setSelectedId((prevSelected) => {
        if (listRes.items.length === 0) {
          setDetail(null);
          return null;
        }
        if (prevSelected && listRes.items.some((item) => item.id === prevSelected)) {
          return prevSelected;
        }
        return listRes.items[0].id;
      });
    } catch (err) {
      showToast('error', 'Failed to load inbox', (err as Error).message);
    } finally {
      setLoadingList(false);
    }
  }, [search, categoryFilter, unreadOnly, showToast]);

  const loadEmailDetailAndDrafts = useCallback(
    async (emailId: number) => {
      setLoadingDetail(true);
      try {
        const [emailRes, draftsRes] = await Promise.all([
          apiRequest<EmailDetail>(`/gmail/emails/${emailId}`),
          apiRequest<Draft[]>(`/ai/drafts?email_id=${emailId}`),
        ]);
        setDetail(emailRes);
        setDrafts(draftsRes.filter((d) => d.status !== 'discarded'));
        setEmails((prev) => {
          const target = prev.find((item) => item.id === emailId);
          if (target && !target.is_read) {
            setUnreadCount((count) => Math.max(0, count - 1));
          }
          return prev.map((item) => (item.id === emailId ? { ...item, is_read: true } : item));
        });
      } catch (err) {
        showToast('error', 'Failed to open email', (err as Error).message);
      } finally {
        setLoadingDetail(false);
      }
    },
    [showToast],
  );

  useEffect(() => {
    void loadEmails();
  }, [loadEmails]);

  useEffect(() => {
    if (selectedId !== null) {
      void loadEmailDetailAndDrafts(selectedId);
    }
  }, [selectedId, loadEmailDetailAndDrafts]);

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await apiRequest<SyncEmailsResponse>('/gmail/sync', { method: 'POST' });
      showToast(
        'success',
        'Inbox synced',
        `${res.new_count} new emails, ${res.classified_count} classified, ${res.rules_triggered} rules triggered.`,
      );
      await loadEmails();
    } catch (err) {
      showToast('error', 'Sync failed', (err as Error).message);
    } finally {
      setSyncing(false);
    }
  };

  const handleConnectDemo = async () => {
    setSyncing(true);
    try {
      await apiRequest('/gmail/connect-demo', { method: 'POST' });
      await apiRequest('/rules/seed-defaults', { method: 'POST' });
      await apiRequest('/rules/run', { method: 'POST' });
      showToast('success', 'Demo Gmail ready', 'Synced sample inbox with AI categories.');
      await loadEmails();
    } catch (err) {
      showToast('error', 'Demo connection failed', (err as Error).message);
    } finally {
      setSyncing(false);
    }
  };

  const handleToggleStar = async (email: EmailMetadata) => {
    try {
      const updated = await apiRequest<EmailMetadata>(`/gmail/emails/${email.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_starred: !email.is_starred }),
      });
      setEmails((prev) => prev.map((e) => (e.id === email.id ? updated : e)));
      if (detail?.id === email.id) {
        setDetail((prev) => (prev ? { ...prev, is_starred: updated.is_starred } : prev));
      }
    } catch (err) {
      showToast('error', 'Update failed', (err as Error).message);
    }
  };

  const handleReclassify = async () => {
    if (!detail) return;
    setClassifying(true);
    try {
      const res = await apiRequest<{
        category: EmailCategory;
        confidence: number;
        reason: string;
        provider_used: string;
      }>(`/ai/classify/${detail.id}`, { method: 'POST' });

      setDetail((prev) =>
        prev
          ? {
              ...prev,
              category: res.category,
              classification_confidence: res.confidence,
              classification_reason: res.reason,
            }
          : prev,
      );
      setEmails((prev) =>
        prev.map((e) =>
          e.id === detail.id
            ? {
                ...e,
                category: res.category,
                classification_confidence: res.confidence,
                classification_reason: res.reason,
              }
            : e,
        ),
      );
      showToast('success', `Classified as ${res.category.name}`, `Provider: ${res.provider_used}`);
    } catch (err) {
      showToast('error', 'Classification failed', (err as Error).message);
    } finally {
      setClassifying(false);
    }
  };

  const handleSummarize = async () => {
    if (!detail) return;
    setSummarizing(true);
    try {
      const res = await apiRequest<{
        summary: string;
        key_points: string[];
        action_items: string[];
        deadlines: string[];
        important_dates: string[];
        provider_used: string;
      }>(`/ai/summarize/${detail.id}`, { method: 'POST' });

      setDetail((prev) =>
        prev
          ? {
              ...prev,
              ai_summary: {
                summary: res.summary,
                key_points: res.key_points,
                action_items: res.action_items,
                deadlines: res.deadlines,
                important_dates: res.important_dates,
              },
            }
          : prev,
      );
      showToast('success', 'Thread summarized', `Insights extracted (${res.provider_used}).`);
    } catch (err) {
      showToast('error', 'Summarization failed', (err as Error).message);
    } finally {
      setSummarizing(false);
    }
  };

  const handleDiscardDraft = async (draftId: number) => {
    try {
      await apiRequest(`/ai/drafts/${draftId}`, { method: 'DELETE' });
      setDrafts((prev) => prev.filter((d) => d.id !== draftId));
      showToast('info', 'Draft discarded');
    } catch (err) {
      showToast('error', 'Discard failed', (err as Error).message);
    }
  };

  return (
    <div className="space-y-4">
      {/* Header & Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-zinc-100">
            Smart Inbox
          </h1>
          <p className="text-xs text-slate-500 dark:text-zinc-400">
            {gmailStatus?.connected
              ? `Connected: ${gmailStatus.account?.gmail_address} (${unreadCount} unread)`
              : 'Connect Gmail or launch Demo Inbox to start triaging emails'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {gmailStatus?.connected ? (
            <button
              onClick={handleSync}
              disabled={syncing}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
              {syncing ? 'Syncing...' : 'Sync & Classify'}
            </button>
          ) : (
            <button
              onClick={handleConnectDemo}
              disabled={syncing}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {syncing ? 'Connecting...' : 'Connect Demo Gmail'}
            </button>
          )}
        </div>
      </div>

      {/* Search & Category Filter Bar */}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/70">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative min-w-[220px] flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search sender, subject, or keywords..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs text-slate-900 placeholder-slate-400 focus:border-brand-500 focus:bg-white focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            />
          </div>

          <button
            onClick={() => setUnreadOnly((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition ${
              unreadOnly
                ? 'border-brand-500 bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300'
                : 'border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800'
            }`}
          >
            <MailOpen className="h-3.5 w-3.5" />
            Unread Only
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {['All', ...categories.map((c) => c.name)].map((catName) => (
            <button
              key={catName}
              onClick={() => setCategoryFilter(catName)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                categoryFilter === catName
                  ? 'bg-slate-900 text-white dark:bg-zinc-100 dark:text-zinc-900'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-700'
              }`}
            >
              {catName}
            </button>
          ))}
        </div>
      </div>

      {/* Split Pane Inbox */}
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Email List */}
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-5 dark:border-zinc-800 dark:bg-zinc-900/70">
          {loadingList ? (
            <div className="space-y-3 p-4">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-20 w-full rounded-xl" />
              ))}
            </div>
          ) : emails.length === 0 ? (
            <div className="p-4">
              <EmptyState
                icon={<Inbox className="h-5 w-5" />}
                title="No emails match your filters"
                description="Sync your Gmail inbox or clear search filters to view messages."
              />
            </div>
          ) : (
            <div className="max-h-[70vh] divide-y divide-slate-100 overflow-y-auto dark:divide-zinc-800">
              {emails.map((email) => {
                const isSelected = selectedId === email.id;
                return (
                  <div
                    key={email.id}
                    onClick={() => setSelectedId(email.id)}
                    className={`cursor-pointer p-4 transition ${
                      isSelected
                        ? 'bg-brand-50/70 dark:bg-brand-500/10'
                        : 'hover:bg-slate-50 dark:hover:bg-zinc-800/50'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-2">
                        {!email.is_read && (
                          <span className="h-2 w-2 shrink-0 rounded-full bg-brand-600" />
                        )}
                        <p
                          className={`truncate text-xs ${
                            email.is_read
                              ? 'font-medium text-slate-700 dark:text-zinc-300'
                              : 'font-bold text-slate-900 dark:text-zinc-100'
                          }`}
                        >
                          {email.sender_name || email.sender_email}
                        </p>
                      </div>
                      <div className="flex shrink-0 items-center gap-1.5">
                        <span className="text-[11px] text-slate-400">
                          {new Date(email.received_at).toLocaleDateString()}
                        </span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleToggleStar(email);
                          }}
                          className="rounded p-0.5 text-slate-400 hover:text-amber-500"
                          aria-label="Toggle star"
                        >
                          <Star
                            className={`h-3.5 w-3.5 ${
                              email.is_starred ? 'fill-amber-400 text-amber-400' : ''
                            }`}
                          />
                        </button>
                      </div>
                    </div>

                    <p
                      className={`mt-1 truncate text-sm ${
                        email.is_read
                          ? 'font-medium text-slate-800 dark:text-zinc-200'
                          : 'font-semibold text-slate-900 dark:text-white'
                      }`}
                    >
                      {email.subject}
                    </p>
                    <p className="mt-0.5 line-clamp-2 text-xs text-slate-500 dark:text-zinc-400">
                      {email.snippet}
                    </p>

                    <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                      <CategoryBadge category={email.category} />
                      {email.labels
                        .filter((l) => l !== 'INBOX' && l !== 'UNREAD')
                        .slice(0, 2)
                        .map((lbl) => (
                          <span
                            key={lbl}
                            className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-zinc-800 dark:text-zinc-400"
                          >
                            {lbl}
                          </span>
                        ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Email Detail + AI Workspace */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-7 dark:border-zinc-800 dark:bg-zinc-900/70">
          {loadingDetail ? (
            <div className="space-y-4">
              <Skeleton className="h-8 w-2/3" />
              <Skeleton className="h-24 w-full" />
              <Skeleton className="h-48 w-full" />
            </div>
          ) : !detail ? (
            <EmptyState
              icon={<MailOpen className="h-5 w-5" />}
              title="Select an email to inspect"
              description="Choose any message from the left pane to view full thread content, run AI summarization, or compose a reply."
            />
          ) : (
            <div className="space-y-5">
              {/* Subject & Actions */}
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4 dark:border-zinc-800">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <CategoryBadge category={detail.category} />
                    {detail.classification_confidence && (
                      <span className="text-[11px] text-slate-400">
                        {Math.round(detail.classification_confidence * 100)}% confidence
                      </span>
                    )}
                  </div>
                  <h2 className="mt-2 text-lg font-bold text-slate-900 dark:text-zinc-100">
                    {detail.subject}
                  </h2>
                  <p className="mt-1 text-xs text-slate-500 dark:text-zinc-400">
                    From <span className="font-medium text-slate-800 dark:text-zinc-200">{detail.sender_name}</span> &lt;{detail.sender_email}&gt; ·{' '}
                    {new Date(detail.received_at).toLocaleString()}
                  </p>
                  {detail.classification_reason && (
                    <p className="mt-1 text-[11px] italic text-slate-400">
                      AI rationale: {detail.classification_reason}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={handleReclassify}
                    disabled={classifying}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-brand-500" />
                    {classifying ? 'Classifying...' : 'Re-Classify'}
                  </button>
                  <button
                    onClick={() => {
                      setEditingDraft(null);
                      setComposerOpen(true);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-brand-700"
                  >
                    <Reply className="h-3.5 w-3.5" />
                    AI Reply
                  </button>
                </div>
              </div>

              {/* AI Summary Panel */}
              <SummaryPanel
                summary={detail.ai_summary}
                loading={summarizing}
                onSummarize={handleSummarize}
              />

              {/* Saved Drafts for this Email */}
              {drafts.length > 0 && (
                <div className="space-y-2 rounded-xl border border-indigo-200 bg-indigo-50/50 p-3.5 dark:border-indigo-900/50 dark:bg-indigo-950/20">
                  <p className="text-xs font-semibold text-indigo-800 dark:text-indigo-300">
                    Saved AI Reply Drafts ({drafts.length})
                  </p>
                  {drafts.map((d) => (
                    <div
                      key={d.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white p-2.5 dark:border-zinc-800 dark:bg-zinc-900"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600 dark:bg-zinc-800 dark:text-zinc-300">
                            {d.tone}
                          </span>
                          <span
                            className={`inline-flex items-center gap-1 text-[11px] font-medium ${
                              d.status === 'sent'
                                ? 'text-emerald-600 dark:text-emerald-400'
                                : 'text-amber-600 dark:text-amber-400'
                            }`}
                          >
                            {d.status === 'sent' && <CheckCircle2 className="h-3 w-3" />}
                            {d.status}
                          </span>
                        </div>
                        <p className="mt-1 truncate text-xs text-slate-600 dark:text-zinc-300">
                          {d.body}
                        </p>
                      </div>
                      {d.status !== 'sent' && (
                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={() => {
                              setEditingDraft(d);
                              setComposerOpen(true);
                            }}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-zinc-700 dark:text-zinc-200"
                          >
                            <FileEdit className="h-3 w-3" />
                            Review & Send
                          </button>
                          <button
                            onClick={() => handleDiscardDraft(d.id)}
                            className="rounded-md p-1 text-slate-400 hover:text-rose-500"
                            aria-label="Discard draft"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {/* Thread Messages (fetched live on-demand) */}
              <div className="space-y-3">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Conversation ({detail.thread_messages.length || 1} message
                  {(detail.thread_messages.length || 1) > 1 ? 's' : ''})
                </h4>
                {(detail.thread_messages.length > 0
                  ? detail.thread_messages
                  : [
                      {
                        message_id: detail.gmail_message_id,
                        sender_name: detail.sender_name,
                        sender_email: detail.sender_email,
                        recipient_email: detail.recipient_email,
                        sent_at: detail.received_at,
                        body_text: detail.body_text,
                        body_html: detail.body_html,
                      },
                    ]
                ).map((msg) => (
                  <div
                    key={msg.message_id}
                    className="rounded-xl border border-slate-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950/60"
                  >
                    <div className="mb-2 flex items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-slate-800 dark:text-zinc-200">
                        {msg.sender_name} &lt;{msg.sender_email}&gt;
                      </span>
                      <span className="text-[11px] text-slate-400">
                        {new Date(msg.sent_at).toLocaleString()}
                      </span>
                    </div>
                    <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700 dark:text-zinc-300">
                      {msg.body_text}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      <ReplyComposerModal
        open={composerOpen}
        email={detail}
        initialDraft={editingDraft}
        onClose={() => setComposerOpen(false)}
        onDraftChanged={() => {
          if (selectedId !== null) {
            void loadEmailDetailAndDrafts(selectedId);
          }
        }}
      />
    </div>
  );
}
