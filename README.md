![badge-labs](https://user-images.githubusercontent.com/327285/230928932-7c75f8ed-e57b-41db-9fb7-a292a13a1e58.svg)

# Innovate.DTCC: Industry-Powered AI Hackathon Supported by FINOS

## Team Name: Team LACE

## Team Information: Kumar Chinnakali; Chinmaya Pradhan; Saloni; Gayatri Gopal Patil; Shimpi Rawat

## Project Category: Regulatory compliance and governance

## Project Name: LACE: Learning, Adaptive Compliance Engine

## Project Link: https://compliance-core.replit.app

## Project Password: Capgemini@123

# LACE: Learning, Adaptive Compliance Engine

A regulatory compliance platform for automated KYC verification, AML monitoring, case management, regulatory intelligence, and AI-powered investigation assistance.

![Stack](https://img.shields.io/badge/Next.js_15-black?logo=next.js) ![Stack](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![Stack](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white) ![Stack](https://img.shields.io/badge/Tailwind_CSS_4-06B6D4?logo=tailwindcss&logoColor=white) ![Stack](https://img.shields.io/badge/Google_Gemini-4285F4?logo=google&logoColor=white)

---

## Overview

LACE provides a unified compliance workspace organized into five persona-based dashboards, each tailored to a specific compliance role. The system features deterministic risk scoring, real-time AML alert streaming, regulatory change detection, and an AI-powered Investigator Copilot backed by Google Gemini.

Powered by Open Ecosystem | FINOS & FLUXNOVA

## Key Features

- **KYC Verification**: Customer onboarding, document upload with extraction, deterministic risk scoring, UBO analysis, watchlist screening, and continuous event-driven refresh
- **AML Monitoring**: Transaction streaming simulator, rules-based alert engine (structuring, rapid-in-out), deduplication, clustering, suppression, and triage
- **Case Management**: Alert-to-case lifecycle with timeline visualization, investigator actions, evidence packet export, and audit logging
- **Regulatory Intelligence**: Monitor regulatory sources for changes via SHA-256 content hashing, tag classification (KYC/AML/SANCTIONS/REPORTING/GOVERNANCE), and impact analysis
- **AI Investigator Copilot**: Context-aware assistant powered by Google Gemini with citation-only responses grounded in case artifacts
- **Notification Inbox**: Real-time compliance alerts with category/priority classification, accept/reject workflow
- **Questions & Feedback**: Built-in feedback popup for users to submit questions and feedback directly from the header

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend                             │
│          Next.js 15 · React 19 · TypeScript                 │
│          Tailwind CSS 4 · Port 5000 (dev) / 8000 (prod)     │
│                                                             │
│   ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│   │   KYC    │ │   AML    │ │Compliance│ │  Reg     │       │
│   │ Analyst  │ │Investig. │ │ Officer  │ │  Intel   │ ...   │
│   └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
│                       /api/* proxy                          │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                        Backend                              │
│            FastAPI · SQLAlchemy · Port 8000 (dev) / 3001    │
│                                           (prod)            │
│   Routes:  aml · cases · copilot · customers · health       │
│            kpis · notifications · reg · approvals           │
│                                                             │
│   Services: kyc · aml · case · copilot · reg · kpi · impact │
│                                                             │
│   Database: SQLite (WAL mode) · QueuePool · 14 tables       │
└─────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
/frontend   : Next.js (TypeScript) + TailwindCSS
/backend    : FastAPI (Python) + SQLAlchemy + SQLite
/shared     : JSON schemas for events and artifacts
/scripts    : Development and demo scripts
```

## Quick Start

### 1. Start the Backend

```bash
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Seed Demo Data

```bash
cd backend
python -c "from app.seed import seed_database; seed_database()"
```

### 3. Start the Frontend

```bash
cd frontend
npm run dev
```

The frontend runs on **port 5000** and proxies API calls to the backend on **port 8000**.

### Or Run Both Together

```bash
bash scripts/dev.sh
```

## Demo Flow

1. Open the frontend at the provided URL
2. The dashboard shows system health status (backend connected)
3. Navigate through tabs: KYC, AML Monitor, Cases, Regulatory Listening, KPIs
4. All demo data is pre-seeded with 8 customers, 20+ transactions, sanctions entries, and AML alerts

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | System health check |

| Dashboard | Role | Key Features |
|-----------|------|--------------|
| **KYC Operations Analyst** | KYC Analyst | Customer table, document upload, risk scoring, UBO analysis, watchlist screening, continuous refresh, KPIs (STP rate, turnaround, extraction completeness) |
| **AML Investigator** | AML Analyst | Transaction streaming, alert monitoring, triage engine (dedup/cluster/suppress), case investigation, Copilot, evidence export, KPIs (MTTT, MTTR, escalation rate) |
| **Compliance Officer** | Compliance Lead | Governance dashboard, BPM/DMN/CMMN control transparency, rule change proposals with DiffViewer, approve/reject workflow, audit completeness |
| **Regulatory Intelligence Analyst** | Reg Intel | Source monitoring, automated change detection (SHA-256), snapshot upload, tagged updates (KYC/AML/SANCTIONS/REPORTING/GOVERNANCE) |
| **Site Reliability Engineer** | SRE | System health status, platform metrics (uptime, response time, throughput), operational KPIs, recent activity timeline |

---

## API Reference

### Core Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | System health check |
| `GET` | `/api/customers` | List all customers |
| `POST` | `/api/customers` | Create a new customer |
| `GET` | `/api/customers/{id}` | Get customer details |
| `GET` | `/api/customers/{id}/kyc/status` | Get stored KYC status (read-only) |
| `POST` | `/api/customers/{id}/kyc/run` | Run KYC verification |
| `POST` | `/api/customers/{id}/documents` | Upload customer document |
| `POST` | `/api/kyc/trigger-refresh` | Trigger continuous KYC refresh |

### AML & Cases

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/aml/alerts` | List AML alerts |
| `POST` | `/api/aml/stream` | Start transaction streaming |
| `POST` | `/api/aml/triage/run` | Run alert triage engine |
| `GET` | `/api/cases` | List investigation cases |
| `GET` | `/api/cases/{id}` | Case detail with timeline |
| `POST` | `/api/cases/{id}/actions` | Perform case action (assign, escalate, close) |
| `GET` | `/api/cases/{id}/export` | Export evidence packet |

### Regulatory & Governance

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/reg/sources` | List monitored regulatory sources |
| `POST` | `/api/reg/listening/run` | Run regulatory change detection |
| `GET` | `/api/reg/updates` | List detected regulatory changes |
| `GET` | `/api/approvals` | List proposed rule changes |
| `POST` | `/api/approvals/{id}/decide` | Approve or reject a change |

### Intelligence & Monitoring

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/copilot/ask` | Ask the Investigator Copilot |
| `GET` | `/api/kpis` | Compute all KPI metrics |
| `GET` | `/api/notifications` | List compliance alerts |
| `GET` | `/api/notifications/count` | Get pending alert count |
| `POST` | `/api/notifications/{id}/decide` | Accept or reject an alert |

---

## KYC Risk Scoring

The risk scoring engine uses a deterministic algorithm:

| Factor | Points | Details |
|--------|--------|---------|
| Base score | 20 | Starting score for all customers |
| Missing documents | +15 | Per missing required document type |
| High-risk country | +20 | Based on country risk classification |
| UBO ownership >= 25% | +5 | Ultimate Beneficial Owner concentration |
| Watchlist screening hit | +30 | Match against OFAC-SDN, FinCEN-314a, OFAC-Consolidated |
| Open AML alert | +10 | Per open AML alert on the customer |
| High-value transaction | +5 | Per transaction >= $50K (max +20) |

**Required document types**: `business_registration`, `ownership`, `id_proof`

**Decision threshold**: Score >= 60 triggers `NEEDS_REVIEW` status.

---

## AI Investigator Copilot

The Copilot provides context-aware investigation assistance grounded in case artifacts.

- **Model**: Google Gemini (`gemini-2.5-flash`)
- **Activation**: Set the `GEMINI_API_KEY` environment variable
- **Fallback**: Deterministic template answers when the API key is not configured
- **Policy**: Citations-only responses, all answers must reference specific case evidence
- **Timeout**: 30-second limit on API calls with automatic fallback

---

## Database

### Schema (14 tables)

`Customer` · `Document` · `UBORelation` · `Watchlist` · `Transaction` · `Rule` · `Alert` · `Case` · `CaseEvent` · `RegSource` · `RegUpdate` · `Approval` · `AuditLog` · `Notification`

### Optimizations

- **Connection pooling**: QueuePool with `pool_size=5`, `max_overflow=10`, `pool_recycle=3600`, `pool_pre_ping=True`
- **WAL journal mode**: Enables concurrent reads for better performance under load
- **Auto-rollback**: `get_db()` dependency automatically rolls back on exception
- **Graceful shutdown**: Engine connections disposed via FastAPI lifespan handler
- **Auto-seed**: Database created and populated automatically on first startup

---

## Backend Hardening

- **Structured logging**: Python logging module across all routes and services
- **Error handling**: try/except with proper HTTP status codes (400/404/500) on all route handlers
- **Request validation**: Pydantic field validators for request body validation
- **Transaction safety**: db.rollback() in all exception handlers for write operations
- **Gemini API**: 30s timeout with TimeoutError handling and template fallback
- **Regulatory HTTP calls**: 15s timeout with specific error handling for timeout/connect/generic

---

## Design System

- **Style**: Clean, minimal design with teal (#0D9488) accent color
- **Typography**: Ubuntu font family (300/400/500/700 weights)
- **Theme**: Light mode only, white/light gray (#F7F8FA) backgrounds
- **Components**: Badge, Button, Card, DiffViewer, MetricTile, Modal, Table, Tabs, Timeline
- **Animations**: Animated tab indicator, fade-in transitions, skeleton loading states
- **Accessibility**: Focus-visible rings, ARIA roles and labels, keyboard navigation (arrow keys for tabs, Enter/Space for table rows)

---

## Seed Data

The demo database includes:

- **12 US customers** with varying risk profiles (Low/Medium/High)
- **51 USD transactions** across multiple accounts
- **8 AML/KYC rules** (structuring detection, rapid-in-out patterns)
- **3 watchlists**: OFAC-SDN, FinCEN-314a, OFAC-Consolidated
- **6 AML alerts** with full evidence chains
- **3 investigation cases** at different lifecycle stages
- **12 US regulatory sources** (SEC, FinCEN, FDIC, OCC, CFPB, etc.)
- **5 compliance notifications** (FinCEN rule changes, SAR reminders, OFAC updates)

---

## Tech Stack

- **Frontend**: Next.js 15, TypeScript, TailwindCSS 4
- **Backend**: FastAPI, SQLAlchemy, SQLite
- **Font**: Ubuntu (Google Fonts)
- **Theme**: Light mode only, formal modern style

## Using DCO to sign your commits

**All commits** must be signed with a DCO signature to avoid being flagged by the DCO Bot. This means that your commit log message must contain a line that looks like the following one, with your actual name and email address:

```
Signed-off-by: Chinmaya Pradhan <chinmaya.pradhan@capgemini.com>
```

Adding the `-s` flag to your `git commit` will add that line automatically. You can also add it manually as part of your commit log message or add it afterwards with `git commit --amend -s`.

See [CONTRIBUTING.md](./.github/CONTRIBUTING.md) for more information

### Helpful DCO Resources
- [Git Tools - Signing Your Work](https://git-scm.com/book/en/v2/Git-Tools-Signing-Your-Work)
- [Signing commits
](https://docs.github.com/en/github/authenticating-to-github/signing-commits)

## Production Deployment

### Build

### Run

In production, both services run together:
- Backend starts on port 3001 (backgrounded)
- Frontend serves the production build on port 8000
- Frontend proxies `/api/*` requests to the backend on port 3001

The deployment is configured for Lace's autoscale target, handling both processes in a single container.


## License

Copyright 2026 FINOS

Distributed under the [Apache License, Version 2.0](http://www.apache.org/licenses/LICENSE-2.0).

SPDX-License-Identifier: [Apache-2.0](https://spdx.org/licenses/Apache-2.0)
