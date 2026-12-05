# Changelog

## v1.0.0 — Initial Commercial Release
- Built FastAPI async backend (`SlotEngine`, RFC 5545 `.ics` exporter, `/ws/voice/{session_id}` duplex WebSocket handler with barge-in & single-use WS tickets, receptionist handoff claim/push/resolve, and prompt versioning).
- Built Next.js 16 Clinical Studio UI (`/`, `/assistant`, `/login`, `/admin`, `/admin/appointments`, `/admin/handoffs`, `/admin/calls`, `/admin/ai-studio`).
- Verified with Ruff (`All checks passed!`), Pytest (slot conflict, `.ics`, HTTP/WS conversational booking & barge-in), `next build`, and live Playwright Chromium E2E test.
