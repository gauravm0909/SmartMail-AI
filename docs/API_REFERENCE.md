# SmartMail AI — REST API Reference

Base URL: `http://localhost:8000/api/v1`  
Interactive OpenAPI Docs: `http://localhost:8000/docs` (Swagger UI) & `http://localhost:8000/redoc`

All endpoints except `/health`, `/auth/register`, `/auth/login`, `/auth/demo-login`, `/auth/google/*`, and `/gmail/callback` require:
```http
Authorization: Bearer <jwt_access_token>
```

---

## 1. Health

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service health status, environment, and demo-mode flag |

---

## 2. Authentication (`/auth`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register a new local user (`email`, `full_name`, `password`) -> `201 TokenResponse` |
| `POST` | `/api/v1/auth/login` | Public | Authenticate with email & password -> `200 TokenResponse` |
| `POST` | `/api/v1/auth/demo-login` | Public | Sign into safe local demo account (`demo@smartmail.ai`) when `ENABLE_DEMO_MODE=true` |
| `GET` | `/api/v1/auth/google/url` | Public | Return Google OAuth 2.0 login consent URL or safe demo indicator |
| `GET` | `/api/v1/auth/google/callback` | Public | Verify OAuth `state`, exchange `code`, upsert user, issue JWT |
| `GET` | `/api/v1/auth/me` | JWT | Return currently authenticated `UserResponse` |

---

## 3. Gmail & Emails (`/gmail`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/gmail/status` | JWT | Return linked Gmail status, demo/OAuth flags, and account metadata |
| `GET` | `/api/v1/gmail/connect-url` | JWT | Generate OAuth consent URL with minimal Gmail scopes |
| `GET` | `/api/v1/gmail/callback` | OAuth State | Link Gmail account and store Fernet-encrypted OAuth tokens |
| `POST` | `/api/v1/gmail/connect-demo` | JWT | Link safe Demo Gmail sandbox, sync sample inbox, classify & run rules |
| `POST` | `/api/v1/gmail/sync` | JWT | Sync recent Gmail messages idempotently (`auto_classify=true` default) |
| `GET` | `/api/v1/gmail/categories` | JWT | List the 7 canonical email categories & UI color tokens |
| `GET` | `/api/v1/gmail/emails` | JWT | Search/filter/paginate emails (`search`, `category`, `is_read`, `is_starred`, `page`, `page_size`) |
| `GET` | `/api/v1/gmail/emails/{email_id}` | JWT | Fetch full email body & thread on demand and mark as read |
| `PATCH` | `/api/v1/gmail/emails/{email_id}` | JWT | Update `is_read`, `is_starred`, or manually override `category_name` |
| `DELETE` | `/api/v1/gmail/disconnect` | JWT | Disconnect Gmail account and wipe stored encrypted OAuth tokens |

---

## 4. AI Intelligence & Replies (`/ai`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/ai/classify/{email_id}` | JWT | Classify an email into one of the 7 categories with confidence & reason |
| `POST` | `/api/v1/ai/classify-all` | JWT | Classify all unclassified emails for the current user |
| `POST` | `/api/v1/ai/summarize/{email_id}` | JWT | Summarize email thread and extract `key_points`, `action_items`, `deadlines`, `important_dates` |
| `POST` | `/api/v1/ai/reply/{email_id}` | JWT | Generate editable reply draft (`tone`: `professional` \| `friendly` \| `formal`, optional `instructions`) |
| `GET` | `/api/v1/ai/drafts` | JWT | List drafts (filterable by `email_id` and `status`) |
| `PATCH` | `/api/v1/ai/drafts/{draft_id}` | JWT | Edit draft `subject`, `body`, or `tone` (`status` -> `edited`) |
| `POST` | `/api/v1/ai/drafts/{draft_id}/send` | JWT | Send draft ONLY when `{ "confirmed": true }` is explicitly passed (`400` otherwise) |
| `DELETE` | `/api/v1/ai/drafts/{draft_id}` | JWT | Discard an unsent draft |

---

## 5. Automation Rules (`/rules`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/rules` | JWT | List automation rules ordered by priority |
| `POST` | `/api/v1/rules` | JWT | Create a new rule (`sender_contains`, `subject_contains`, `category_equals`, `keyword_match`) |
| `PATCH` | `/api/v1/rules/{rule_id}` | JWT | Update rule fields or toggle `is_active` |
| `DELETE` | `/api/v1/rules/{rule_id}` | JWT | Delete an automation rule |
| `POST` | `/api/v1/rules/run` | JWT | Evaluate all active rules against inbox and return audit execution log |
| `POST` | `/api/v1/rules/seed-defaults` | JWT | Create 4 starter automation rules idempotently |

---

## 6. Analytics & Settings (`/analytics`, `/settings`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/analytics/overview` | JWT | KPIs, 7-category breakdown, 7-day activity trend, and recent audit logs |
| `GET` | `/api/v1/settings` | JWT | User profile, AI provider preference, notification flags, and server capability flags |
| `PATCH` | `/api/v1/settings` | JWT | Update `full_name`, `ai_provider_preference`, and `notification_preferences` |
| `GET` | `/api/v1/settings/activity-logs` | JWT | Query transparent user activity logs (`limit`, `event_type`) |
