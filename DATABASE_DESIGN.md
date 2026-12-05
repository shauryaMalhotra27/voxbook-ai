# Database Design — VoxBook AI

**Project:** `05-ai-voice-booking-assistant` (**VoxBook AI**)  
**ORM / Driver:** SQLAlchemy 2.0 Async + Alembic (`aiosqlite` locally, `asyncpg` PostgreSQL 16 in production)

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    businesses ||--o{ users : "employs"
    businesses ||--o{ services : "offers"
    businesses ||--o{ providers : "staffs"
    businesses ||--o{ customers : "serves"
    businesses ||--o{ appointments : "manages"
    businesses ||--o{ call_sessions : "handles"
    businesses ||--o{ prompt_versions : "configures"
    businesses ||--o| calendar_connections : "syncs"

    providers ||--o{ provider_schedules : "works"
    providers ||--o{ blackout_dates : "blocks"
    providers ||--o{ provider_services : "performs"
    services ||--o{ provider_services : "assigned"

    customers ||--o{ appointments : "books"
    providers ||--o{ appointments : "hosts"
    services ||--o{ appointments : "fulfilled_by"

    call_sessions ||--o{ transcript_turns : "records"
    call_sessions ||--o| handoff_tickets : "escalates_to"
    call_sessions ||--o{ ai_usage_logs : "incurs"
    call_sessions }o--o| appointments : "creates_or_edits"
    prompt_versions ||--o{ call_sessions : "governs"
    appointments ||--o{ notification_logs : "triggers"
    users ||--o{ handoff_tickets : "assigned_agent"
```

---

## 2. Table Definitions & Column Specifications

*(All UUID primary keys are stored as 36-char `String(36)` / native `UUID` via a cross-dialect SQLAlchemy `TypeDecorator` so schemas behave identically in SQLite and PostgreSQL. All timestamps are UTC `DateTime(timezone=True)`.)*

### 2.1 `businesses`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | Primary key |
| `name` | `VARCHAR(120)` | NOT NULL | e.g., `"Harborview Dental Care"` |
| `slug` | `VARCHAR(80)` | UNIQUE, NOT NULL, INDEX | Public booking URL slug |
| `vertical` | `VARCHAR(40)` | NOT NULL | `CLINIC`, `SALON`, `CONSULTANCY`, `OTHER` |
| `timezone` | `VARCHAR(64)` | NOT NULL, DEFAULT `'America/New_York'` | IANA timezone for slot math |
| `greeting_text` | `TEXT` | NOT NULL | Opening spoken message |
| `cancellation_notice_hours` | `INTEGER` | NOT NULL, DEFAULT `12` | Minimum hours before start to self-cancel |
| `slot_step_minutes` | `INTEGER` | NOT NULL, DEFAULT `15` | Grid alignment (`15` or `30`) |
| `ai_mode` | `VARCHAR(24)` | NOT NULL, DEFAULT `'AUTO'` | `AUTO`, `GEMINI_LIVE`, `GEMINI_TEXT`, `SANDBOX_NLU` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | Creation timestamp |

### 2.2 `users`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `business_id` | `UUID` | FK -> `businesses.id` (SET NULL), INDEX | Nullable for platform super-admin or cross-biz customer |
| `email` | `VARCHAR(255)` | UNIQUE, NOT NULL, INDEX | Normalized lowercase |
| `password_hash` | `VARCHAR(255)` | NOT NULL | Argon2id hash |
| `full_name` | `VARCHAR(120)` | NOT NULL | |
| `role` | `VARCHAR(24)` | NOT NULL, DEFAULT `'CUSTOMER'` | `ADMIN`, `STAFF`, `CUSTOMER` |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |

### 2.3 `services`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `business_id` | `UUID` | FK -> `businesses.id` (CASCADE), NOT NULL | |
| `name` | `VARCHAR(120)` | NOT NULL | e.g., `"Teeth Cleaning"` |
| `description` | `TEXT` | NOT NULL, DEFAULT `''` | Spoken/displayed summary |
| `duration_minutes` | `INTEGER` | NOT NULL, CHECK `15 <= duration_minutes <= 240` | Appointment duration |
| `buffer_minutes` | `INTEGER` | NOT NULL, DEFAULT `10`, CHECK `0 <= buffer_minutes <= 60` | Post-appointment buffer |
| `price_cents` | `INTEGER` | NOT NULL, DEFAULT `0`, CHECK `price_cents >= 0` | Price in minor units |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |

### 2.4 `providers` & `provider_services`
| Table / Column | Type | Constraints | Notes |
|---|---|---|---|
| `providers.id` | `UUID` | PK | |
| `providers.business_id` | `UUID` | FK -> `businesses.id` (CASCADE), NOT NULL | |
| `providers.name` | `VARCHAR(120)` | NOT NULL | e.g., `"Dr. Maya Lin"` |
| `providers.specialty` | `VARCHAR(120)` | NOT NULL, DEFAULT `''` | |
| `providers.google_calendar_id` | `VARCHAR(255)` | NULL | Optional Google Calendar ID (`primary` or resource) |
| `providers.is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| `provider_services.provider_id` | `UUID` | PK, FK -> `providers.id` (CASCADE) | Composite PK |
| `provider_services.service_id` | `UUID` | PK, FK -> `services.id` (CASCADE) | Composite PK |

### 2.5 `provider_schedules` & `blackout_dates`
| Table / Column | Type | Constraints | Notes |
|---|---|---|---|
| `provider_schedules.id` | `UUID` | PK | |
| `provider_schedules.provider_id` | `UUID` | FK -> `providers.id` (CASCADE), NOT NULL | |
| `provider_schedules.day_of_week` | `SMALLINT` | NOT NULL, CHECK `0 <= day_of_week <= 6` | `0=Monday` .. `6=Sunday` |
| `provider_schedules.start_time` | `TIME` | NOT NULL | Business local time (e.g., `09:00`) |
| `provider_schedules.end_time` | `TIME` | NOT NULL | Must be `> start_time` |
| `provider_schedules.break_start` | `TIME` | NULL | Optional midday break start (`12:00`) |
| `provider_schedules.break_end` | `TIME` | NULL | Optional midday break end (`13:00`) |
| `blackout_dates.id` | `UUID` | PK | |
| `blackout_dates.business_id` | `UUID` | FK -> `businesses.id` (CASCADE), NOT NULL | |
| `blackout_dates.provider_id` | `UUID` | FK -> `providers.id` (CASCADE), NULL | `NULL` means clinic-wide holiday |
| `blackout_dates.start_at` | `TIMESTAMPTZ` | NOT NULL | UTC range start |
| `blackout_dates.end_at` | `TIMESTAMPTZ` | NOT NULL | UTC range end (`> start_at`) |
| `blackout_dates.reason` | `VARCHAR(180)` | NOT NULL | e.g., `"Thanksgiving Holiday"` |

### 2.6 `customers`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `business_id` | `UUID` | FK -> `businesses.id` (CASCADE), NOT NULL | |
| `user_id` | `UUID` | FK -> `users.id` (SET NULL), NULL | Optional linked login account |
| `full_name` | `VARCHAR(120)` | NOT NULL | |
| `phone` | `VARCHAR(32)` | NOT NULL | E.164 or normalized digits |
| `email` | `VARCHAR(255)` | NULL | Optional confirmation email |
| `preferred_channel` | `VARCHAR(20)` | NOT NULL, DEFAULT `'VOICE'` | `VOICE`, `TEXT`, `EMAIL` |
| `notes` | `TEXT` | NOT NULL, DEFAULT `''` | Receptionist notes |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |

### 2.7 `appointments`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | PK | |
| `confirmation_code` | `VARCHAR(16)` | UNIQUE, NOT NULL, INDEX | e.g., `"VB-49201"` |
| `business_id` | `UUID` | FK -> `businesses.id` (CASCADE), NOT NULL | |
| `customer_id` | `UUID` | FK -> `customers.id` (RESTRICT), NOT NULL | |
| `service_id` | `UUID` | FK -> `services.id` (RESTRICT), NOT NULL | |
| `provider_id` | `UUID` | FK -> `providers.id` (RESTRICT), NOT NULL | |
| `start_at` | `TIMESTAMPTZ` | NOT NULL | Appointment start (UTC) |
| `end_at` | `TIMESTAMPTZ` | NOT NULL | `start_at + duration_minutes` |
| `buffer_end_at` | `TIMESTAMPTZ` | NOT NULL | `end_at + buffer_minutes` |
| `status` | `VARCHAR(24)` | NOT NULL, DEFAULT `'CONFIRMED'` | `CONFIRMED`, `CHECKED_IN`, `COMPLETED`, `CANCELLED`, `NO_SHOW`, `RESCHEDULED` |
| `source` | `VARCHAR(24)` | NOT NULL, DEFAULT `'AI_VOICE'` | `AI_VOICE`, `AI_CHAT`, `ADMIN_MANUAL`, `WEB_PORTAL` |
| `external_calendar_event_id` | `VARCHAR(255)` | NULL | Google Calendar event ID when synced |
| `notes` | `TEXT` | NOT NULL, DEFAULT `''` | Customer/intake notes |
| `cancellation_reason` | `VARCHAR(255)` | NULL | Populated on cancel |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL | |

### 2.8 `call_sessions` & `transcript_turns`
| Table / Column | Type | Constraints | Notes |
|---|---|---|---|
| `call_sessions.id` | `UUID` | PK | |
| `call_sessions.business_id` | `UUID` | FK -> `businesses.id` (CASCADE), NOT NULL | |
| `call_sessions.customer_id` | `UUID` | FK -> `customers.id` (SET NULL), NULL | Linked once identified |
| `call_sessions.appointment_id` | `UUID` | FK -> `appointments.id` (SET NULL), NULL | Linked booking outcome |
| `call_sessions.prompt_version_id` | `UUID` | FK -> `prompt_versions.id` (SET NULL), NULL | Pinned prompt version |
| `call_sessions.channel` | `VARCHAR(24)` | NOT NULL | `VOICE_WS`, `WEB_SPEECH`, `TEXT_CHAT` |
| `call_sessions.status` | `VARCHAR(24)` | NOT NULL, DEFAULT `'ACTIVE'` | `ACTIVE`, `COMPLETED`, `HANDOFF_PENDING`, `HANDOFF_ACTIVE`, `ABORTED` |
| `call_sessions.detected_intent` | `VARCHAR(32)` | NULL | `BOOK`, `RESCHEDULE`, `CANCEL`, `INQUIRY`, `HANDOFF` |
| `call_sessions.summary` | `TEXT` | NULL | AI/FSM concise summary for handoff & history |
| `call_sessions.started_at` | `TIMESTAMPTZ` | NOT NULL | |
| `call_sessions.ended_at` | `TIMESTAMPTZ` | NULL | |
| `call_sessions.total_cost_usd` | `NUMERIC(10,6)` | NOT NULL, DEFAULT `0` | Aggregated AI spend |
| `transcript_turns.id` | `UUID` | PK | |
| `transcript_turns.session_id` | `UUID` | FK -> `call_sessions.id` (CASCADE), NOT NULL | |
| `transcript_turns.turn_index` | `INTEGER` | NOT NULL | Monotonic sequence (`1, 2, 3...`) |
| `transcript_turns.speaker` | `VARCHAR(24)` | NOT NULL | `USER`, `ASSISTANT`, `TOOL`, `HUMAN_AGENT` |
| `transcript_turns.text` | `TEXT` | NOT NULL | Finalized transcript/message |
| `transcript_turns.tool_name` | `VARCHAR(64)` | NULL | e.g., `"check_availability"` |
| `transcript_turns.tool_args_json` | `JSON` | NULL | Validated tool input |
| `transcript_turns.tool_result_json` | `JSON` | NULL | Deterministic tool output |
| `transcript_turns.stt_confidence` | `FLOAT` | NULL | `0.0 - 1.0` |
| `transcript_turns.latency_ms` | `INTEGER` | NULL | Turn end-to-end latency |
| `transcript_turns.created_at` | `TIMESTAMPTZ` | NOT NULL | |

### 2.9 `handoff_tickets`, `prompt_versions`, `ai_usage_logs`, `calendar_connections`, `notification_logs`
- **`handoff_tickets`:** `id (PK)`, `session_id (UNIQUE FK -> call_sessions)`, `business_id (FK)`, `assigned_agent_id (FK -> users, NULL)`, `reason (TEXT)`, `urgency (NORMAL|HIGH|EMERGENCY)`, `status (OPEN|CLAIMED|RESOLVED)`, `context_snapshot_json (JSON)`, `created_at`, `claimed_at`, `resolved_at`.
- **`prompt_versions`:** `id (PK)`, `business_id (FK)`, `version_tag (VARCHAR(32))`, `model_name (VARCHAR(64))`, `temperature (FLOAT)`, `system_instruction (TEXT)`, `is_active (BOOLEAN)`, `created_by (FK -> users, NULL)`, `created_at`.
- **`ai_usage_logs`:** `id (PK)`, `session_id (FK -> call_sessions)`, `business_id (FK)`, `prompt_version_id (FK, NULL)`, `provider (GEMINI|GOOGLE_STT|GOOGLE_TTS|SANDBOX)`, `model (VARCHAR(64))`, `input_tokens (INT)`, `output_tokens (INT)`, `audio_seconds (FLOAT)`, `characters_count (INT)`, `estimated_cost_usd (NUMERIC(10,6))`, `created_at`.
- **`calendar_connections`:** `id (PK)`, `business_id (UNIQUE FK)`, `provider_type (GOOGLE|LOCAL_ICS)`, `encrypted_refresh_token (TEXT, NULL)`, `sync_enabled (BOOLEAN)`, `last_synced_at (TIMESTAMPTZ, NULL)`, `last_error (TEXT, NULL)`.
- **`notification_logs`:** `id (PK)`, `business_id (FK)`, `appointment_id (FK, NULL)`, `recipient (VARCHAR(255))`, `channel (EMAIL|SMS|IN_APP)`, `event_type (CONFIRMATION|RESCHEDULE|CANCELLATION|HANDOFF)`, `subject (VARCHAR(200))`, `body_preview (TEXT)`, `status (SENT|LOGGED_SANDBOX|FAILED)`, `created_at`.

---

## 3. Indexing & Integrity Strategy

| Table | Index / Constraint | Purpose |
|---|---|---|
| `appointments` | `ix_appt_provider_window (provider_id, start_at, buffer_end_at)` | Fast overlap queries in `SlotEngine` |
| `appointments` | `uq_appt_provider_start_active` (partial unique `WHERE status IN ('CONFIRMED','CHECKED_IN')` in PG + serialized transaction check) | Hard defense against double-booking race conditions |
| `appointments` | `ix_appt_biz_start (business_id, start_at DESC)` | Admin day/week schedule view |
| `customers` | `uq_customer_biz_phone (business_id, phone)` | Deduplicate repeat callers per business |
| `call_sessions` | `ix_session_biz_started (business_id, started_at DESC)` | Paginated Call History table |
| `transcript_turns` | `uq_turn_session_idx (session_id, turn_index)` | Deterministic transcript ordering |
| `handoff_tickets` | `ix_handoff_biz_status (business_id, status, created_at)` | Real-time open escalation queue |
| `ai_usage_logs` | `ix_usage_biz_created (business_id, created_at)` | Daily cost/token rollup charts |

---

## 4. Seed / Sample Data Blueprint

On initial startup (`seed.py` idempotent seed), VoxBook AI seeds:
1. **3 Businesses:** `harborview-dental` (Dental Clinic), `atelier-k-salon` (Hair Salon), `northstar-advisory` (Tax & Legal Consultancy).
2. **Demo Users:** `admin@voxbook.ai` (`ADMIN`, password `Password123!`), `reception@voxbook.ai` (`STAFF`, password `Password123!`), `hannah@example.com` (`CUSTOMER`, password `Password123!`).
3. **Services & Providers:** e.g., for `harborview-dental`: *Teeth Cleaning* (30m, $110), *Comprehensive Exam* (45m, $160), *Emergency Toothache Visit* (30m, $140) across *Dr. Maya Lin* and *Dr. Omar Aziz* (Mon–Fri 09:00–17:00, lunch 12:00–13:00).
4. **Initial Prompt Versions:** `v1.0-clinic-baseline` (inactive) and `v1.1-clinic-empathetic` (active) + 6 historical `CallSession` records (including 1 completed booking, 1 rescheduled visit, and 1 `OPEN` human handoff ticket for immediate dashboard showcase).
