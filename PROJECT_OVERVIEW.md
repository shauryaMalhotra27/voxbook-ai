# Project Overview — VoxBook AI (AI Voice & Appointment Booking Assistant)

**Project Folder:** `05-ai-voice-booking-assistant`  
**Product Name:** **VoxBook AI**  
**Category:** Voice AI · Conversational Agents · Real-Time Web & Telephony-Ready Booking Platform  
**Status:** Phase 1 — Technical Specification Complete

---

## 1. Product Vision

**VoxBook AI** is an end-to-end, real-time AI voice and conversational appointment-booking assistant designed for appointment-driven service businesses—medical and dental clinics, hair and wellness salons, legal/tax consultants, and specialized repair studios. Customers speak naturally (or type in accessibility/fallback mode) to check live availability, book new appointments, reschedule existing visits, or cancel bookings, while every spoken confirmation is strictly grounded against real database and calendar availability—never hallucinated.

When an inquiry exceeds AI confidence thresholds, touches complex clinical/policy exceptions, or prompts a customer request for a live person, VoxBook AI performs a **warm human handoff**: streaming the live call transcript, extracted booking intent, and customer profile directly into the receptionist console so a human operator can take over seamlessly without forcing the customer to repeat themselves.

---

## 2. Problem Statement

Appointment-based SMBs lose substantial revenue to phone bottlenecks:
1. **Missed Inbound Calls:** Clinics and salons miss 25%–40% of inbound calls during peak hours or after-hours; over 70% of callers do not leave a voicemail and instead book with a competitor.
2. **High Receptionist Overhead:** Front-desk staff spend hours answering repetitive schedule inquiries ("Do you have anything Thursday afternoon with Dr. Patel?") instead of serving walk-in clients.
3. **Rigid IVR Menus & Broken Chatbots:** Legacy "Press 1 for scheduling" trees frustrate callers, while ungrounded LLM chatbots frequently invent unavailable times or fail to update real calendars.
4. **Zero Observability & Cost Blindness:** Small businesses deploying ad-hoc voice agents lack visibility into call transcripts, NLU failures, prompt regressions, and per-call LLM/STT/TTS costs.

**VoxBook AI** solves this by uniting a low-latency duplex WebSocket audio/text agent, deterministic server-side slot verification, Google Calendar + local ICS scheduling, live human escalation, and full prompt/token/cost governance in a single deployable product.

---

## 3. Target Audience & User Personas

| Persona | Role / Context | Primary Goals | Key Pain Points Solved |
|---|---|---|---|
| **Dr. Maya Lin** (Business Owner / Clinic Admin) | Runs a 4-practitioner dental & wellness clinic | Capture after-hours bookings, enforce buffer/working hours, control AI costs | Eliminates missed evening/weekend bookings and tracks exact cost per booked appointment |
| **Carlos Mendez** (Front-Desk Receptionist / Live Agent) | Handles walk-ins and escalated customer edge cases | Step in only when needed with full context, manage daily schedule & cancellations | Receives instant handoff alerts with full transcript + customer record; no "please repeat your name" |
| **Hannah Brooks** (End Customer / Patient) | Busy parent calling from mobile or browser at 9:30 PM | Book, reschedule, or cancel in under 45 seconds using natural speech | No hold music, no rigid forms, immediate spoken + calendar `.ics` confirmation |
| **Devon Patel** (AI Ops / Technical Consultant) | Configures prompts, evaluates accuracy, audits tool failures | Iterate prompts safely, inspect latency & tool calls, verify zero hallucinated slots | Versioned prompt registry, deterministic eval suite, per-turn token/latency telemetry |

---

## 4. Primary Business Use Cases

1. **Multi-Vertical Business Presets (Seeded Out of the Box):**
   - **Dental & Medical Clinic ("Harborview Dental Care"):** Multiple practitioners, procedure durations (30m hygiene, 45m exam, 60m consultation), 15-minute sanitization buffers.
   - **Hair & Wellness Salon ("Atelier K Studio"):** Stylist-specific schedules, variable service pricing, midday lunch blocks.
   - **Advisory Consultancy ("Northstar Tax & Legal"):** Virtual/in-person appointment modes, strict blackout dates, rescheduling notice windows.
2. **Natural-Language Slot Discovery & Disambiguation:**
   - Customer says: *"I need a teeth cleaning tomorrow afternoon with anyone available."*
   - Agent parses relative date (`tomorrow`), time window (`12:00–17:00`), service (`Teeth Cleaning`), checks real DB/Google Calendar availability, proposes 2–3 concrete openings, confirms customer identity, and commits the booking atomically.
3. **Self-Service Rescheduling & Cancellation:**
   - Customer provides phone/email or confirmation code (e.g., `VB-8492`); agent locates existing appointment, enforces business cancellation policy notice, frees old slot, and writes new slot atomically.
4. **Live Human Handoff Desk:**
   - Customer says *"I have severe tooth pain and need an emergency override"* or NLU fails twice; backend triggers `handoff_triggered`, pauses AI booking writes, alerts receptionist console via WebSocket, and allows live bidirectional takeover.
5. **Voice + Accessibility Multimodal Console:**
   - Supports live microphone PCM 16kHz audio streaming (Gemini Live / Cloud STT-TTS), browser Web Speech API fallback, and pure keyboard chat mode for quiet environments or automated QA.

---

## 5. Unique Selling Points (USPs)

- **Zero-Hallucination Booking Contract:** The AI model never invents time slots or confirms bookings in free text alone. Every proposed time must come from `check_availability()` tool output, and every confirmation requires explicit user consent before `book_appointment()` executes an atomic database reservation (`SELECT` conflict check + unique constraint protection).
- **Barge-In & Duplex Voice Experience:** Browser `AudioWorklet` + playback queue clears immediately on user speech interruption (`interrupted: true`), giving natural turn-taking rather than walkie-talkie delays.
- **Pluggable Provider Architecture with Deterministic Local Sandbox:** Works out of the box with Google Gemini (`google-genai`), Google Cloud STT/TTS, and Google Calendar API when keys are provided, and transparently switches to a deterministic NLU slot-filling FSM, browser Web Speech / `edge-tts` audio synthesis, and local ICS calendar engine when cloud credentials are omitted—enabling 100% reproducible demos and automated CI/Playwright testing.
- **Enterprise AI Governance Built In:** Prompt versioning with instant rollback, per-turn token/cost accounting, latency breakdown (`stt_ms`, `llm_ms`, `tts_ms`), and an executable AI Evaluation Suite measuring slot accuracy and refusal of impossible requests.

---

## 6. Competitor & Reference Analysis

| Platform | Strengths | Gaps VoxBook AI Addresses |
|---|---|---|
| **Retell AI / Synthflow / Bland AI** | Low-latency voice telephony orchestration | Closed-source SaaS, opaque per-minute markup, requires external webhook coding for calendar locking and lacks built-in local clinic CRM + human handoff desk |
| **Calendly / Acuity Scheduling** | Reliable availability rules & calendar sync | Form-only UX; cannot handle conversational multi-turn intent ("move my Friday slot to next Tuesday morning") or spoken voice |
| **Generic LLM Chat Widgets** | Flexible natural language understanding | Prone to hallucinating open times, lacks duplex audio barge-in, no structured tool audit trail or prompt evaluation harness |

---

## 7. MVP Scope vs. Future Enhancements

### MVP Scope (Implemented in Phases 1–7)
- Multi-business profile, service catalog, provider working hours, buffer times, and blackout dates.
- Real-time WebSocket voice & text booking console (`/assistant`) with microphone waveform, barge-in playback cancellation, Web Speech / `edge-tts` / Gemini Live support, and deterministic NLU fallback.
- Atomic slot engine preventing double bookings + Google Calendar API adapter + downloadable RFC 5545 `.ics` calendar invites.
- Full booking lifecycle: `check_availability`, `book_appointment`, `reschedule_appointment`, `cancel_appointment`, `lookup_customer`, `request_human_handoff`.
- Live Human Handoff console (`/admin/handoffs`) with WebSocket queue, claim/takeover, live operator messaging, and resolution.
- Call & Transcript Explorer (`/admin/calls`) with turn-by-turn tool traces, audio/TTS replay, latency metrics, and token/cost telemetry.
- Prompt Versioning & AI Evaluation Runner (`/admin/ai-studio`).
- JWT authentication with RBAC (`OWNER`, `RECEPTIONIST`, `CUSTOMER`) and full admin scheduling console.

### Phase 2 / Future Enhancements (Out of MVP Scope)
- Direct PSTN SIP trunk / Twilio Media Streams telephony bridge for standard phone numbers.
- Multi-language live speech translation (`gemini-3.5-live-translate-preview`) for Spanish/French/Arabic clinics.
- Automated SMS/WhatsApp 24-hour reminder workflows and Stripe no-show deposit holds.
- Semantic RAG ingestion of clinic PDF policy documents (insurance accepted, prep instructions).
