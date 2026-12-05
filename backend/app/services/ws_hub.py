import secrets
from datetime import UTC, datetime, timedelta

from fastapi import WebSocket


class WebSocketHub:
    """Tracks single-use WS tickets and active voice / receptionist handoff connections."""

    def __init__(self) -> None:
        self._tickets: dict[str, tuple[str, str, datetime]] = {}
        self.voice_sockets: dict[str, set[WebSocket]] = {}
        self.handoff_consoles: dict[str, set[WebSocket]] = {}

    def issue_ticket(self, session_id: str, scope: str = "VOICE_WS") -> str:
        tok = f"wst_{secrets.token_urlsafe(18)}"
        self._tickets[tok] = (session_id, scope, datetime.now(UTC) + timedelta(seconds=60))
        return tok

    def consume_ticket(self, tok: str, expected_session_id: str | None = None) -> tuple[str, str] | None:
        item = self._tickets.pop(tok, None)
        if item is None:
            return None
        session_id, scope, exp = item
        if datetime.now(UTC) > exp:
            return None
        if expected_session_id and session_id != expected_session_id:
            return None
        return session_id, scope

    async def broadcast_to_voice(self, session_id: str, payload: dict) -> None:
        for ws in list(self.voice_sockets.get(session_id, set())):
            try:
                await ws.send_json(payload)
            except RuntimeError:
                self.voice_sockets.get(session_id, set()).discard(ws)

    async def broadcast_to_console(self, business_id: str, payload: dict) -> None:
        for ws in list(self.handoff_consoles.get(business_id, set())):
            try:
                await ws.send_json(payload)
            except RuntimeError:
                self.handoff_consoles.get(business_id, set()).discard(ws)


ws_hub = WebSocketHub()
