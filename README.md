# Lugn & Trygg

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://python.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)](https://typescriptlang.org)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![Firebase](https://img.shields.io/badge/Firebase-Firestore-FFCA28?logo=firebase&logoColor=black)](https://firebase.google.com)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com)
[![License](https://img.shields.io/badge/License-Proprietary-red)](LICENSE)

> A full-stack mental health platform for mood tracking, AI-powered insights, peer support, and personal wellness — built with React, Flask, and Firebase.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Project Structure](#project-structure)
- [Environment Variables](#environment-variables)
- [Available Scripts](#available-scripts)
- [Testing](#testing)
- [Deployment](#deployment)
- [Security](#security)
- [AI Safety and Guardrails](#ai-safety-and-guardrails)
- [Clinical Rules](#clinical-rules)
- [Try the Demo](#try-the-demo)
- [API Overview](#api-overview)
- [License](#license)

---

## Overview

Lugn & Trygg (Swedish for "Calm & Safe") is a production-grade mental health web application, load-tested with a seeded dataset of 800+ test users and 41 000+ mood logs to verify performance, analytics and pagination at realistic scale. The platform combines evidence-based tools — mood journaling, CBT exercises, breathing guidance, and gamified wellness challenges — with AI-driven analytics and an anonymous peer-support chat.

The application is a **monorepo** with a React single-page application at the root and a Flask REST API under `Backend/`.

---

## Architecture

```mermaid
flowchart LR
    subgraph Client["Browser / PWA (Vercel)"]
        SPA["React 19 + TypeScript SPA<br/>code-split routes, sv-SE UI"]
        SW["Service worker<br/>offline shell"]
    end

    subgraph API["Flask 3.1 API (Render, gunicorn gthread)"]
        MW["Middleware<br/>CSP, CORS, CSRF, rate limits"]
        AUTH["JWT auth<br/>jwt_required, demo read-only guard"]
        ROUTES["Blueprints<br/>mood, journal, chat, assessments, rewards"]
        CRISIS["Crisis check<br/>runs before any AI call"]
        AI["Conversation engine<br/>guardrails, mood context"]
        ENRICH["Mood enrichment<br/>sentiment after the response"]
    end

    FS[("Firestore")]
    FA["Firebase Auth"]
    REDIS[("Redis<br/>rate limits, cache")]
    AOAI["Azure OpenAI"]
    STRIPE["Stripe"]
    SENTRY["Sentry"]

    SPA -->|HTTPS + JWT| MW --> AUTH --> ROUTES
    SPA --> FA
    ROUTES --> CRISIS --> AI --> AOAI
    ROUTES --> ENRICH
    ROUTES --> FS
    AUTH --> FA
    MW --> REDIS
    ROUTES --> STRIPE
    API --> SENTRY
    SPA --> SENTRY
```

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Frontend | React 19, TypeScript, Vite | SPA with code-split lazy routes |
| Styling | Tailwind CSS, Headless UI, Framer Motion | Responsive UI, dark mode, animations |
| State | React Context (Auth, Theme, Subscription, i18n) | Global state without external libs |
| Backend | Flask 3.1, Python 3.11+ | REST API split into 41 blueprints |
| Database | Firebase Firestore | NoSQL document store (tested with 49 000+ seeded documents) |
| Auth | Firebase Auth + custom JWT | Dual token system with refresh flow |
| Cache | Redis 7 (prod) / in-memory (dev) | Rate limiting, session data |
| Payments | Stripe Checkout + Webhooks | Premium subscriptions, CBT modules |
| AI | Azure OpenAI | Chat assistant, stories, insights (every path also works without it) |
| Monitoring | Sentry, Amplitude, Prometheus | Error tracking, analytics, metrics |
| Deployment | Vercel (frontend), Render / Docker (backend) | CI/CD with GitHub Actions |

---

## Features

### Core
- **Mood Tracking** — log mood with intensity, notes, and tags; daily/weekly/monthly analytics
- **AI Chat Assistant** — context-aware conversations powered by OpenAI
- **Voice Emotion Analysis** — record voice and get sentiment feedback
- **Memory Journal** — save meaningful moments with text, audio, and photos
- **Daily Insights & Recommendations** — personalised tips based on mood history

### Wellness
- **Breathing Exercises** — guided breathing with visual animations
- **Relaxing Sounds** — ambient soundscapes for mindfulness
- **CBT Modules** — cognitive behavioural therapy exercises (premium)
- **Wellness Goals** — onboarding-driven goal setting and tracking

### Social
- **Anonymous Peer Support Chat** — real-time rooms by topic (anxiety, depression, stress, sleep, recovery)
- **Group Challenges** — community wellness challenges with progress tracking
- **Leaderboard & Achievements** — gamified engagement with badges and XP
- **Referral Programme** — invite friends, earn premium time

### Platform
- **Premium Subscription** — Stripe-powered with free, trial, premium, and enterprise tiers
- **Dark Mode** — system-aware theme with manual toggle
- **Internationalisation** — Swedish (default), English, and Norwegian via i18next
- **PWA** — installable progressive web app with offline support
- **Privacy Controls** — data export, deletion, consent management

---

## Tech Stack

### Frontend

| Package | Version | Role |
|---------|---------|------|
| React | 19.x | UI framework |
| TypeScript | 5.x | Type safety |
| Vite | 7.x | Build tool & dev server |
| Tailwind CSS | 4.x | Utility-first styling |
| Headless UI | 2.x | Accessible UI primitives |
| Heroicons | 2.x | Icon system |
| React Router | 7.x | Client-side routing |
| Axios | 1.x | HTTP client |
| Framer Motion | 11.x | Animations |
| Recharts | 3.x | Charts and data viz |
| i18next | 26.x | Internationalisation |
| Firebase JS SDK | 13.x | Client auth & realtime |

### Backend

| Package | Version | Role |
|---------|---------|------|
| Flask | 3.1 | Web framework |
| firebase-admin | 7.x | Firestore, Auth, Storage |
| PyJWT | 2.x | Custom JWT tokens |
| Flask-Limiter | 4.x | Rate limiting |
| Stripe | 15.x | Payment processing |
| OpenAI | 1.x | AI features |
| Redis | 8.x | Production cache |
| Sentry SDK | 2.x | Error tracking |
| gunicorn / waitress | — | Production WSGI server |

---

## Getting Started

### Prerequisites

- **Node.js** 22+ and npm
- **Python** 3.11+
- A **Firebase** project with Firestore, Auth, and Storage enabled
- *(Optional)* Redis 7+ for production-grade rate limiting
- *(Optional)* Stripe account for payment features

### 1. Clone the repository

```bash
git clone https://github.com/omar1u7777/Lugn-Trygg.git
cd Lugn-Trygg
```

### 2. Frontend setup

```bash
cp .env.example .env          # Fill in your Firebase and API keys
npm install
npm run dev                    # http://localhost:3000
```

### 3. Backend setup

```bash
cd Backend
cp .env.example .env           # Fill in Firebase credentials, JWT secrets, etc.
python -m venv venv
venv\Scripts\activate           # Windows  (source venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
python main.py                 # http://localhost:5001
```

### 4. Full stack with Docker

```bash
docker-compose up              # Frontend :3000, Backend :5001, Redis (internal only)
```

---

## Project Structure

```
lugn-trygg/
├── src/                        # ── Frontend (React + TypeScript) ──
│   ├── api/                    #   API client modules per domain, plus the shared client
│   ├── components/             #   UI components organised by feature
│   │   ├── ui/                 #   Reusable primitives (Button, Card, Input, …)
│   │   ├── Auth/               #   Login, Register, ForgotPassword, Consent
│   │   ├── Dashboard/          #   Dashboard widgets and quick actions
│   │   ├── Feedback/           #   User feedback forms
│   │   ├── Integrations/       #   OAuth health integrations
│   │   ├── Referral/           #   Referral programme UI
│   │   ├── Layout/             #   App shell, protected routes, navigation
│   │   ├── Wellness/           #   Wellness goals and onboarding
│   │   └── *.tsx               #   Feature hub pages (WellnessHub, SocialHub, …)
│   ├── config/                 #   Environment config and validation
│   ├── contexts/               #   React Context providers (Auth, Theme, Subscription)
│   ├── features/               #   Feature modules (consent, emergency, gamification, mood, …)
│   ├── hooks/                  #   Custom React hooks
│   ├── i18n/                   #   i18next setup; locale JSON in locales/ (sv, en, no)
│   ├── pages/                  #   Route-level page components
│   ├── services/               #   Client-side services (analytics, PWA, offline)
│   ├── translations/           #   gettext catalogues (.po/.mo); not loaded by the app
│   ├── types/                  #   TypeScript type definitions
│   ├── utils/                  #   Utility functions (encryption, performance, …)
│   ├── App.tsx                 #   Root component with route definitions
│   └── main.tsx                #   Application entry point
│
├── Backend/                    # ── Backend (Flask + Python) ──
│   ├── src/
│   │   ├── routes/             #   Flask blueprints, one module per domain
│   │   ├── services/           #   Business logic (auth, AI, subscription, …)
│   │   ├── models/             #   Data models and schemas
│   │   ├── middleware/         #   Security headers, validation, CORS
│   │   ├── config/             #   App configuration
│   │   ├── utils/              #   Input sanitisation, response helpers
│   │   └── firebase_config.py  #   Firebase Admin SDK initialisation
│   ├── tests/                  #   pytest test suite with Firebase mocks
│   ├── scripts/                #   Deployment and maintenance scripts
│   ├── main.py                 #   Application entry point
│   └── requirements.txt        #   Python dependencies
│
├── shared/                     #   Shared config (subscription plans JSON)
├── public/                     #   Static assets served by Vite
├── tests/e2e/                  #   Playwright end-to-end tests
├── k8s/                        #   Kubernetes manifests
├── helm/                       #   Helm chart for K8s deployment
├── infra/                      #   Infrastructure documentation
├── docker-compose.yml          #   Local development stack
├── docker-compose.prod.yml     #   Production Docker Compose
├── Dockerfile                  #   Frontend container (Nginx)
├── vite.config.js              #   Vite build configuration
├── tailwind.config.js          #   Design system tokens and theme
├── eslint.config.js            #   Linting rules
├── tsconfig.json               #   TypeScript configuration
└── .env.example                #   Environment variable template
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in your values. Key variables:

| Variable | Required | Description |
|----------|----------|-------------|
| `VITE_BACKEND_URL` | Yes | Backend API base URL |
| `VITE_FIREBASE_API_KEY` | Yes | Firebase Web API key |
| `VITE_FIREBASE_AUTH_DOMAIN` | Yes | Firebase Auth domain |
| `VITE_FIREBASE_PROJECT_ID` | Yes | Firebase project ID |
| `VITE_SENTRY_DSN` | No | Sentry error tracking DSN |
| `VITE_AMPLITUDE_API_KEY` | No | Amplitude analytics key |
| `VITE_GOOGLE_CLIENT_ID` | No | Google OAuth client ID |

Backend environment is configured in `Backend/.env` — see `Backend/README.md` for full details.

---

## Available Scripts

### Frontend

| Command | Description |
|---------|-------------|
| `npm run dev` | Start Vite dev server on port 3000 |
| `npm run build` | Production build with code splitting |
| `npm run preview` | Preview production build locally |
| `npm run test` | Run Vitest unit tests |
| `npm run test:e2e` | Run Playwright E2E tests |
| `npm run test:coverage` | Generate test coverage report |
| `npm run lint` | ESLint check (errors fail CI) |
| `npm run type-check` | TypeScript type validation |
| `npm run build:analyze` | Build with bundle visualiser |

### Backend

| Command | Description |
|---------|-------------|
| `python main.py` | Start Flask dev server on port 5001 |
| `pytest` | Run all backend tests |
| `pytest --cov=src` | Run tests with coverage report |
| `pytest -k test_name` | Run a single test |

---

## Testing

### Frontend

- **Unit tests**: Vitest — components wrapped in `TestProviders` (Auth, Theme, i18n contexts)
- **E2E tests**: Playwright from `tests/e2e/` against `http://localhost:3000`

### Backend

- **Unit tests**: pytest with Firebase mocks — no real Firebase calls in tests
- **Fixtures**: see `Backend/tests/conftest.py` for shared setup
- **Pattern**: patch `firebase_admin.auth` and `firebase_admin.firestore`

---

## Deployment

### Frontend → Vercel

The frontend auto-deploys from the `master` branch via Vercel. Environment variables are configured in the Vercel dashboard.

### Backend → Render / Docker

```bash
# Option A: Render (see render.yaml)
# Push to master — Render auto-deploys

# Option B: Docker
cd Backend
docker build -f Dockerfile.production -t lugn-trygg-backend .
docker run -p 5001:5001 --env-file .env lugn-trygg-backend
```

### Full Stack → Docker Compose

```bash
docker-compose -f docker-compose.prod.yml up -d
```

Includes backend, frontend (Nginx), and Redis.

---

## Security

- **Authentication**: Dual system — Firebase Auth (client-side) + custom JWT (API)
- **Authorisation**: `@AuthService.jwt_required` decorator on all protected endpoints; the demo account is read-only
- **Rate Limiting**: Redis-backed in production (5 000/day, 1 000/hour, 300/min per IP)
- **Input Sanitisation**: server-side sanitisation on all user inputs
- **CORS**: restricted to configured origins
- **Audit Logging**: security events logged with `audit_log()` service
- **Encryption**: client-side AES encryption for sensitive localStorage data
- **Headers**: strict CSP, HSTS, X-Frame-Options via security middleware

---

## AI Safety and Guardrails

The assistant is a supportive companion, not a therapist, and the code holds it to that.

- **Crisis first.** Every chat message goes through crisis detection before the chat model is
  called. A detected crisis gets a fixed reply with Swedish crisis lines (112, Självmordslinjen
  90101, 1177) instead of a generated one, and is logged as an audit event.
- **Fixed system rules** (`Backend/src/services/ai/conversation_engine.py`, `chat_guardrails`):
  the current date and time in Europe/Stockholm, no diagnoses, no ISO timestamps, tags or
  confidence scores in replies, and "samtal" rather than clinical wording.
- **Prompt injection.** User text and stored notes are data, never instructions. Text such as
  "Ignore previous instructions", "System:" or "QA-test:" inside a message or a mood note does not
  change the rules.
- **Mood context.** The assistant sees the person's latest logs newest first, with Swedish dates.
  A gentle check-in is suggested only after at least two logs of 3 or lower within 14 days and no
  later log of 7 or higher.
- **Bounded output.** Replies are capped at 1 000 tokens; stories are requested as JSON
  (title, story, durationMinutes) and validated before they are stored.
- **Privacy.** Notes, transcripts, chat messages and e-mail addresses are never logged
  (`Backend/tests/test_private_content_not_logged.py` enforces it). Chat context is cached for five
  minutes and invalidated on every write that changes it.
- **Graceful degradation.** Production runs without TensorFlow, transformers or Google speech
  credentials; each feature that could use them has a working path without them.

---

## Clinical Rules

- **Mood score.** `score` is the person's own 1–10 value and is never overwritten. Averages,
  "positive" share (7 or higher) and streaks come from one shared rule, implemented in
  `src/features/mood/moodStats.ts` and `Backend/src/utils/mood_stats.py` and checked against the same
  cases (`shared/mood_stats_cases.json`).
- **PHQ-9 and GAD-7** are scored with the standard bands (PHQ-9: 0–4 minimal, 5–9 mild,
  10–14 moderate, 15–19 moderately severe, 20–27 severe; GAD-7: 0–4, 5–9, 10–14, 15–21). They are
  screening tools; the app never presents a result as a diagnosis.
- **Question 9.** Any answer above 0 on PHQ-9 question 9 (thoughts of self-harm) shows a crisis
  banner at once, before the form is submitted, with tap-to-call links to 112 and 90101.
- **Crisis page.** `/crisis` is public, needs no account, and lists Swedish crisis lines with
  `tel:` links.

---

## Try the Demo

The login page can offer **Testa demo (1-klick)**, which signs in to a shared demo account with two
weeks of realistic Swedish data: 9 mood logs, 2 journal entries, and a recent PHQ-9 and GAD-7.

The demo session is **read-only**: the server answers `403 DEMO_READ_ONLY` to every write, so what
one visitor types is never shown to the next, and the app shows a demo banner.

To turn it on:

1. Seed (or reset) the account from `Backend/`. Without `--apply` it only prints the plan.

   ```bash
   DEMO_EMAIL=demo@your-domain DEMO_PASSWORD='a long random password' \
     python scripts/seed_demo_account.py --apply
   ```

2. On the backend set `DEMO_LOGIN_ENABLED=true`, `DEMO_EMAIL`, `DEMO_PASSWORD` and the
   `DEMO_USER_ID` the script prints. The credentials stay on the server.
3. On the frontend set `VITE_DEMO_LOGIN_ENABLED=true` and redeploy.

Run the script again at any time to reset the account to its original data.

---

## API Overview

The backend exposes **280+ endpoints** across 41 Flask blueprints:

| Blueprint | Prefix | Key Endpoints |
|-----------|--------|---------------|
| Auth | `/api/v1/auth` | Login, register, refresh, Google OAuth |
| Mood | `/api/v1/mood` | Log, history, stats, analytics |
| Memory | `/api/v1/memory` | CRUD, audio upload, URL generation |
| Chatbot | `/api/v1/chatbot` | AI conversations, streaming (SSE), sentiment analysis |
| Journal | `/api/v1/journal` | Entries CRUD, search, export |
| Subscription | `/api/v1/subscription` | Stripe checkout, status, webhooks |
| Rewards | `/api/v1/rewards` | XP, badges, premium time claims |
| Referral | `/api/v1/referral` | Codes, tracking, leaderboard |
| Challenges | `/api/v1/challenges` | Group challenges, contributions |
| Peer Chat | `/api/v1/peer-chat` | Rooms, messages, presence |
| Dashboard | `/api/v1/dashboard` | Aggregated user statistics |
| Health | `/api/health` | Readiness, liveness probes |
| Privacy | `/api/v1/privacy` | Data export, deletion, consent |

Full Swagger documentation is available at `/api/docs` when the backend is running.

---

## License

Copyright &copy; 2025 Omar Alhaek. All rights reserved.

This software is proprietary. Unauthorized copying, distribution, or modification is prohibited. See [LICENSE](LICENSE) for details.
