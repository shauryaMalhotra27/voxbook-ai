# VoxBook AI — Deployment Guide

1. Set `DATABASE_URL` to PostgreSQL 16 (`postgresql+asyncpg://user:pass@host:5432/voxbook`) and configure `JWT_SECRET`.
2. Add optional `GEMINI_API_KEY` (`gemini-3.8-live` / `gemini-3.5-flash-lite`) for live voice/text generation; omit for deterministic Sandbox NLU FSM mode.
3. Start via `docker compose up --build` and build `frontend/` with `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_WS_URL` pointing to your API host.
