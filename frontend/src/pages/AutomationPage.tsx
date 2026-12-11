import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Play, Plus, Sparkles, Trash2, Workflow } from 'lucide-react';
import { EmptyState } from '@/components/ui/EmptyState';
import { Modal } from '@/components/ui/Modal';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/context/ToastContext';
import { apiRequest } from '@/lib/api';
import type { ActionType, AutomationRule, ConditionType, RunRulesResponse } from '@/types';

const CONDITION_LABELS: Record<ConditionType, string> = {
  sender_contains: 'Sender contains',
  subject_contains: 'Subject contains',
  category_equals: 'Category equals',
  keyword_match: 'Subject or snippet matches',
};

const ACTION_LABELS: Record<ActionType, string> = {
  apply_label: 'Apply label',
  assign_category: 'Assign category',
  flag_urgent: 'Flag urgent & star',
  generate_draft_reply: 'Generate draft reply (never auto-sends)',
};

export function AutomationPage() {
  const { showToast } = useToast();
  const [rules, setRules] = useState<AutomationRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [lastRun, setLastRun] = useState<RunRulesResponse | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [conditionType, setConditionType] = useState<ConditionType>('sender_contains');
  const [conditionValue, setConditionValue] = useState('');
  const [actionType, setActionType] = useState<ActionType>('apply_label');
  const [actionValue, setActionValue] = useState('VIP');
  const [priority, setPriority] = useState(10);

  const loadRules = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiRequest<AutomationRule[]>('/rules');
      setRules(res);
    } catch (err) {
      showToast('error', 'Failed to load rules', (err as Error).message);
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadRules();
  }, [loadRules]);

  const handleSeedStarters = async () => {
    try {
      const res = await apiRequest<AutomationRule[]>('/rules/seed-defaults', { method: 'POST' });
      setRules(res);
      showToast('success', 'Starter rules added', '4 configurable rules are ready to run.');
    } catch (err) {
      showToast('error', 'Failed to seed rules', (err as Error).message);
    }
  };

  const handleRunRules = async () => {
    setRunning(true);
    try {
      const res = await apiRequest<RunRulesResponse>('/rules/run', { method: 'POST' });
      setLastRun(res);
      showToast(
        'success',
        'Automation run complete',
        `Evaluated ${res.evaluated_emails} emails and triggered ${res.rules_triggered} actions.`,
      );
      await loadRules();
    } catch (err) {
      showToast('error', 'Execution failed', (err as Error).message);
    } finally {
      setRunning(false);
    }
  };

  const handleCreateRule = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest<AutomationRule>('/rules', {
        method: 'POST',
        body: JSON.stringify({
          name,
          description,
          condition_type: conditionType,
          condition_value: conditionValue,
          action_type: actionType,
          action_value: actionValue,
          priority,
        }),
      });
      showToast('success', 'Rule created', name);
      setModalOpen(false);
      setName('');
      setDescription('');
      setConditionValue('');
      await loadRules();
    } catch (err) {
      showToast('error', 'Failed to create rule', (err as Error).message);
    }
  };

  const handleToggleRule = async (rule: AutomationRule) => {
    try {
      const updated = await apiRequest<AutomationRule>(`/rules/${rule.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !rule.is_active }),
      });
      setRules((prev) => prev.map((r) => (r.id === rule.id ? updated : r)));
    } catch (err) {
      showToast('error', 'Update failed', (err as Error).message);
    }
  };

  const handleDeleteRule = async (ruleId: number) => {
    try {
      await apiRequest(`/rules/${ruleId}`, { method: 'DELETE' });
      setRules((prev) => prev.filter((r) => r.id !== ruleId));
      showToast('info', 'Rule deleted');
    } catch (err) {
      showToast('error', 'Delete failed', (err as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-zinc-100">
            Email Automation Rules
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-zinc-400">
            Configure transparent triage rules. Draft actions always wait for explicit send approval.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {rules.length === 0 && (
            <button
              onClick={handleSeedStarters}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
            >
              <Sparkles className="h-3.5 w-3.5 text-brand-500" />
              Add Starter Rules
            </button>
          )}
          <button
            onClick={handleRunRules}
            disabled={running || rules.length === 0}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
          >
            <Play className="h-3.5 w-3.5 text-emerald-500" />
            {running ? 'Running...' : 'Run Active Rules'}
          </button>
          <button
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-brand-700"
          >
            <Plus className="h-3.5 w-3.5" />
            New Rule
          </button>
        </div>
      </div>

      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full rounded-2xl" />
          ))}
        </div>
      ) : rules.length === 0 ? (
        <EmptyState
          icon={<Workflow className="h-5 w-5" />}
          title="No automation rules configured"
          description="Create custom rules to label VIP senders, flag urgent alerts, or prepare AI reply drafts automatically."
          action={
            <button
              onClick={handleSeedStarters}
              className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700"
            >
              Load Starter Rules
            </button>
          }
        />
      ) : (
        <div className="grid gap-4">
          {rules.map((rule) => (
            <div
              key={rule.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/70"
            >
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
                    {rule.name}
                  </h3>
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-zinc-800 dark:text-zinc-300">
                    Priority {rule.priority}
                  </span>
                  <span className="rounded-md bg-brand-500/10 px-2 py-0.5 text-[11px] font-medium text-brand-700 dark:text-brand-300">
                    {rule.executions_count} runs
                  </span>
                </div>
                {rule.description && (
                  <p className="text-xs text-slate-500 dark:text-zinc-400">{rule.description}</p>
                )}
                <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
                  <span className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 dark:border-zinc-700 dark:bg-zinc-950">
                    IF{' '}
                    <strong>{CONDITION_LABELS[rule.condition_type]}</strong>{' '}
                    <code>&quot;{rule.condition_value}&quot;</code>
                  </span>
                  <span className="text-slate-400">-&gt;</span>
                  <span className="rounded-lg border border-emerald-200 bg-emerald-50/60 px-2.5 py-1 text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/30 dark:text-emerald-300">
                    THEN <strong>{ACTION_LABELS[rule.action_type]}</strong>:{' '}
                    <code>{rule.action_value}</code>
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <button
                  onClick={() => handleToggleRule(rule)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    rule.is_active
                      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                      : 'bg-slate-200 text-slate-600 dark:bg-zinc-800 dark:text-zinc-400'
                  }`}
                >
                  {rule.is_active ? 'Active' : 'Paused'}
                </button>
                <button
                  onClick={() => handleDeleteRule(rule.id)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-rose-600 dark:hover:bg-zinc-800"
                  aria-label="Delete rule"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {lastRun && lastRun.details.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/70">
          <h3 className="mb-3 text-sm font-semibold text-slate-900 dark:text-zinc-100">
            Last Run Execution Log ({lastRun.rules_triggered} actions applied)
          </h3>
          <div className="divide-y divide-slate-100 dark:divide-zinc-800">
            {lastRun.details.map((d, idx) => (
              <div key={idx} className="flex flex-wrap items-center justify-between gap-2 py-2 text-xs">
                <span className="font-medium text-slate-800 dark:text-zinc-200">
                  [{d.rule_name}] applied <code>{d.action_type}</code> ({d.action_value})
                </span>
                <span className="truncate text-slate-500 dark:text-zinc-400">{d.email_subject}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Create Automation Rule"
        subtitle="Rules run automatically on inbox sync and on demand."
      >
        <form onSubmit={handleCreateRule} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium">Rule Name</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Flag Security Alerts"
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium">Description</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional explanation of what this rule automates"
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium">Condition</label>
              <select
                value={conditionType}
                onChange={(e) => setConditionType(e.target.value as ConditionType)}
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
              >
                {Object.entries(CONDITION_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Match Value</label>
              <input
                type="text"
                required
                value={conditionValue}
                onChange={(e) => setConditionValue(e.target.value)}
                placeholder="e.g., stripe.com or Urgent"
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium">Action</label>
              <select
                value={actionType}
                onChange={(e) => setActionType(e.target.value as ActionType)}
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
              >
                {Object.entries(ACTION_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Action Value</label>
              <input
                type="text"
                required
                value={actionValue}
                onChange={(e) => setActionValue(e.target.value)}
                placeholder="VIP / Work / professional"
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Priority (1-100)</label>
              <input
                type="number"
                min={1}
                max={100}
                value={priority}
                onChange={(e) => setPriority(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium dark:border-zinc-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700"
            >
              Create Rule
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
