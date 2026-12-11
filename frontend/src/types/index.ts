export type AIProvider = 'gemini' | 'claude' | 'mock';
export type ReplyTone = 'professional' | 'friendly' | 'formal';

export interface NotificationPreferences {
  email_alerts: boolean;
  urgent_digest: boolean;
  rule_notifications: boolean;
  draft_ready: boolean;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  auth_provider: string;
  ai_provider_preference: AIProvider;
  notification_preferences: NotificationPreferences;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface EmailCategory {
  id: number;
  name: string;
  color: string;
  badge_bg: string;
  badge_text: string;
  description: string;
}

export interface GmailAccount {
  id: number;
  gmail_address: string;
  scopes: string[];
  is_demo: boolean;
  is_connected: boolean;
  last_synced_at: string | null;
  created_at: string;
}

export interface GmailStatus {
  connected: boolean;
  account: GmailAccount | null;
  oauth_configured: boolean;
  demo_mode_enabled: boolean;
}

export interface AISummary {
  summary: string;
  key_points: string[];
  action_items: string[];
  deadlines: string[];
  important_dates: string[];
}

export interface EmailMetadata {
  id: number;
  gmail_message_id: string;
  thread_id: string;
  sender_name: string;
  sender_email: string;
  recipient_email: string;
  subject: string;
  snippet: string;
  received_at: string;
  is_read: boolean;
  is_starred: boolean;
  category: EmailCategory | null;
  classification_confidence: number | null;
  classification_reason: string | null;
  ai_summary: AISummary | null;
  labels: string[];
}

export interface EmailThreadMessage {
  message_id: string;
  sender_name: string;
  sender_email: string;
  recipient_email: string;
  sent_at: string;
  body_text: string;
  body_html: string | null;
}

export interface EmailDetail extends EmailMetadata {
  body_text: string;
  body_html: string | null;
  thread_messages: EmailThreadMessage[];
}

export interface EmailListResponse {
  items: EmailMetadata[];
  total: number;
  unread_count: number;
  page: number;
  page_size: number;
}

export interface SyncEmailsResponse {
  synced_count: number;
  new_count: number;
  classified_count: number;
  rules_triggered: number;
  last_synced_at: string;
}

export interface Draft {
  id: number;
  email_id: number;
  tone: ReplyTone;
  subject: string;
  body: string;
  ai_provider: string;
  status: 'draft' | 'edited' | 'sent' | 'discarded';
  sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export type ConditionType =
  | 'sender_contains'
  | 'subject_contains'
  | 'category_equals'
  | 'keyword_match';

export type ActionType =
  | 'apply_label'
  | 'assign_category'
  | 'flag_urgent'
  | 'generate_draft_reply';

export interface AutomationRule {
  id: number;
  name: string;
  description: string;
  is_active: boolean;
  condition_type: ConditionType;
  condition_value: string;
  action_type: ActionType;
  action_value: string;
  priority: number;
  executions_count: number;
  last_executed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface RunRulesResponse {
  evaluated_emails: number;
  rules_triggered: number;
  details: Array<{
    rule_id: number;
    rule_name: string;
    email_id: number;
    email_subject: string;
    action_type: string;
    action_value: string;
  }>;
}

export interface ActivityLog {
  id: number;
  event_type: string;
  entity_type: string | null;
  entity_id: number | null;
  description: string;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface AnalyticsOverview {
  total_emails: number;
  important_emails: number;
  unread_emails: number;
  categorized_emails: number;
  ai_drafts_count: number;
  sent_drafts_count: number;
  active_rules_count: number;
  category_breakdown: Array<{
    category: string;
    count: number;
    color: string;
  }>;
  weekly_activity: Array<{
    date: string;
    label: string;
    received: number;
    categorized: number;
    drafts: number;
  }>;
  recent_activity: ActivityLog[];
}

export interface SettingsResponse {
  user: User;
  gemini_configured: boolean;
  claude_configured: boolean;
  oauth_configured: boolean;
  demo_mode_enabled: boolean;
}
