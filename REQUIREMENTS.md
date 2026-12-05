# Functional & Non-Functional Requirements — VoxBook AI

**Project:** `05-ai-voice-booking-assistant` (**VoxBook AI**)  
**Version:** 1.0

---

## 1. User Roles & Permissions Matrix

| Capability / Resource | Public Customer (Unauth / Guest) | Authenticated Customer | Receptionist (`STAFF`) | Business Owner / Admin (`ADMIN`) |
|---|---|---|---|---|
| Start Voice / Chat Booking Session | Allowed (Scoped to Business Slug) | Allowed (Prefilled Profile) | Allowed (Tester Mode) | Allowed (Tester Mode) |
| View Services, Providers & Public Slots | Allowed | Allowed | Allowed | Allowed |
| Book / Reschedule / Cancel Own Appointment | Allowed (via Phone/Email + Booking Code Verification) | Allowed | Allowed (Any Customer) | Allowed (Any Customer) |
| Download `.ics` Appointment Invite | Allowed (Confirmation Token) | Allowed | Allowed | Allowed |
| View All Call Logs & Transcripts | Denied | Own Sessions Only | Allowed | Allowed |
| Claim & Respond in Human Handoff Queue | Denied | Denied | Allowed | Allowed |
| Create/Edit Services, Providers & Hours | Denied | Denied | Read Only | Allowed |
| Trigger Google Calendar OAuth / Sync | Denied | Denied | Denied | Allowed |
| Manage Prompt Versions & Run AI Evals | Denied | Denied | Denied | Allowed |
| View Token Usage & Cost Analytics | Denied | Denied | Summary Only | Full Breakdown |

---

## 2. Functional Requirements

### 2.1 Authentication, Security & Multi-Business Configuration
- **FR-001:** Users shall register and log in using email and password hashed via Argon2id/bcrypt (`passlib` / `pwdlib`), receiving short-lived JWT access tokens (15 min) and HTTP-only refresh tokens (7 days) with role claims (`ADMIN`, `STAFF`, `CUSTOMER`).
- **FR-002:** WebSocket voice connections (`/ws/voice/{session_id}`) shall authenticate either via an ephemeral single-use WebSocket ticket (`/api/v1/auth/ws-ticket`) for authenticated staff/customers or a scoped public session token tied to a `business_slug` and rate-limited by IP.
- **FR-003:** Admins shall configure business metadata: name, slug, timezone (IANA format, e.g., `America/New_York`), greeting script, cancellation notice window (hours), slot granularity (15/30 min), and active AI mode (`GEMINI_LIVE`, `GEMINI_TEXT`, or `SANDBOX_NLU`).

### 2.2 Services, Providers & Availability Engine
- **FR-004:** Admins shall create, update, and deactivate services with `name`, `description`, `duration_minutes` (15–240), `buffer_minutes` (0–60), `price_cents`, and `is_active`.
- **FR-005:** Admins shall manage service providers (doctors, stylists, consultants), link each provider to supported services, and define weekly recurring working hours per day of week (`0=Mon`..`6=Sun`) including break intervals (e.g., `12:00–13:00`).
- **FR-006:** Admins shall add provider or clinic-wide blackout dates/time ranges (holidays, PTO, maintenance) that immediately exclude overlapping slots.
- **FR-007:** The Slot Availability Engine shall compute available start times dynamically by intersecting: (1) provider weekly hours, (2) minus break windows, (3) minus blackout periods, (4) minus existing active appointments (`CONFIRMED`, `PENDING_HANDOFF`, `CHECKED_IN`) plus buffer minutes, (5) minus busy intervals fetched from Google Calendar (when connected), and (6) excluding past slots or slots inside minimum lead time (default 30 min).
- **FR-008:** Appointment creation and rescheduling shall execute inside an atomic database transaction that re-verifies slot availability immediately prior to insert/update to guarantee zero double-booking under concurrent requests.

### 2.3 Voice & Conversational AI Agent
- **FR-009:** The browser Voice Console shall capture microphone audio via Web Audio API (`AudioWorklet` streaming 16kHz 16-bit mono PCM chunks over WebSocket) and support a one-click toggle to Browser Web Speech API or Text Chat mode when microphone permission is denied or unavailable.
- **FR-010:** The backend Voice Session Orchestrator shall accept either streaming audio chunks (`audio_chunk`), finalized STT transcripts (`user_transcript`), or typed text turns (`user_text`), routing them through the active AI pipeline (`Gemini Live` / `Gemini Text+ToolCalling` / `Deterministic Sandbox NLU`).
- **FR-011:** When Gemini Live (`gemini-3.8-live`) or Cloud TTS/`edge-tts` produces audio output, the backend shall stream audio frames (`audio_chunk`) alongside synchronized text captions (`assistant_transcript_delta` / `assistant_transcript_final`).
- **FR-012:** On user barge-in (VAD speech onset or `interrupt` event while assistant audio is playing), the server and client shall immediately halt generation/playback and clear the client audio buffer (`interrupted: true`).
- **FR-013:** The conversational agent shall execute structured tool calls:
  1. `list_services()` — returns active services, durations, and prices.
  2. `check_availability(service_id, date_range, time_of_day?, provider_id?)` — queries real Slot Engine and returns up to 6 concrete slots with exact `slot_token` IDs.
  3. `lookup_customer(phone?, email?, confirmation_code?)` — retrieves existing customer or upcoming appointments (returning masked PII until verified).
  4. `book_appointment(service_id, provider_id, start_at, customer_name, customer_phone, customer_email?, notes?)` — commits booking only after explicit user confirmation of date, time, service, and contact details.
  5. `reschedule_appointment(confirmation_code, new_start_at, new_provider_id?)` — validates notice policy and atomically moves appointment.
  6. `cancel_appointment(confirmation_code, reason?)` — validates notice policy and marks status `CANCELLED`.
  7. `request_human_handoff(reason, urgency)` — creates a `HandoffTicket`, pauses autonomous booking writes, and emits a console alert.
- **FR-014:** **Confirmation-Before-Write Guardrail:** Neither Gemini nor the Sandbox NLU shall call `book_appointment`, `reschedule_appointment`, or `cancel_appointment` without summarizing the exact service, provider, local date/time, and customer contact and receiving an affirmative turn (e.g., *"Yes, book it"*).
- **FR-015:** **Hallucination Guardrail:** Every slot presented to the user must map to an audited `check_availability` tool response stored in session state. If the model attempts to book an unverified timestamp, the tool rejects it with `SLOT_UNVERIFIED_OR_UNAVAILABLE` and forces a fresh slot lookup.

### 2.4 Calendar Synchronization & Customer Notifications
- **FR-016:** Businesses shall optionally connect Google Calendar OAuth2 credentials (`GoogleCalendarAdapter`). When connected, availability queries merge `freebusy` blocks and confirmed/rescheduled/cancelled appointments mirror to the provider's calendar event ID.
- **FR-017:** When Google Calendar credentials are absent, the system shall operate seamlessly via `LocalICSCalendarAdapter`, generating valid RFC 5545 `.ics` downloads (`GET /api/v1/appointments/{id}/ics`) and maintaining an authoritative local schedule.
- **FR-018:** On booking, reschedule, or cancellation, the system shall generate an in-app confirmation card with a unique confirmation code (`VB-XXXXXX`), emit an `.ics` download link, and log a structured notification (`CONFIRMATION`, `RESCHEDULE`, `CANCELLATION`) in `notification_logs` (sending real email via SMTP/Resend only when configured).

### 2.5 Call History, Transcripts & Human Handoff
- **FR-019:** Every voice or chat session shall persist a `CallSession` record with channel (`VOICE_WS`, `WEB_SPEECH`, `TEXT_CHAT`), status (`ACTIVE`, `COMPLETED`, `HANDOFF_PENDING`, `HANDOFF_ACTIVE`, `FAILED`), detected primary intent, linked `appointment_id` (if created/modified), start/end timestamps, duration, and total estimated AI cost.
- **FR-020:** Every conversational turn shall persist in `TranscriptTurn` with `speaker` (`USER`, `ASSISTANT`, `SYSTEM_TOOL`, `HUMAN_AGENT`), raw text, audio/STT confidence score, structured `tool_name` / `tool_payload` / `tool_result` JSON, and per-turn latency (`stt_ms`, `llm_ms`, `tts_ms`).
- **FR-021:** Automatic human handoff shall trigger when: (a) the user explicitly requests a human/receptionist, (b) two consecutive NLU turns fail to resolve intent or extract valid slots, (c) a tool returns a policy exception requiring override (e.g., emergency visit or late cancellation), or (d) confidence falls below `0.45`.
- **FR-022:** In `/admin/handoffs`, staff shall see queued tickets ordered by priority/wait time, click **Claim Call** to lock ownership, review the live transcript + AI summary + extracted entities, and send text responses (delivered immediately to the user's session via WebSocket + optional TTS playback) before clicking **Resolve Handoff**.

### 2.6 AI Prompt Versioning, Evaluation & Cost Analytics
- **FR-023:** Admins shall create, edit, diff, and activate system prompt templates in `prompt_versions` (`version_tag`, `system_instruction`, `model_name`, `temperature`, `is_active`). Only one prompt per business is active at a time; rollback activates any prior version immediately without code redeployment.
- **FR-024:** Every LLM/STT/TTS call shall append an `AiUsageLog` record capturing `provider`, `model`, `prompt_version_id`, `input_tokens`, `output_tokens`, `audio_seconds`, `characters_synthesized`, and `estimated_cost_usd`.
- **FR-025:** The Admin AI Studio shall include an executable **Evaluation Harness** (`POST /api/v1/evals/run`) that runs stored golden multi-turn test cases against the active prompt + NLU agent and reports pass rate, slot accuracy, hallucination blocks, and average latency.

---

## 3. Core Workflows

### Workflow A: Natural Voice Appointment Booking
1. Customer clicks **Start Voice Call** on `/assistant` (or `/bookings/harborview-dental`).
2. Frontend acquires ephemeral WebSocket ticket, opens `/ws/voice/{session_id}`, and plays greeting (`"Hello, thanks for calling Harborview Dental! How can I help you today?"`).
3. Customer speaks: *"I'd like to book a teeth cleaning tomorrow afternoon."*
4. Audio stream / transcript arrives at Voice Orchestrator -> Agent extracts `intent=BOOK`, `service="Teeth Cleaning"`, `date=tomorrow`, `window=afternoon`.
5. Agent invokes `check_availability(...)` -> returns `[14:00, 14:30, 15:30]` with `Dr. Maya Lin` and `Dr. Omar Aziz`.
6. Agent responds via TTS + transcript + UI quick-select chips: *"I have 2:00 PM or 3:30 PM tomorrow with Dr. Maya Lin. Which works best for you?"*
7. Customer picks *"2 PM with Dr. Lin"* and provides *"Hannah Brooks, 555-0192"*.
8. Agent repeats summary and asks confirmation: *"Confirming Teeth Cleaning with Dr. Maya Lin tomorrow at 2:00 PM for Hannah Brooks at 555-0192. Should I book that?"*
9. Customer: *"Yes, please."* -> Agent calls `book_appointment(...)` -> DB reserves slot -> emits `booking_confirmed` WS event -> UI displays Confirmation Card (`VB-49201`) + `.ics` download.

### Workflow B: Reschedule or Cancel via Confirmation Code
1. Customer states: *"I need to reschedule my appointment VB-49201 to Friday morning."*
2. Agent calls `lookup_customer(confirmation_code="VB-49201")` -> verifies phone last 4 digits or email.
3. Agent calls `check_availability(service_id, friday_morning)` -> proposes `10:00 AM` -> confirms -> calls `reschedule_appointment(...)` -> frees Thursday slot, reserves Friday slot, updates Google Calendar/ICS.

### Workflow C: Human Handoff Escalation
1. Customer says: *"Actually, I'm having acute pain and want to speak to the front desk right now."*
2. Agent calls `request_human_handoff(reason="Urgent dental pain / customer requested live receptionist", urgency="HIGH")`.
3. Session transitions to `HANDOFF_PENDING`; WebSocket notifies `/admin/handoffs` desk with audible/visual badge.
4. Receptionist Carlos clicks **Claim** -> session becomes `HANDOFF_ACTIVE` -> Carlos types *"Hi Hannah, I see you need an urgent exam today. We can fit you in at 11:15 AM—shall I lock that in?"* -> message streams live to Hannah's screen & audio.

---

## 4. Non-Functional Requirements

| Category | Target / Requirement | Verification Method |
|---|---|---|
| **Conversational Latency** | Text turn p95 `< 700 ms` (sandbox `< 100 ms`); Voice round-trip turn `< 1,500 ms` with streaming audio deltas | WebSocket turn timestamps (`stt_ms + llm_ms + tts_ms`) |
| **Concurrency & Double-Booking** | Zero overlapping bookings for the same provider under 20 simultaneous booking requests | Pytest concurrent `asyncio.gather` race test |
| **Availability & Resilience** | Graceful degradation: Gemini API timeout (>6s) or missing keys automatically fail over to Sandbox NLU or offer Human Handoff without dropping WebSocket | Fault-injection unit & integration tests |
| **Accessibility** | WCAG 2.1 AA compliance; keyboard-operable push-to-talk (`Space`), live `aria-live="polite"` transcript region, full text-chat parity | Playwright axe/keyboard navigation check |
| **Security & Privacy** | PII masked in unverified lookup tool outputs; strict Pydantic V2 schema validation; rate limits (30 req/min public session creation); no secrets leaked in client bundles | API security tests & static env audit |
| **Portability (Local vs Prod)** | Identical domain logic across SQLite (`aiosqlite`) locally and PostgreSQL 16 (`asyncpg`) in production; zero mandatory cloud keys for local demo/QA | Automated Pytest + Playwright full suite locally |
