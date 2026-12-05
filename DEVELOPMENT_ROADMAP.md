# Development Roadmap — VoxBook AI

**Project:** `05-ai-voice-booking-assistant` (**VoxBook AI**)

---

## Phase 1: Foundation, Database Schema & Seed Ecosystem
- **Objective:** Establish monorepo layout (`backend/`, `frontend/`), async SQLAlchemy dual-mode DB layer (SQLite local / PostgreSQL prod), Alembic migrations, and realistic multi-vertical seed data.
- **Features & Tasks:**
  1. Initialize `backend/` with FastAPI, Pydantic V2, Uvicorn, SQLAlchemy 2.0 (`aiosqlite` + `asyncpg`), Alembic, and `pyproject.toml`.
  2. Implement all 14 ORM models, cross-dialect UUID/DateTime types, and uniqueness/check constraints.
  3. Create `app/core/config.py` and `app/core/security.py` (Argon2/bcrypt + JWT + ephemeral WS ticket store).
  4. Write idempotent `seed.py` populating 3 demo businesses, staff/admin/customer users, services, providers, schedules, prompt versions, and sample sessions/handoffs.
  5. Initialize `frontend/` with Next.js 16 (App Router, TypeScript, Tailwind CSS) and shared typed API client.
- **Dependencies:** Python 3.11, Node 22+.
- **Deliverables:** Runnable FastAPI `/health` + `/docs`, seeded SQLite DB, Next.js shell app.
- **Acceptance Criteria:** `alembic upgrade head` & `seed.py` succeed cleanly on fresh DB; `/api/v1/businesses` returns 3 businesses with services and providers.

---

## Phase 2: Auth, Business Admin APIs & Atomic Slot Availability Engine
- **Objective:** Build deterministic scheduling logic and RBAC-protected configuration CRUD.
- **Features & Tasks:**
  1. Auth router (`/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/me`, `/auth/ws-ticket`) + role guards.
  2. Business, Services, Providers, Weekly Schedule, and Blackout CRUD APIs.
  3. Build `SlotEngine` computing open start slots (respecting timezone, breaks, blackouts, buffers, min lead time).
  4. Build `LocalICSCalendarAdapter` (RFC 5545 `.ics` generator) + `GoogleCalendarAdapter` interface (`freebusy` + event sync when OAuth configured).
  5. Implement transactional appointment booking, rescheduling, and cancellation endpoints with concurrent overlap prevention.
- **Dependencies:** Phase 1.
- **Deliverables:** Complete REST CRUD + Slot Engine + Calendar adapters.
- **Acceptance Criteria:** Concurrent `asyncio.gather` booking test confirms only 1 request succeeds for the same provider/time (`409 SLOT_UNAVAILABLE` for second); `.ics` download parses validly.

---

## Phase 3: Voice Orchestrator, Gemini Tool-Calling & Sandbox NLU Fallback
- **Objective:** Implement the conversational AI core, duplex WebSocket streaming, speech adapters, and anti-hallucination guardrails.
- **Features & Tasks:**
  1. Implement strict tool registry (`list_services`, `check_availability`, `lookup_customer`, `book_appointment`, `reschedule_appointment`, `cancel_appointment`, `request_human_handoff`) with grounded slot validation and explicit confirmation gate.
  2. Build `GeminiAgent` using `google-genai` (>=2.3.0) supporting both `gemini-3.8-live` audio streaming and `gemini-2.5-flash` structured tool calling.
  3. Build `SandboxNLUAgent` deterministic slot-filling FSM with natural date/time parsing (`tomorrow afternoon`, `Friday 10am`, confirmation code extraction) for zero-key operation.
  4. Build STT/TTS adapter layer (Google Cloud STT/TTS + `edge-tts` / sandbox speech) and `VoiceOrchestrator` handling turn telemetry, barge-in cancellation (`interrupted`), and `AiUsageLog` cost tracking.
  5. Expose `/ws/voice/{session_id}` and HTTP turn fallback `POST /sessions/{id}/turns`.
- **Dependencies:** Phase 2.
- **Deliverables:** Live WebSocket conversational booking backend working in both Gemini and Sandbox modes.
- **Acceptance Criteria:** Multi-turn WebSocket test books, reschedules, and cancels an appointment via natural language without hallucinating slots; `AiUsageLog` and `TranscriptTurn` rows persist per turn.

---

## Phase 4: Human Handoff Hub, Prompt Versioning & AI Evaluation Harness
- **Objective:** Complete escalation workflows and AI governance tooling.
- **Features & Tasks:**
  1. Implement `HandoffService` & `/ws/handoff/console` real-time operator broadcast.
  2. Build `/handoffs` claim, reply (relaying into active customer WS + TTS), and resolve endpoints.
  3. Build Prompt Registry (`/prompts`, `/prompts/{id}/activate`) and AI Cost Analytics (`/analytics/overview`, `/analytics/ai-usage`).
  4. Implement `EvalRunner` (`/evals/run`) with 15+ golden conversation test cases covering booking, reschedule, cancel, ambiguity, and hallucination resistance.
- **Dependencies:** Phase 3.
- **Deliverables:** Real-time human handoff pipeline, prompt rollback API, automated eval engine.
- **Acceptance Criteria:** Triggering escalation emits live alert to `/ws/handoff/console`; operator reply appears in customer session; `/evals/run` achieves >=95% pass rate in sandbox mode.

---

## Phase 5: Frontend Voice & Chat Studio + Public Booking Portal
- **Objective:** Build an intuitive, responsive, accessible customer voice/chat experience.
- **Features & Tasks:**
  1. Build Landing Page (`/`) with 3 vertical presets and Public Booking Portal (`/bookings/[slug]`).
  2. Implement Web Audio `AudioWorklet` PCM capture, `AudioQueuePlayer` with barge-in flush, and Web Speech API fallback hook.
  3. Build `/assistant` Voice Console: animated Voice Orb, live transcript feed, quick slot chips, booking confirmation `.ics` card, and collapsible Tool/Cost Telemetry drawer.
  4. Implement graceful error/empty/loading states (mic denied -> seamless text mode).
- **Dependencies:** Phases 2–4.
- **Deliverables:** Complete Next.js customer-facing Voice & Booking UI.
- **Acceptance Criteria:** User can complete a full multi-turn booking, reschedule, and human handoff flow in Chromium via voice/Web Speech/text and download `.ics` invite.

---

## Phase 6: Admin Operations, Call Explorer, Handoff Desk & AI Studio UI
- **Objective:** Deliver full staff/admin visibility and management tools.
- **Features & Tasks:**
  1. Build Auth pages (`/login`) and role-protected `/admin` layout.
  2. Build `/admin` Overview KPIs + charts, `/admin/appointments` timeline & manual booking/cancel modals.
  3. Build `/admin/calls` transcript & tool-trace inspector and `/admin/handoffs` live WebSocket operator desk.
  4. Build `/admin/services` (services, providers, hours, blackouts, calendar status) and `/admin/ai-studio` (prompt editor/activation, eval runner UI, token cost charts).
- **Dependencies:** Phase 5.
- **Deliverables:** Complete Admin Console UI.
- **Acceptance Criteria:** Receptionist can claim and respond to a live handoff in `/admin/handoffs`; Admin can activate a prompt version and run AI evals from UI.

---

## Phase 7: End-to-End Verification, Security Hardening & Portfolio Docs
- **Objective:** Validate full-stack quality, run automated tests & Playwright E2E, capture walkthrough screenshots, and finalize documentation.
- **Features & Tasks:**
  1. Run complete `pytest` unit, integration, concurrency, WS, and AI eval suite.
  2. Run Playwright Chromium E2E tests across voice/chat booking, handoff takeover, and admin schedule/AI studio workflows.
  3. Verify `npm run build` (Next.js production build) & static typing/lint (`ruff`, `tsc --noEmit`).
  4. Produce `README.md`, `DEPLOYMENT_GUIDE.md`, `ENVIRONMENT_VARIABLES.md`, Docker Compose, and verified screenshots.
- **Dependencies:** Phase 6.
- **Deliverables:** Green test reports, production build, Docker config, portfolio README.
- **Acceptance Criteria:** Zero failing unit/integration/E2E tests; zero TypeScript/lint errors; verified reproducible startup commands.

---

## Key Risks & Mitigations
| Risk | Impact | Mitigation |
|---|---|---|
| Browser mic access blocked in headless CI or strict corporate laptops | Voice UI appears broken | Auto-detect `navigator.mediaDevices` / permission rejection and fall back gracefully to Web Speech / Text Input on `/assistant` |
| Cloud LLM/STT API keys unavailable or quota-limited during demos | Agent turns fail | `AUTO` mode seamlessly uses `SandboxNLUAgent` + Browser Speech/WAV fallback, keeping every booking & eval workflow operational |
| Audio playback echo triggering self-barge-in | Assistant cuts itself off | Client tracks `isAssistantSpeaking` state, offers headphone/Push-to-Talk mode, and debounces VAD energy threshold |
