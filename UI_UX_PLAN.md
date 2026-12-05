# UI/UX Plan — VoxBook AI

**Project:** `05-ai-voice-booking-assistant` (**VoxBook AI**)

---

## 1. Design Direction & Aesthetic Identity

**Concept:** **"Clinical Studio Precision"** — combining the serene clarity of a modern healthcare/concierge booking studio with crisp real-time audio telemetry for live demos and operators. Rather than generic dark purple AI clichés, VoxBook AI uses deep slate-navy headers, warm porcelain surfaces, emerald confirmation accents, and a responsive acoustic waveform orb that breathes in real time with voice amplitude.

---

## 2. Color Palette & Typography

### Color Tokens
| Token | Hex (Light Mode) | Hex (Dark Voice Studio) | Usage |
|---|---|---|---|
| `--bg-canvas` | `#F8FAFC` | `#0B1120` | Primary page canvas |
| `--bg-surface` | `#FFFFFF` | `#111827` | Cards, transcript feed, modals |
| `--bg-subtle` | `#F1F5F9` | `#1E293B` | Input wells, tool call blocks |
| `--border-default` | `#E2E8F0` | `#334155` | Hairline 1px borders |
| `--text-primary` | `#0F172A` | `#F8FAFC` | Headings & primary copy |
| `--text-secondary` | `#475569` | `#94A3B8` | Metadata, timestamps, subtitles |
| `--brand-primary` | `#0F766E` (Deep Teal) | `#14B8A6` | Primary CTAs, active microphone ring |
| `--accent-amber` | `#D97706` | `#F59E0B` | Human handoff pending badge, warnings |
| `--status-success` | `#059669` | `#10B981` | Confirmed booking card, verified slot |
| `--status-danger` | `#DC2626` | `#EF4444` | Cancellations, high-urgency escalations |

### Typography
- **UI & Headings:** `Plus Jakarta Sans` (clean geometric legibility across numbers and conversational transcripts).
- **Technical / Confirmation Codes / Token Metrics:** `JetBrains Mono` (`tabular-nums` for slot times, `VB-49201`, latencies `142 ms`, and USD costs `$0.0024`).

---

## 3. Responsive Breakpoints & Layout Architecture

| Breakpoint | Width | Layout Adaptation |
|---|---|---|
| **Mobile** | `375px – 767px` | Single-column stack on `/assistant` (Orb + Push-to-Talk sticky bottom bar + scrollable transcript); Admin sidebar collapses into slide-over drawer; table rows switch to stacked summary cards. |
| **Tablet** | `768px – 1279px` | Two-column `/assistant` (Voice Orb top/left, Transcript + Slot Chips right); collapsible compact Admin rail. |
| **Desktop** | `1280px+` | Three-panel Voice Studio (`/assistant`: Business Selector & Orb | Live Transcript & Slot Picker | Real-Time Tool/NLU Inspector Drawer); Full 240px fixed Admin sidebar + multi-column KPI/Calendar workspace. |

---

## 4. Page-by-Page Screen Breakdown

### 4.1 `/` — Product Landing & Vertical Demo Switcher
- Hero with live demo CTA (**"Launch Live Voice Assistant"**) and 3 interactive business preset cards (*Harborview Dental Care*, *Atelier K Salon*, *Northstar Tax & Legal*).
- Architecture & Trust highlights (Zero-hallucination slot locking, Live Human Handoff, Google Calendar / ICS export).

### 4.2 `/assistant` — Live Voice & Chat Booking Console (Core Hero Screen)
- **Top Bar:** Business switcher dropdown, active AI/Audio mode badge (`Gemini Live` / `Web Speech` / `Sandbox NLU`), WebSocket connection status indicator (`Connected · 42ms`).
- **Left Panel (Voice Stage):** Animated **Voice Orb** reflecting mic RMS / TTS speech amplitude; primary **Start Call / Mute / End Call** controls; Push-to-Talk (`Space` shortcut) and **Mode Toggle** (`Microphone` vs `Text Input`); quick **Speak to Human** escalation button.
- **Center Panel (Conversational Feed):** Live streaming transcript bubbles (`USER`, `ASSISTANT`, `HUMAN_AGENT`), inline **Tool Execution Pills** (e.g., `Checked Dr. Maya Lin · 3 slots found`), clickable **Slot Suggestion Chips** (`Thu 2:00 PM · Dr. Lin`), and rich **Booking Confirmation Card** with `VB-49201` code + **Download .ics** button.
- **Right Collapsible Panel (Developer & AI Telemetry Inspector):** Shows active `prompt_version`, extracted NLU slots (`service`, `date`, `window`, `customer`), raw tool JSON, turn latency breakdown, and session token cost.

### 4.3 `/bookings/[slug]` — Public Business Booking Page
- Clean white-label customer page featuring clinic info, service catalog cards, manual slot picker fallback alongside an embedded **"Book by Voice"** floating drawer.

### 4.4 `/admin` — Executive Overview Dashboard
- 4 KPI Cards: *Calls Today*, *AI Booking Conversion %*, *Open Human Handoffs*, *AI Cost / Booked Appt*.
- Area/Bar charts: *Bookings by Channel (Voice vs Chat vs Manual)* and *Daily Call Volume & Containment Rate*.
- Live Upcoming Appointments list + Recent Handoff Alerts.

### 4.5 `/admin/appointments` — Schedule Calendar & Booking Manager
- Provider columns / Day & Week timeline views, status color badges (`CONFIRMED`, `CHECKED_IN`, `CANCELLED`), instant modal to create, reschedule, cancel, or export `.ics`.

### 4.6 `/admin/calls` — Call History & Transcript Explorer
- Filterable table (`channel`, `intent`, `status`, `date range`).
- Slide-over Transcript Viewer displaying every turn, tool call payload, STT confidence score, latency, and cost.

### 4.7 `/admin/handoffs` — Live Receptionist Escalation Desk
- Split-pane live inbox powered by `/ws/handoff/console`:
  - Left: Priority-sorted escalation queue (`EMERGENCY` red, `HIGH` amber, `NORMAL` slate) with wait timer.
  - Right: Full customer transcript, AI-generated handoff summary, **Claim Call** button, live reply composer pushing directly into customer's voice/chat session, and **Resolve & Book** quick modal.

### 4.8 `/admin/services` — Services, Providers, Hours & Calendar Sync
- Tabbed management for Services, Providers & weekly hours/break grids, Blackout Dates, and Google Calendar / Local ICS connection status.

### 4.9 `/admin/ai-studio` — Prompt Versioning, Cost Analytics & AI Eval Runner
- Prompt version list with active badge, Monaco/monospace instruction editor, side-by-side diff, and 1-click **Activate / Rollback**.
- **Run AI Evaluation Suite** button rendering pass/fail table across golden scenarios (slot accuracy, ambiguity resolution, hallucination block rate).
- Token & cost attribution table by model and prompt version.

---

## 5. Reusable Component Catalog & Interaction States

| Component | Key Props / Behavior | Loading / Empty / Error / Success States |
|---|---|---|
| `VoiceOrbVisualizer` | `state: idle \| listening \| thinking \| speaking \| handoff`, `rmsLevel` | Pulse skeleton on WS connect; red warning ring on mic permission denied with 1-click switch to Text mode |
| `LiveTranscriptFeed` | `turns[]`, `interimText`, `onSelectSlot` | Greeting skeleton while session initializes; empty prompt starters (*"Try: Book a cleaning tomorrow afternoon"*) |
| `BookingConfirmationCard` | `confirmationCode`, `icsUrl`, `provider`, `startAt` | Emerald border + checkmark icon + downloadable `.ics` action |
| `HandoffAlertBanner` | `ticketStatus`, `agentName` | Amber pulse while `HANDOFF_PENDING`; Teal live badge once `HANDOFF_ACTIVE` |
| `CalendarTimelineGrid` | `providers[]`, `appointments[]`, `blackouts[]` | Shimmer columns while loading; empty slot placeholder click-to-book |

---

## 6. Accessibility (WCAG 2.1 AA)

- **Full Voice-Optional Parity:** Every voice action (booking, slot selection, cancellation, handoff) is 100% operable via keyboard and text input without requiring a microphone.
- **ARIA Live Regions:** Streaming assistant captions and human agent replies render inside `aria-live="polite"` containers so screen readers announce updates cleanly without cutting off focus.
- **Keyboard Shortcuts:** `Space` (hold or toggle when mic button focused) controls Push-to-Talk; `Esc` stops active TTS playback; visible `2px` focus rings (`outline-offset: 2px`) on all interactive chips and controls.
- **Reduced Motion:** `prefers-reduced-motion: reduce` switches the Voice Orb from scale animations to static ring/color state indicators.
