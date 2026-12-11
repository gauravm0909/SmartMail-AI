import { useEffect, useState } from 'react';
import { CheckCircle2, Eye, Send, ShieldAlert, Sparkles } from 'lucide-react';
import { Modal } from '@/components/ui/Modal';
import { useToast } from '@/context/ToastContext';
import { apiRequest } from '@/lib/api';
import type { Draft, EmailMetadata, ReplyTone } from '@/types';

interface ReplyComposerModalProps {
  open: boolean;
  email: EmailMetadata | null;
  initialDraft?: Draft | null;
  onClose: () => void;
  onDraftChanged: () => void;
}

const TONES: Array<{ value: ReplyTone; label: string; hint: string }> = [
  { value: 'professional', label: 'Professional', hint: 'Clear, structured, executive' },
  { value: 'friendly', label: 'Friendly', hint: 'Warm, approachable, conversational' },
  { value: 'formal', label: 'Formal', hint: 'Polite, official correspondence' },
];

export function ReplyComposerModal({
  open,
  email,
  initialDraft,
  onClose,
  onDraftChanged,
}: ReplyComposerModalProps) {
  const { showToast } = useToast();
  const [tone, setTone] = useState<ReplyTone>('professional');
  const [instructions, setInstructions] = useState('');
  const [draft, setDraft] = useState<Draft | null>(null);
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [previewMode, setPreviewMode] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    if (open && initialDraft) {
      setDraft(initialDraft);
      setTone(initialDraft.tone);
      setSubject(initialDraft.subject);
      setBody(initialDraft.body);
      setPreviewMode(false);
    } else if (open && email) {
      setDraft(null);
      setTone('professional');
      setInstructions('');
      setSubject(email.subject.toLowerCase().startsWith('re:') ? email.subject : `Re: ${email.subject}`);
      setBody('');
      setPreviewMode(false);
    }
  }, [open, initialDraft, email]);

  if (!email) return null;

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const created = await apiRequest<Draft>(`/ai/reply/${email.id}`, {
        method: 'POST',
        body: JSON.stringify({ tone, instructions: instructions.trim() || null }),
      });
      setDraft(created);
      setSubject(created.subject);
      setBody(created.body);
      setPreviewMode(false);
      onDraftChanged();
      showToast('success', 'AI draft generated', `Created ${tone} draft (${created.ai_provider}).`);
    } catch (err) {
      showToast('error', 'Failed to generate reply', (err as Error).message);
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveEdit = async () => {
    if (!draft) return;
    setSaving(true);
    try {
      const updated = await apiRequest<Draft>(`/ai/drafts/${draft.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ subject, body, tone }),
      });
      setDraft(updated);
      onDraftChanged();
      showToast('success', 'Draft saved', 'Your edits were saved safely.');
    } catch (err) {
      showToast('error', 'Failed to save draft', (err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmSend = async () => {
    if (!draft) return;
    setSending(true);
    try {
      await apiRequest<Draft>(`/ai/drafts/${draft.id}/send`, {
        method: 'POST',
        body: JSON.stringify({ confirmed: true, subject, body }),
      });
      onDraftChanged();
      showToast('success', 'Reply sent', `Delivered reply to ${email.sender_email}.`);
      onClose();
    } catch (err) {
      showToast('error', 'Send failed', (err as Error).message);
    } finally {
      setSending(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="AI Email Reply Composer"
      subtitle={`Replying to ${email.sender_name} <${email.sender_email}>`}
    >
      <div className="space-y-4">
        {/* Tone & Instructions */}
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-zinc-800 dark:bg-zinc-950/60">
          <div className="grid gap-2 sm:grid-cols-3">
            {TONES.map((item) => (
              <button
                key={item.value}
                type="button"
                onClick={() => setTone(item.value)}
                className={`rounded-lg border p-2.5 text-left transition ${
                  tone === item.value
                    ? 'border-brand-500 bg-brand-50/80 dark:border-brand-500 dark:bg-brand-500/15'
                    : 'border-slate-200 bg-white hover:border-slate-300 dark:border-zinc-800 dark:bg-zinc-900'
                }`}
              >
                <p className="text-xs font-semibold text-slate-900 dark:text-zinc-100">
                  {item.label}
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500 dark:text-zinc-400">{item.hint}</p>
              </button>
            ))}
          </div>

          <div className="mt-3 flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="Optional guidance (e.g., confirm meeting for Thursday at 2 PM)..."
              className="flex-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 placeholder-slate-400 focus:border-brand-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
            />
            <button
              type="button"
              onClick={handleGenerate}
              disabled={generating}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {generating ? 'Generating...' : draft ? 'Regenerate' : 'Generate Reply'}
            </button>
          </div>
        </div>

        {/* Editor or Preview */}
        {draft ? (
          previewMode ? (
            <div className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 dark:border-emerald-900/50 dark:bg-emerald-950/20">
              <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-400">
                <CheckCircle2 className="h-4 w-4" />
                Final Preview — Explicit Confirmation Required Before Sending
              </div>
              <div className="space-y-1 text-xs text-slate-600 dark:text-zinc-300">
                <p>
                  <span className="font-semibold">To:</span> {email.sender_name} &lt;
                  {email.sender_email}&gt;
                </p>
                <p>
                  <span className="font-semibold">Subject:</span> {subject}
                </p>
              </div>
              <div className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-3.5 text-sm leading-relaxed text-slate-800 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100">
                {body}
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-zinc-300">
                  Subject
                </label>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-brand-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-zinc-300">
                  Reply Body (Editable)
                </label>
                <textarea
                  rows={8}
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-white p-3 text-sm leading-relaxed text-slate-900 focus:border-brand-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
                />
              </div>
            </div>
          )
        ) : (
          <div className="rounded-xl border border-dashed border-slate-200 py-8 text-center text-xs text-slate-500 dark:border-zinc-800 dark:text-zinc-400">
            Select a tone above and click <strong>Generate Reply</strong> to create an editable draft.
          </div>
        )}

        {/* Footer Safety Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-3 dark:border-zinc-800">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-zinc-400">
            <ShieldAlert className="h-3.5 w-3.5 text-amber-500" />
            SmartMail AI never sends emails without your explicit confirmation.
          </div>

          {draft && (
            <div className="flex items-center gap-2">
              {!previewMode ? (
                <>
                  <button
                    type="button"
                    onClick={handleSaveEdit}
                    disabled={saving}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
                  >
                    {saving ? 'Saving...' : 'Save Draft'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewMode(true)}
                    disabled={!body.trim() || !subject.trim()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-200"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Preview Before Sending
                  </button>
                </>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => setPreviewMode(false)}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
                  >
                    Back to Edit
                  </button>
                  <button
                    type="button"
                    onClick={handleConfirmSend}
                    disabled={sending}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-emerald-700 disabled:opacity-50"
                  >
                    <Send className="h-3.5 w-3.5" />
                    {sending ? 'Sending...' : 'Confirm & Send Reply'}
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
}
