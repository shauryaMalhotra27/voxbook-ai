# API & WebSocket Specification — VoxBook AI

**Project:** `05-ai-voice-booking-assistant` (**VoxBook AI**)  
**Base URL:** `/api/v1` (REST) · `/ws` (WebSocket) · OpenAPI Docs at `/docs`

---

## 1. Conventions, Authentication & Error Contract

- **Auth Mechanism:** `Authorization: Bearer <access_token>` (JWT HS256, 15m TTL) + HTTP-only `refresh_token` cookie (7d TTL). Public booking endpoints allow unauthenticated requests scoped strictly by `business_slug` and rate-limited by IP.
- **WebSocket Tickets:** Clients call `POST /api/v1/auth/ws-ticket` to obtain a 30-second single-use `ticket` passed via query param `?ticket=...` or initial WS auth frame—never exposing long-lived JWTs in URLs.
- **Standard Error Envelope:**
```json
{
  "error": {
    "code": "SLOT_UNAVAILABLE",
    "message": "The requested time slot 2026-11-28T14:00:00Z is no longer available.",
    "details": {
      "provider_id": "prv_01",
      "suggested_slots": ["2026-11-28T15:30:00Z", "2026-11-28T16:00:00Z"]
    },
    "request_id": "req_9f2a4c1b"
  }
}
```
- **Common Error Codes:** `VALIDATION_ERROR` (`422`), `UNAUTHORIZED` (`401`), `FORBIDDEN` (`403`), `NOT_FOUND` (`404`), `SLOT_UNAVAILABLE` (`409`), `CANCELLATION_WINDOW_EXPIRED` (`400`), `RATE_LIMITED` (`429`), `AI_PROVIDER_TIMEOUT` (`504`).

---

## 2. REST API Endpoints

### 2.1 Authentication (`/api/v1/auth`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/auth/register` | Public | Register a new customer or business user |
| `POST` | `/auth/login` | Public | Verify credentials, issue JWT access + refresh cookie |
| `POST` | `/auth/refresh` | Cookie | Rotate refresh token and issue fresh access token |
| `POST` | `/auth/logout` | Auth | Clear refresh cookie |
| `GET` | `/auth/me` | Auth | Return current user profile & business context |
| `POST` | `/auth/ws-ticket` | Public / Auth | Issue 30s single-use WebSocket handshake ticket |

**Example — `POST /api/v1/auth/ws-ticket`:**
```json
// Request
{
  "business_slug": "harborview-dental",
  "channel": "VOICE_WS"
}
// Response 200
{
  "ticket": "wst_8a2d19e8c3f44b2c",
  "session_id": "ses_01j9k8m2x9abc",
  "expires_in_seconds": 30,
  "ws_url": "/ws/voice/ses_01j9k8m2x9abc?ticket=wst_8a2d19e8c3f44b2c"
}
```

### 2.2 Businesses, Services, Providers & Calendar (`/api/v1`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/businesses` | Public | List active demo/configured businesses (summary cards) |
| `GET` | `/businesses/{slug}` | Public | Full public profile, services, providers, active AI mode |
| `PATCH` | `/businesses/{id}` | `ADMIN` | Update timezone, greeting, notice policy, AI mode |
| `GET` | `/businesses/{id}/services` | Public | List active services for business |
| `POST` | `/businesses/{id}/services` | `ADMIN` | Create a new bookable service |
| `PATCH` | `/services/{service_id}` | `ADMIN` | Update service duration/buffer/price/active flag |
| `GET` | `/businesses/{id}/providers` | Public | List providers with assigned service IDs and weekly hours |
| `POST` | `/businesses/{id}/providers` | `ADMIN` | Create provider & link service IDs |
| `PUT` | `/providers/{provider_id}/schedule` | `ADMIN` | Replace weekly working hours & break blocks |
| `POST` | `/providers/{provider_id}/blackouts` | `ADMIN` | Add vacation/holiday blackout range |
| `GET` | `/businesses/{id}/calendar-status` | `ADMIN`/`STAFF` | Inspect Google Calendar vs Local ICS status |
| `POST` | `/businesses/{id}/calendar/oauth-connect` | `ADMIN` | Store/validate Google Calendar OAuth token or toggle Local ICS |

### 2.3 Availability & Appointments (`/api/v1`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/availability/slots` | Public | Query open start times (`business_slug`, `service_id`, `date`, `provider_id?`, `window?`) |
| `GET` | `/appointments` | `STAFF`/`ADMIN`/Customer | Paginated appointments filtered by `business_id`, `date_from`, `date_to`, `status`, `provider_id` |
| `POST` | `/appointments` | Public / Auth | Atomically create appointment after re-checking slot lock |
| `GET` | `/appointments/{code_or_id}` | Public (Code+Phone) / `STAFF` | Fetch appointment detail |
| `POST` | `/appointments/{id}/reschedule` | Public (Code+Phone) / `STAFF` | Move appointment atomically to new slot |
| `POST` | `/appointments/{id}/cancel` | Public (Code+Phone) / `STAFF` | Cancel appointment (enforces notice window unless `STAFF`/`ADMIN` override) |
| `GET` | `/appointments/{id}/ics` | Public (Code) / Auth | Download `text/calendar` RFC 5545 `.ics` file |

**Example — `GET /api/v1/availability/slots?business_slug=harborview-dental&service_id=srv_clean&date=2026-11-28&window=afternoon`:**
```json
{
  "business_slug": "harborview-dental",
  "timezone": "America/New_York",
  "service": { "id": "srv_clean", "name": "Teeth Cleaning", "duration_minutes": 30 },
  "slots": [
    {
      "slot_token": "slt_20261128_1400_prv_lin",
      "provider_id": "prv_lin",
      "provider_name": "Dr. Maya Lin",
      "start_at": "2026-11-28T19:00:00Z",
      "local_start": "2026-11-28T14:00:00-05:00",
      "local_label": "2:00 PM"
    },
    {
      "slot_token": "slt_20261128_1530_prv_aziz",
      "provider_id": "prv_aziz",
      "provider_name": "Dr. Omar Aziz",
      "start_at": "2026-11-28T20:30:00Z",
      "local_start": "2026-11-28T15:30:00-05:00",
      "local_label": "3:30 PM"
    }
  ]
}
```

**Example — `POST /api/v1/appointments`:**
```json
// Request
{
  "business_slug": "harborview-dental",
  "service_id": "srv_clean",
  "provider_id": "prv_lin",
  "start_at": "2026-11-28T19:00:00Z",
  "customer_name": "Hannah Brooks",
  "customer_phone": "+15550192834",
  "customer_email": "hannah@example.com",
  "source": "WEB_PORTAL",
  "notes": "Sensitive gums on upper left"
}
// Response 201
{
  "id": "apt_991a",
  "confirmation_code": "VB-49201",
  "status": "CONFIRMED",
  "start_at": "2026-11-28T19:00:00Z",
  "end_at": "2026-11-28T19:30:00Z",
  "service_name": "Teeth Cleaning",
  "provider_name": "Dr. Maya Lin",
  "ics_download_url": "/api/v1/appointments/apt_991a/ics?code=VB-49201"
}
```

### 2.4 Call Sessions, Transcripts & Human Handoff (`/api/v1`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/sessions` | `STAFF`/`ADMIN` | Paginated call history with intent, channel, outcome, cost |
| `GET` | `/sessions/{id}` | `STAFF`/`ADMIN` | Full call session metadata + ordered `turns` + `ai_usage_logs` |
| `POST` | `/sessions/{id}/turns` | Public (Session Owner) / `STAFF` | HTTP fallback turn endpoint (mirrors WebSocket turn processing for headless REST clients) |
| `GET` | `/handoffs` | `STAFF`/`ADMIN` | List open, claimed, and resolved human handoff tickets |
| `POST` | `/handoffs/{id}/claim` | `STAFF`/`ADMIN` | Assign ticket to current operator and pause AI turns |
| `POST` | `/handoffs/{id}/reply` | `STAFF`/`ADMIN` | Send live operator message into active customer WebSocket session |
| `POST` | `/handoffs/{id}/resolve` | `STAFF`/`ADMIN` | Close escalation with resolution summary |

### 2.5 AI Governance, Prompt Versioning & Analytics (`/api/v1`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/prompts` | `ADMIN`/`STAFF` | List prompt versions for business |
| `POST` | `/prompts` | `ADMIN` | Create new prompt version (`version_tag`, `system_instruction`, `model_name`, `temperature`) |
| `POST` | `/prompts/{id}/activate` | `ADMIN` | Atomically switch active prompt for business |
| `GET` | `/analytics/overview` | `STAFF`/`ADMIN` | Total calls, bookings via AI, containment rate, handoff rate, avg turn latency |
| `GET` | `/analytics/ai-usage` | `ADMIN` | Daily token/audio usage & USD cost grouped by model and prompt version |
| `POST` | `/evals/run` | `ADMIN` | Run golden NLU & hallucination evaluation suite and return score report |

---

## 3. Real-Time WebSocket Protocols

### 3.1 Customer Voice/Chat Session (`/ws/voice/{session_id}?ticket=...`)

#### Client -> Server Frames
| Frame `type` | Payload Fields | Purpose |
|---|---|---|
| `audio_chunk` | `data_b64` (PCM 16kHz 16-bit mono), `seq` | Stream microphone audio frame |
| `audio_stream_end` | `{}` | Hybrid VAD signal indicating user stopped speaking |
| `user_transcript` | `text`, `is_final`, `source` (`"WEB_SPEECH"`\|`"MIC"`) | Client-side Web Speech transcript |
| `user_text` | `text` | Typed chat input fallback |
| `interrupt` | `{}` | Client-detected barge-in; stop TTS playback immediately |
| `select_slot` | `slot_token` | User clicked a suggested slot chip in the UI |
| `ping` | `ts` | Keepalive heartbeat |

#### Server -> Client Frames
| Frame `type` | Payload Fields | Purpose |
|---|---|---|
| `session_ready` | `session_id`, `mode`, `prompt_version`, `greeting` | Confirms connection & active AI/audio mode |
| `interim_transcript` | `speaker`, `text` | Live partial caption while speaking |
| `assistant_turn` | `turn_id`, `text`, `audio_b64?`, `audio_mime?`, `suggested_slots[]`, `tool_events[]`, `confirmation_card?`, `latency_ms` | Finalized AI reply + optional TTS audio + structured UI widgets |
| `tool_status` | `tool_name`, `status` (`"RUNNING"`\|`"DONE"`), `summary` | Non-blocking indicator (`"Checking Dr. Lin's Thursday calendar..."`) |
| `interrupted` | `reason` (`"barge_in"`) | Tells browser to flush `AudioQueuePlayer` immediately |
| `handoff_triggered` | `ticket_id`, `reason`, `queue_position` | Notifies customer that a receptionist is joining |
| `human_agent_message` | `agent_name`, `text`, `audio_b64?`, `timestamp` | Live operator reply pushed into customer session |
| `error` | `code`, `message` | Recoverable turn/validation notice |

### 3.2 Operator Handoff Console (`/ws/handoff/console?ticket=...`)
- Pushes `handoff_created`, `handoff_claimed`, `customer_turn_relayed`, and `handoff_resolved` events in real time to all connected `STAFF`/`ADMIN` consoles for the business.
