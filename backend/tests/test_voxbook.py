import os
import tempfile
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from starlette.testclient import TestClient

from app.core.config import get_settings
from app.db.seed import ensure_seed_data
from app.db.session import dispose_engine, get_session_factory, init_db
from app.main import create_app


@pytest.fixture
async def vox_client():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_file = Path(tmpdir) / "test_voxbook.db"
        os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"
        get_settings.cache_clear()
        await dispose_engine()
        await init_db()
        factory = get_session_factory()
        async with factory() as db:
            await ensure_seed_data(db)

        app = create_app()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            yield client, app

        await dispose_engine()


async def test_slots_double_booking_conflict_and_ics_download(vox_client):
    client, _app = vox_client
    biz = (await client.get("/api/v1/businesses/harborview-dental")).json()
    clean_srv = next(s for s in biz["services"] if s["name"] == "Teeth Cleaning")

    from datetime import UTC, datetime, timedelta

    tomorrow = (datetime.now(UTC) + timedelta(days=1)).date().isoformat()
    slots_res = await client.get(
        f"/api/v1/availability/slots?business_slug=harborview-dental&service_id={clean_srv['id']}&date={tomorrow}"
    )
    assert slots_res.status_code == 200
    slots = slots_res.json()["slots"]
    assert len(slots) >= 2
    chosen = slots[0]

    booked = await client.post(
        "/api/v1/appointments",
        json={
            "business_slug": "harborview-dental",
            "service_id": clean_srv["id"],
            "provider_id": chosen["provider_id"],
            "start_at": chosen["start_at"],
            "customer_name": "Sophia Bennett",
            "customer_phone": "+15550179922",
        },
    )
    assert booked.status_code == 201
    code = booked.json()["confirmation_code"]
    assert code.startswith("VB-")

    # Concurrent double booking on same slot MUST fail cleanly with 409 Conflict
    conflict = await client.post(
        "/api/v1/appointments",
        json={
            "business_slug": "harborview-dental",
            "service_id": clean_srv["id"],
            "provider_id": chosen["provider_id"],
            "start_at": chosen["start_at"],
            "customer_name": "Duplicate Caller",
            "customer_phone": "+15550179923",
        },
    )
    assert conflict.status_code == 409

    # Download RFC 5545 .ics calendar file
    ics = await client.get(booked.json()["ics_download_url"])
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text
    assert code in ics.text


async def test_conversational_booking_and_human_handoff(vox_client):
    client, _app = vox_client
    ticket_res = await client.post(
        "/api/v1/auth/ws-ticket",
        json={"business_slug": "harborview-dental", "channel": "VOICE_WS"},
    )
    assert ticket_res.status_code == 200
    session_id = ticket_res.json()["session_id"]

    # Turn 1: check open slots
    turn1 = await client.post(
        f"/api/v1/sessions/{session_id}/turns",
        json={"text": "Book a teeth cleaning tomorrow afternoon please."},
    )
    assert turn1.status_code == 200
    slots = turn1.json()["suggested_slots"]
    assert len(slots) > 0

    # Turn 2: select slot chip + supply name/phone -> confirms appointment + VB code
    turn2 = await client.post(
        f"/api/v1/sessions/{session_id}/turns",
        json={
            "text": "Confirm that slot for Hannah Tester phone +15550123456",
            "slot_token": slots[0]["slot_token"],
        },
    )
    assert turn2.status_code == 200
    card = turn2.json()["confirmation_card"]
    assert card is not None
    assert card["confirmation_code"].startswith("VB-")

    # Emergency escalation session -> triggers handoff ticket -> reception claims & replies
    t_emg = await client.post(
        "/api/v1/auth/ws-ticket",
        json={"business_slug": "harborview-dental", "channel": "VOICE_WS"},
    )
    emg_sid = t_emg.json()["session_id"]
    emg_turn = await client.post(
        f"/api/v1/sessions/{emg_sid}/turns",
        json={"text": "I have severe jaw swelling and bleeding, connect me to a human receptionist!"},
    )
    assert emg_turn.json()["handoff_ticket"]["urgency"] == "EMERGENCY"

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "reception@voxbook.ai", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    hid = emg_turn.json()["handoff_ticket"]["id"]
    claim = await client.post(f"/api/v1/handoffs/{hid}/claim", headers=headers)
    assert claim.status_code == 200
    assert claim.json()["status"] == "CLAIMED"


def test_websocket_duplex_barge_in_and_voice_turn():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_file = Path(tmpdir) / "test_ws_vox.db"
        os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"
        get_settings.cache_clear()
        app = create_app()
        with TestClient(app) as tc:
            ticket_data = tc.post(
                "/api/v1/auth/ws-ticket",
                json={"business_slug": "harborview-dental", "channel": "VOICE_WS"},
            ).json()
            with tc.websocket_connect(ticket_data["ws_url"]) as ws:
                ready = ws.receive_json()
                assert ready["type"] == "session_ready"

                ws.send_json({"type": "interrupt"})
                barge = ws.receive_json()
                assert barge["type"] == "interrupted"

                ws.send_json({"type": "user_text", "text": "Book a teeth cleaning tomorrow"})
                tool_evt = ws.receive_json()
                assert tool_evt["type"] == "tool_status"
                turn_evt = ws.receive_json()
                assert turn_evt["type"] == "assistant_turn"
                assert len(turn_evt["suggested_slots"]) > 0
