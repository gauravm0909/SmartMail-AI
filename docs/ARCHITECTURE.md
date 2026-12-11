# SmartMail AI — System Architecture & Database Design

## 1. Architectural Overview

SmartMail AI follows a **modular, layered 3-tier SaaS architecture** separating presentation, API orchestration, external integrations, and relational persistence:

```mermaid
flowchart TB
    subgraph Client["Frontend (React 18 + TypeScript + Tailwind + Recharts)"]
        UI["Pages: Dashboard, Smart Inbox, Automation Rules, Settings"]
        CTX["Contexts: AuthContext, ThemeContext, ToastContext"]
        APIC["API Client (JWT Bearer + 401 Interceptor)"]
        UI --> CTX --> APIC
    end

    subgraph Server["Backend (FastAPI + Pydantic v2 + SQLAlchemy 2.0)"]
        ROUTES["REST Routes (/api/v1/auth, /gmail, /ai, /rules, /analytics, /settings)"]
        SEC["Security Layer (PyJWT, bcrypt, OAuth CSRF State, Fernet Vault)"]
        GMAIL_SVC["Gmail Adapter (OAuth 2.0 + Gmail REST API / Safe Demo Mode)"]
        AI_SVC["AI Orchestrator (Gemini / Claude / Safe Mock Fallback)"]
        RULES_SVC["Automation Rules Engine (Priority Matcher + Audit Logger)"]
        ANALYTICS_SVC["Analytics Aggregator (KPIs + 7-Day Time Series)"]
        ROUTES --> SEC
        ROUTES --> GMAIL_SVC
        ROUTES --> AI_SVC
        ROUTES --> RULES_SVC
        ROUTES --> ANALYTICS_SVC
    end

    subgraph External["External Services & Persistence"]
        GOOGLE["Google OAuth 2.0 & Gmail REST API"]
        LLM["Google Gemini API / Anthropic Claude API"]
        DB[("PostgreSQL 16 (Prod) / SQLite (Local Dev)")]
    end

    APIC -->|HTTPS / JSON| ROUTES
    GMAIL_SVC -->|Encrypted Tokens| GOOGLE
    AI_SVC -->|Server-Side Keys Only| LLM
    Server --> DB
```

---

## 2. Database Schema (7 Core Tables)

```mermaid
erDiagram
    users ||--o{ connected_gmail_accounts : owns
    users ||--o{ emails_metadata : receives
    users ||--o{ automation_rules : configures
    users ||--o{ ai_generated_drafts : authors
    users ||--o{ activity_logs : generates
    connected_gmail_accounts ||--o{ emails_metadata : syncs
    email_categories ||--o{ emails_metadata : classifies
    emails_metadata ||--o{ ai_generated_drafts : replies_to

    users {
        int id PK
        string email UK
        string full_name
        string hashed_password
        string auth_provider
        string google_sub UK
        string ai_provider_preference
        json notification_preferences
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    connected_gmail_accounts {
        int id PK
        int user_id FK
        string gmail_address
        text encrypted_access_token
        text encrypted_refresh_token
        datetime token_expiry
        json scopes
        boolean is_demo
        boolean is_connected
        datetime last_synced_at
    }

    email_categories {
        int id PK
        string name UK
        string color
        string badge_bg
        string badge_text
        string description
        boolean is_system
    }

    emails_metadata {
        int id PK
        int user_id FK
        int gmail_account_id FK
        string gmail_message_id
        string thread_id
        string sender_name
        string sender_email
        string recipient_email
        string subject
        text snippet
        datetime received_at
        boolean is_read
        boolean is_starred
        int category_id FK
        float classification_confidence
        string classification_reason
        json ai_summary
        json labels
    }

    automation_rules {
        int id PK
        int user_id FK
        string name
        string description
        boolean is_active
        string condition_type
        string condition_value
        string action_type
        string action_value
        int priority
        int executions_count
        datetime last_executed_at
    }

    ai_generated_drafts {
        int id PK
        int user_id FK
        int email_id FK
        string tone
        string subject
        text body
        string ai_provider
        string status
        datetime sent_at
    }

    activity_logs {
        int id PK
        int user_id FK
        string event_type
        string entity_type
        int entity_id
        string description
        json metadata_json
        datetime created_at
    }
```

---

## 3. Security & Privacy Architecture

1. **Zero Frontend Secrets:** Gemini, Claude, Google OAuth client secrets, JWT signing keys, and Fernet encryption keys live exclusively in server-side environment variables.
2. **OAuth Token Encryption at Rest:** Gmail `access_token` and `refresh_token` are encrypted with `cryptography.fernet` (`ENCRYPTION_KEY`) before database storage and decrypted only inside server-side API calls.
3. **CSRF-Protected OAuth State:** Both Google Sign-In (`/auth/google/url`) and Gmail Inbox Linking (`/gmail/connect-url`) generate short-lived signed JWT `state` tokens validated during callback.
4. **Minimal Data Persistence:** `emails_metadata` persists only metadata and snippets (`gmail_message_id`, `thread_id`, `sender`, `subject`, `snippet`). Full email bodies and thread conversations are fetched live on demand from Gmail API (`GET /api/v1/gmail/emails/{id}`).
5. **Human-in-the-Loop Sending Guardrail:** Neither AI reply generation nor automation rules can ever send an email automatically. Drafts persist with `status="draft"`, and `POST /api/v1/ai/drafts/{id}/send` explicitly rejects requests unless `confirmed: true` is submitted after user preview.
6. **Multi-Tenant Isolation:** Every database query filters by `current_user.id` derived from the verified JWT Bearer token.
