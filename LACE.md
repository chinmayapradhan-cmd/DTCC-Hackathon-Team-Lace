# LACE: Learning, Adaptive Compliance Engine

## Overview
Regulatory Compliance & Governance platform. Automated KYC verification, AML monitoring, case management, regulatory intelligence, and an AI-powered Investigator Copilot.

## Architecture
- **Monorepo**: `/frontend` (Next.js 15 + React 19 + TypeScript + Tailwind CSS 4) and `/backend` (FastAPI + SQLAlchemy + SQLite)
- **Dev**: Frontend port 5000, Backend port 8000
- **Prod**: Frontend port 8000, Backend port 3001
- Frontend proxies `/api/*` to backend via Next.js rewrites (`next.config.ts`)
- SQLite database at `backend/lace.db` with WAL journal mode and connection pooling
- FastAPI lifespan handler for clean startup/shutdown with engine disposal

## Project Structure
```
/frontend
  /src/app              : Next.js App Router (page.tsx, layout.tsx, globals.css)
  /src/components/ui    : Design system (Badge, Button, Card, DiffViewer, MetricTile, Modal, Table, Tabs, Timeline)
/backend
  main.py               : FastAPI entry point with lifespan handler
  /app/database.py      : DB engine with pooling, WAL mode, get_db() with rollback
  /app/models.py        : 14 SQLAlchemy models
  /app/seed.py          : Demo seed data (12 US customers, transactions, rules, alerts, cases, notifications)
  /app/routes/          : API routes (aml, approvals, cases, copilot, customers, health, kpis, notifications, reg)
  /app/services/        : Business logic (aml, case, copilot, impact, kpi, kyc, reg)
  /app/event_schemas.py : Event type registry
/shared/schemas         : 16 JSON event schemas
/scripts                : dev.sh, seed_demo.sh
```

## Database (14 tables)
Customer, Document, UBORelation, Watchlist, Transaction, Rule, Alert, Case, CaseEvent, RegSource, RegUpdate, Approval, AuditLog, Notification

### DB Optimizations
- Connection pooling: pool_size=5, max_overflow=10, pool_recycle=3600, pool_pre_ping=True
- WAL journal mode for concurrent reads
- get_db() auto-rollback on exception
- Engine disposed on shutdown via lifespan handler

## UI: Persona-Based Views
1. **KYC Operations Analyst**: Customer table, document upload, risk scoring, UBO, screening, continuous refresh, KPIs
2. **AML Investigator**: Transaction monitoring, alert streaming, triage engine, case investigation, Copilot, evidence export, KPIs
3. **Compliance Officer**: Governance dashboard, BPM/DMN/CMMN controls, rule changes with DiffViewer, approve/reject, KPIs
4. **Regulatory Intelligence Analyst**: Source monitoring, change detection (SHA-256), snapshot upload, tagged updates
5. **Site Reliability Engineer**: System health, platform metrics, operational KPIs, recent activity

### Header
- Shield logo with checkmark + "LACE" text (teal→blue gradient), vertical divider
- "Learning, Adaptive Compliance Engine" (gradient) with "Powered by Open Ecosystem | FINOS & FLUXNOVA" (gray) below
- Notification bell with pending count badge (auto-polls every 30s)
- "Questions & Feedback" button with popup (message box → thank you confirmation)

### Design System
- Fluxnova style: teal (#0D9488) accent, white/light gray (#F7F8FA) backgrounds, flat cards, subtle shadows
- Ubuntu font globally, light mode only
- Animated tab underline indicator with keyboard navigation (ArrowLeft/Right)
- Loading skeletons, error states with retry, empty states across all tabs
- Accessible: focus-visible rings, ARIA roles/labels, keyboard navigable tables

### Notification Inbox
- Bell icon in header with pending count badge
- Dropdown panel: category/priority badges, expand to read, accept/reject
- Auto-polls every 30 seconds

## KYC Risk Scoring
- Deterministic: base 20, +15 missing docs, +20 high-risk country, +5 UBO >=25%, +30 screening hit, +10/open AML alert, +5/high-value txn (>=50K, max 20)
- Score >=60 → NEEDS_REVIEW
- Required doc types: business_registration, ownership, id_proof
- Clicking "Select" fetches stored state only (GET /api/customers/{id}/kyc/status); only "Run KYC" triggers recalculation

## AI Copilot
- Uses Google Gemini (`gemini-2.5-flash`) when `GEMINI_API_KEY` is set
- Falls back to deterministic template answers when key is unavailable
- 30-second timeout on Gemini API calls with graceful fallback
- Citations-only policy: responses must reference case artifacts

## Backend Hardening
- Structured logging (Python logging module) across all routes and services
- try/except with proper HTTP status codes (400/404/500) on all route handlers
- Pydantic field validators for request body validation
- db.rollback() in all exception handlers for write operations
- Gemini API: 30s timeout, TimeoutError handling with template fallback
- Regulatory HTTP calls: 15s timeout, specific error handling for timeout/connect/generic

## Build & Deploy
- Dev: `cd frontend && npm run dev` / `cd backend && python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload`
- Prod build: `cd frontend && BACKEND_PORT=3001 npm install && BACKEND_PORT=3001 npm run build`
- Startup: backend seeds DB automatically if `lace.db` is missing

## Key Decisions
- Inline row expansion for table details (not bottom panel)
- CORS enabled for all origins
- Event-driven continuous KYC refresh (WATCHLIST_UPDATED, DOC_EXPIRY_SOON, ADVERSE_MEDIA_HIT, AML_ALERT_RAISED)
- Auto-case opening when refresh crosses NEEDS_REVIEW threshold
- Hydration warning in dev mode is from browser extensions; does not affect production builds
