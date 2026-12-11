# SmartMail AI — Resume Bullet Points & Technical Interview Preparation

## Two Professional Resume Bullet Points

1. **Architected and built SmartMail AI, a full-stack Gmail automation SaaS platform using React, TypeScript, Tailwind CSS, FastAPI, and PostgreSQL**, integrating Google OAuth 2.0 (with Fernet-encrypted token storage and CSRF-signed state tokens) and provider-agnostic Gemini/Claude AI pipelines for 7-category triage, thread summarization, and tone-controlled draft generation.
2. **Engineered a transparent priority-based email automation engine and real-time analytics dashboard**, enforcing human-in-the-loop confirmation before any email dispatch, minimizing PII persistence via on-demand Gmail thread fetching, and containerizing the multi-service stack with Docker, Alembic migrations, and automated Pytest integration tests.

---

## 22 Technical Interview Questions & Answers

### Architecture & System Design

**1. Why did you choose FastAPI over Flask or Django for SmartMail AI's backend?**
FastAPI provides automatic request/response validation via Pydantic v2, built-in OpenAPI/Swagger documentation, clean dependency injection (`Depends(get_db)`, `Depends(get_current_user)`), and high performance for I/O-bound workloads like calling Gmail REST APIs and LLM endpoints.

**2. How did you avoid persisting unnecessary email bodies in PostgreSQL while still supporting fast inbox search and AI features?**
`emails_metadata` stores only lightweight metadata (`gmail_message_id`, `thread_id`, `sender_name`, `sender_email`, `subject`, `snippet`, `received_at`, `labels`, `category_id`, and structured `ai_summary`). When a user opens a message (`GET /api/v1/gmail/emails/{id}`), the backend fetches the full MIME body and conversation thread live from the Gmail API (`threads/{thread_id}?format=full`) without saving raw HTML/text bodies to disk.

**3. How is the AI layer designed to support both Google Gemini and Anthropic Claude without duplicating business logic?**
`services/ai_service.py` uses a provider-agnostic orchestrator (`resolve_ai_provider` and `_call_llm`). Both `google-genai` and `anthropic` are invoked behind a single interface accepting `(system_prompt, user_prompt)` and returning structured JSON parsed by `_extract_json_object`. Switching providers in Settings immediately routes all classification, summarization, and reply generation through the selected model, with a deterministic local mock fallback when keys are absent.

**4. How do you ensure LLM outputs for email classification and summarization don't break downstream code?**
Prompts enforce strict JSON schemas, `_extract_json_object` strips optional Markdown code fences (` ```json ... ``` `) before `json.loads`, candidate category names and confidence scores are clamped/validated against the canonical 7 categories, and a try/except fallback reverts to deterministic heuristic classification/extraction if an API call fails or returns malformed output.

**5. Why does `emails_metadata` have a composite unique constraint on `(gmail_account_id, gmail_message_id)`?**
It guarantees **idempotent syncing**. Re-running `POST /api/v1/gmail/sync` updates mutable fields like `snippet` and `labels` on existing records instead of inserting duplicate rows, and prevents race conditions at the database level.

---

### Security, Authentication & OAuth 2.0

**6. How are Gmail OAuth access and refresh tokens protected at rest in the database?**
Before saving to `connected_gmail_accounts`, `core/security.py` encrypts tokens using `cryptography.fernet` (`encrypt_token`), which provides authenticated symmetric AES-128-CBC + HMAC-SHA256 encryption using `ENCRYPTION_KEY`. Tokens are decrypted only in server memory right before making Gmail API requests, and `DELETE /api/v1/gmail/disconnect` wipes both encrypted fields.

**7. How do you protect the Google OAuth 2.0 callback from Cross-Site Request Forgery (CSRF)?**
When generating the consent URL, `create_oauth_state_token` creates a short-lived (15-minute), HMAC-signed JWT `state` parameter containing `purpose` (`google_login` or `gmail_connect`) and `uid` (for linking Gmail). During the callback, `verify_oauth_state_token` validates the signature, expiration, and expected purpose before exchanging the authorization `code`.

**8. Why did you use `bcrypt` directly instead of plain SHA-256 for user passwords?**
SHA-256 is fast and vulnerable to GPU brute-forcing. `bcrypt` is an adaptive key-derivation function with built-in per-password random salting and configurable work factors, making offline credential cracking computationally expensive.

**9. How does SmartMail AI guarantee that AI or automation rules never send emails without user permission?**
Automation rules (`generate_draft_reply`) and `POST /api/v1/ai/reply/{id}` only create rows in `ai_generated_drafts` with `status="draft"`. The send endpoint `POST /api/v1/ai/drafts/{id}/send` enforces a schema flag `confirmed: bool` and returns `400 Bad Request` unless `confirmed=True`. In the React UI, users must click **Preview Before Sending** before the **Confirm & Send Reply** button appears.

**10. What minimum Gmail OAuth scopes did you request and why?**
- `gmail.readonly`: read message metadata and threads on demand.
- `gmail.labels`: inspect/apply organizational labels.
- `gmail.send`: send user-confirmed replies only.
- `userinfo.email`: identify the connected Gmail address.
We avoid broad scopes like `https://mail.google.com/` (full mail deletion/admin access).

**11. How do you prevent Cross-Tenant Data Access (IDOR) across users?**
Every route uses `current_user: User = Depends(get_current_user)` extracted from the validated JWT `sub` claim, and every database query scopes by `Model.user_id == current_user.id`. Accessing another user's email ID, draft ID, or rule ID returns `404 Not Found`.

---

### Backend, Database & Automation Engine

**12. How does automatic OAuth access-token refresh work when a Gmail token expires?**
`_ensure_valid_access_token` checks `account.token_expiry` (with a 2-minute safety buffer). If expired, it decrypts `encrypted_refresh_token`, posts a `grant_type=refresh_token` request to `https://oauth2.googleapis.com/token`, re-encrypts the new `access_token`, updates `token_expiry`, and persists it transparently.

**13. How does the Automation Rules Engine work and stay transparent?**
Rules are stored in `automation_rules` with `condition_type`, `condition_value`, `action_type`, `action_value`, and `priority`. `evaluate_rules_for_user` sorts active rules by ascending `priority`, evaluates conditions deterministically (`sender_contains`, `subject_contains`, `category_equals`, `keyword_match`), applies non-destructive actions (`apply_label`, `assign_category`, `flag_urgent`, `generate_draft_reply`), increments `executions_count`, and logs each trigger in `activity_logs`.

**14. Why use Alembic migrations alongside SQLAlchemy ORM models?**
`Base.metadata.create_all()` only creates missing tables and cannot safely alter existing production tables (e.g., adding columns, indexes, or constraints). Alembic tracks versioned schema migrations (`alembic/versions/`) so PostgreSQL schema changes can be applied and rolled back reproducibly across staging and production.

**15. How did you handle SQLite vs. PostgreSQL compatibility in SQLAlchemy?**
`core/database.py` inspects `DATABASE_URL`: it passes `check_same_thread=False` only for SQLite, enables `pool_pre_ping=True` for connection resilience in PostgreSQL, and avoids dialect-locked types by using SQLAlchemy's portable `JSON` and timezone-aware `DateTime(timezone=True)` types.

**16. Why do `apply_label` and `notification_preferences` replace list/dict values rather than mutating them in place?**
SQLAlchemy tracks column dirtiness by object identity on standard `JSON` columns. Assigning a new list copy (`email.labels = current_labels + [label]`) guarantees SQLAlchemy detects the mutation and issues an `UPDATE` statement on `commit()`.

---

### Frontend, State Management & DevOps

**17. How does the frontend manage authentication and handle expired JWTs?**
`AuthContext` stores the JWT in `localStorage` and validates it against `GET /api/v1/auth/me` on startup. `lib/api.ts` injects `Authorization: Bearer <token>` on every request; if the backend responds with `401 Unauthorized`, `apiRequest` clears the stored token and throws a normalized `ApiError` surfaced via `ToastContext`.

**18. What bug did you catch in `InboxPage.tsx` during Phase 9 integration testing, and how did you fix it?**
Putting `selectedId` in `loadEmails`'s `useCallback` dependency array caused `loadEmails` to re-run and re-fetch the entire inbox list every time a user clicked a different email. Switching to a functional state update (`setSelectedId(prev => ...)`) removed `selectedId` from the dependency array, eliminating redundant network calls.

**19. How does Light and Dark mode switching work without a flash of wrong theme or broken chart styles?**
Tailwind CSS is configured with `darkMode: 'class'`. `ThemeContext` toggles the `dark` class on `document.documentElement` and persists the preference in `localStorage`. Category badges use explicit light/dark ring and background classes (`dark:text-...`), and Recharts components use neutral slate axis/tooltip styles legible on both backgrounds.

**20. How is the multi-container Docker deployment structured?**
`docker-compose.yml` defines three services:
- `db` (`postgres:16-alpine`) with a `pg_isready` healthcheck and named persistent volume `postgres_data`.
- `backend` (Python 3.12 container) that waits for `db` to be healthy, runs `alembic upgrade head`, and starts Uvicorn on port `8000`.
- `frontend` (multi-stage Node 20 build -> `nginx:1.27-alpine`) serving the static SPA and reverse-proxying `/api/` requests to `http://backend:8000/api/` to avoid CORS issues in production.

**21. How do you test external integrations like Google OAuth, Gmail API, and LLMs deterministically in CI?**
In `backend/tests/`, unit and integration tests use an isolated in-memory SQLite database (`StaticPool`), FastAPI dependency overrides (`get_db`), and `unittest.mock.patch` to mock `httpx.Client` (for OAuth token exchange and Gmail REST API payloads) and `_call_llm` (for Gemini/Claude JSON responses), while also verifying the end-to-end demo mode without external network calls.

**22. If SmartMail AI needed to scale to 100,000 active mailboxes, what architectural upgrades would you make next?**
1. Offload email syncing, AI classification, and rule evaluation from synchronous HTTP requests into an asynchronous task queue (e.g., Celery + Redis or ARQ) triggered by **Gmail Push Notifications (Google Cloud Pub/Sub `users.watch`)** instead of manual polling.
2. Add Redis caching for analytics aggregations and short-lived encrypted thread caching.
3. Introduce rate-limiting and per-tenant LLM token quotas with circuit breakers.
