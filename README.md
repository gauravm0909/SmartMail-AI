# SmartMail AI — Intelligent Email Automation System

SmartMail AI is a full-stack AI-powered email management and automation SaaS platform that connects securely with Gmail to classify messages, summarize threads with extracted deadlines and action items, draft tone-tailored replies with mandatory human confirmation, run configurable automation rules, and visualize inbox analytics.

---

## Core Features

- **Authentication & Security:** Email/password registration and login (`bcrypt` + `PyJWT`), Google OAuth 2.0 Sign-In (CSRF-signed `state`), and Safe Local Demo Login.
- **Gmail API Integration:** Connect Gmail via Google OAuth 2.0 with minimal scopes (`gmail.readonly`, `gmail.labels`, `gmail.send`, `userinfo.email`), Fernet-encrypted OAuth tokens at rest, idempotent metadata syncing, search/filter, on-demand thread viewing (without storing full email bodies unnecessarily), and one-click disconnect.
- **AI Email Classification (Gemini / Claude / Safe Mock):** Automatically categorizes emails into **Important**, **Work**, **Personal**, **Promotions**, **Spam**, **Urgent**, and **General** with confidence scores and color-coded badges.
- **Smart Thread Summarization:** Generates executive summaries and extracts **action items**, **deadlines**, and **important dates**.
- **Human-Confirmed AI Reply Generator:** Drafts editable replies in **Professional**, **Friendly**, or **Formal** tones, enforces a **Preview Before Sending** step, and strictly rejects dispatch unless explicitly confirmed (`confirmed: true`).
- **Configurable Automation Rules:** Priority-ordered rules matching sender, subject, category, or keywords to label, categorize, flag urgent, or prepare draft replies—logged transparently in `activity_logs`.
- **Interactive Analytics Dashboard:** Real-time KPIs, 7-day trend AreaChart, 7-category BarChart (Recharts), and recent audit activity feed.
- **SaaS UI/UX:** Linear/Notion/Stripe-inspired React + TypeScript + Tailwind CSS dashboard with Light & Dark modes, responsive sidebar, loading skeletons, empty states, and toast notifications.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Lucide React, Recharts, React Router v6 |
| **Backend** | Python, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Uvicorn |
| **Database** | PostgreSQL 16 (Production / Docker), SQLite (Zero-setup Local Dev Fallback) |
| **AI Providers** | Google Gemini (`google-genai`), Anthropic Claude (`anthropic`), Safe Local Mock Fallback |
| **Auth & Security** | PyJWT, bcrypt, Cryptography (Fernet AES-128 + HMAC), Google OAuth 2.0 |
| **DevOps & Testing** | Docker, Docker Compose, Nginx, Pytest |

---

## Documentation

- [System Architecture & Database Schema](docs/ARCHITECTURE.md)
- [REST API Reference](docs/API_REFERENCE.md)
- [Resume Bullet Points & 22 Technical Interview Q&As](docs/INTERVIEW_PREP.md)

---

## Quick Start (Local Development — Zero External Credentials Needed)

SmartMail AI includes a built-in **Safe Demo Mode** (`ENABLE_DEMO_MODE=true`) so you can run, test, and demonstrate every feature locally even before configuring Google OAuth or Gemini/Claude API keys.

### 1. Environment Setup

```bash
cp .env.example .env
```

*(Optional)* Edit `.env` to add real `DATABASE_URL` (PostgreSQL), `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`, `GEMINI_API_KEY`, or `ANTHROPIC_API_KEY`, plus a generated `ENCRYPTION_KEY`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Backend API & Swagger Docs will be live at `http://localhost:8000/docs`.

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`, click **Instant Demo Login**, then click **Connect Demo Gmail** on the dashboard to explore the full platform.

---

## Running Tests

### Backend Integration & Unit Tests

```bash
cd backend
.venv\Scripts\pytest.exe tests -v
```

### Frontend Typecheck & Production Build

```bash
cd frontend
npm run typecheck
npm run build
```

---

## Docker & Production Deployment

### Run Full Stack with Docker Compose (PostgreSQL + FastAPI + Nginx React)

1. Copy `.env.example` to `.env` and set strong production secrets for `JWT_SECRET_KEY` and `ENCRYPTION_KEY`.
2. Build and start all services:

```bash
docker compose up --build -d
```

- **Frontend (Nginx + React SPA):** `http://localhost:3000`
- **Backend API (FastAPI + Alembic):** `http://localhost:8000`
- **PostgreSQL 16:** `localhost:5432`

### Cloud Deployment Checklist (Render / Railway / Fly.io + Vercel)

1. Provision a managed **PostgreSQL** database and copy its connection string (`postgresql+psycopg://...`) to `DATABASE_URL`.
2. Deploy `backend/` using `backend/Dockerfile` with `APP_ENV=production`, `DEBUG=false`, `ENABLE_DEMO_MODE=false` (if live-only), `JWT_SECRET_KEY`, `ENCRYPTION_KEY`, `CORS_ORIGINS`, and your Google/AI keys.
3. Configure Google Cloud Console OAuth 2.0 Redirect URIs:
   - Login callback: `https://<your-backend-domain>/api/v1/auth/google/callback`
   - Gmail link callback: `https://<your-backend-domain>/api/v1/gmail/callback`
4. Deploy `frontend/` (Vercel or Netlify) with `VITE_API_BASE_URL=https://<your-backend-domain>/api/v1`.
