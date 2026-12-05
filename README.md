# VoxBook AI — Real-Time Voice & Appointment Booking Concierge

VoxBook AI is a commercial-grade conversational booking studio pairing a **FastAPI WebSocket + SQLAlchemy 2.0 Async** backend (`port 8005`) with a **Next.js 16 Clinical Voice Studio & Admin Console** (`port 3005`).

## Highlights

- **Duplex WebSocket Voice & Text Session (`/ws/voice/{session_id}`)**: Uses single-use 60-second handshake tickets (`POST /api/v1/auth/ws-ticket`), handles real-time barge-in `interrupt` frames, emits non-blocking `tool_status` indicators, and integrates browser Web Speech Recognition/Synthesis alongside real `google-genai` (`gemini-3.8-live` / `gemini-3.5-flash-lite`) and deterministic Sandbox NLU FSM adapters.
- **Deterministic Slot & Availability Engine (`SlotEngine`)**: Checks provider schedules, lunch break intervals, blackout dates, service buffers, and existing bookings in business local time (`America/New_York`) before offering slots — preventing double-bookings with `409 Conflict` defense.
- **Instant Booking Confirmation & RFC 5545 `.ics` Calendar**: Issues confirmation codes (`VB-XXXXX`) and downloadable `text/calendar` `.ics` invites.
- **Live Human Handoff Desk (`/admin/handoffs`)**: Escalates urgent symptoms (`EMERGENCY`) or human-agent requests, lets receptionists claim tickets, and pushes live messages back into active customer voice/chat sessions.
- **Prompt Versioning Studio (`/admin/ai-studio`)**: Create, compare, and atomically activate/rollback system instruction versions with token/cost logging.

## Quick Start

```powershell
# Terminal 1: FastAPI Voice & Scheduling Backend (Port 8005)
cd backend
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8005

# Terminal 2: Next.js Clinical Voice Studio (Port 3005)
cd frontend
npm.cmd run build
npm.cmd run start
```

## Screenshots

| Screen | Preview |
|---|---|
| **Live WebSocket Voice Studio** — Real-time conversation, slot chips, `.ics` confirmation & NLU telemetry | ![Voice Studio](screenshots/02-voice-studio-confirmed.png) |
| **Multi-Vertical Showcase Landing** — Dental clinic, salon & consultancy presets | ![Landing Page](screenshots/01-landing.png) |
| **Clinical Voice Operations Overview** — Containment rate, AI bookings & live schedule | ![Admin Overview](screenshots/03-admin-overview.png) |
| **Confirmed Appointments Schedule** — Reservation ledger & `.ics` calendar exports | ![Admin Appointments](screenshots/04-admin-appointments.png) |
| **Live Receptionist Handoff Desk** — Emergency escalation & context snapshot | ![Admin Handoffs](screenshots/05-admin-handoffs.png) |
| **Prompt Versioning & AI Studio** — Atomic system prompt activation & rollback | ![AI Prompt Studio](screenshots/06-ai-studio.png) |
