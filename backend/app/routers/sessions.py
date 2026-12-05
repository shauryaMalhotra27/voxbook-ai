from datetime import UTC, datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    AIUsageLog,
    Appointment,
    CallSession,
    HandoffTicket,
    PromptVersion,
    TranscriptTurn,
    User,
)
from app.db.session import get_db, get_session_factory
from app.routers.auth import get_current_user
from app.services.voice_agent import process_voice_turn
from app.services.ws_hub import ws_hub

router = APIRouter(tags=["voice-sessions"])
ws_router = APIRouter(tags=["websockets"])


class TurnBody(BaseModel):
    text: str
    slot_token: str | None = None


class HandoffReplyBody(BaseModel):
    text: str


class CreatePromptBody(BaseModel):
    version_tag: str
    model_name: str = "gemini-3.8-live"
    temperature: float = 0.2
    system_instruction: str


@router.get("/sessions")
async def list_sessions(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict]:
    stmt = (
        select(CallSession)
        .options(selectinload(CallSession.turns))
        .order_by(CallSession.started_at.desc())
    )
    if user.business_id:
        stmt = stmt.where(CallSession.business_id == user.business_id)
    sessions = list((await db.execute(stmt)).scalars().all())
    return [
        {
            "id": s.id,
            "channel": s.channel,
            "status": s.status,
            "detected_intent": s.detected_intent,
            "summary": s.summary,
            "turn_count": len(s.turns),
            "total_cost_usd": round(s.total_cost_usd, 6),
            "started_at": s.started_at.isoformat(),
            "turns": [
                {
                    "id": t.id,
                    "turn_index": t.turn_index,
                    "speaker": t.speaker,
                    "text": t.text,
                    "tool_name": t.tool_name,
                    "latency_ms": t.latency_ms,
                }
                for t in s.turns
            ],
        }
        for s in sessions
    ]


@router.post("/sessions/{session_id}/turns")
async def submit_turn_http(
    session_id: str,
    body: TurnBody,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    sess = (await db.execute(select(CallSession).where(CallSession.id == session_id))).scalar_one_or_none()
    if sess is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    res = await process_voice_turn(db, session=sess, user_text=body.text, slot_token=body.slot_token)
    if res.get("handoff_ticket"):
        await ws_hub.broadcast_to_console(
            sess.business_id,
            {"type": "handoff_created", "ticket": res["handoff_ticket"], "session_id": sess.id},
        )
    return res


@router.get("/handoffs")
async def list_handoffs(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict]:
    stmt = select(HandoffTicket).order_by(HandoffTicket.created_at.desc())
    if user.business_id:
        stmt = stmt.where(HandoffTicket.business_id == user.business_id)
    tickets = list((await db.execute(stmt)).scalars().all())
    return [
        {
            "id": h.id,
            "session_id": h.session_id,
            "reason": h.reason,
            "urgency": h.urgency,
            "status": h.status,
            "context_snapshot": h.context_snapshot_json,
            "created_at": h.created_at.isoformat(),
        }
        for h in tickets
    ]


@router.post("/handoffs/{ticket_id}/claim")
async def claim_handoff(
    ticket_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    ticket = (await db.execute(select(HandoffTicket).where(HandoffTicket.id == ticket_id))).scalar_one_or_none()
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handoff ticket not found")
    ticket.status = "CLAIMED"
    ticket.assigned_agent_id = user.id
    ticket.claimed_at = datetime.now(UTC)

    sess = (await db.execute(select(CallSession).where(CallSession.id == ticket.session_id))).scalar_one_or_none()
    if sess:
        sess.status = "HANDOFF_ACTIVE"
    await db.commit()
    return {"id": ticket.id, "status": ticket.status, "assigned_agent": user.full_name}


@router.post("/handoffs/{ticket_id}/reply")
async def reply_handoff(
    ticket_id: str,
    body: HandoffReplyBody,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    ticket = (await db.execute(select(HandoffTicket).where(HandoffTicket.id == ticket_id))).scalar_one_or_none()
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handoff ticket not found")

    turns = list(
        (await db.execute(select(TranscriptTurn).where(TranscriptTurn.session_id == ticket.session_id)))
        .scalars()
        .all()
    )
    next_idx = (max((t.turn_index for t in turns), default=0)) + 1
    db.add(
        TranscriptTurn(
            session_id=ticket.session_id,
            turn_index=next_idx,
            speaker="HUMAN_AGENT",
            text=body.text,
            latency_ms=10,
        )
    )
    await db.commit()

    payload = {
        "type": "human_agent_message",
        "agent_name": user.full_name,
        "text": body.text,
        "timestamp": datetime.now(UTC).isoformat(),
    }
    await ws_hub.broadcast_to_voice(ticket.session_id, payload)
    return payload


@router.post("/handoffs/{ticket_id}/resolve")
async def resolve_handoff(
    ticket_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    ticket = (await db.execute(select(HandoffTicket).where(HandoffTicket.id == ticket_id))).scalar_one_or_none()
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handoff ticket not found")
    ticket.status = "RESOLVED"
    ticket.resolved_at = datetime.now(UTC)
    await db.commit()
    return {"id": ticket.id, "status": ticket.status}


@router.get("/prompts")
async def list_prompts(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict]:
    stmt = select(PromptVersion).order_by(PromptVersion.created_at.desc())
    if user.business_id:
        stmt = stmt.where(PromptVersion.business_id == user.business_id)
    rows = list((await db.execute(stmt)).scalars().all())
    return [
        {
            "id": p.id,
            "version_tag": p.version_tag,
            "model_name": p.model_name,
            "temperature": p.temperature,
            "system_instruction": p.system_instruction,
            "is_active": p.is_active,
            "created_at": p.created_at.isoformat(),
        }
        for p in rows
    ]


@router.post("/prompts", status_code=status.HTTP_201_CREATED)
async def create_prompt(
    body: CreatePromptBody,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    if not user.business_id:
        raise HTTPException(status_code=400, detail="Business required")
    pv = PromptVersion(
        business_id=user.business_id,
        version_tag=body.version_tag,
        model_name=body.model_name,
        temperature=body.temperature,
        system_instruction=body.system_instruction,
        is_active=False,
    )
    db.add(pv)
    await db.commit()
    await db.refresh(pv)
    return {"id": pv.id, "version_tag": pv.version_tag, "is_active": pv.is_active}


@router.post("/prompts/{prompt_id}/activate")
async def activate_prompt(
    prompt_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    pv = (await db.execute(select(PromptVersion).where(PromptVersion.id == prompt_id))).scalar_one_or_none()
    if pv is None:
        raise HTTPException(status_code=404, detail="Prompt version not found")
    siblings = list(
        (await db.execute(select(PromptVersion).where(PromptVersion.business_id == pv.business_id)))
        .scalars()
        .all()
    )
    for row in siblings:
        row.is_active = row.id == pv.id
    await db.commit()
    return {"id": pv.id, "version_tag": pv.version_tag, "is_active": True}


@router.get("/analytics/overview")
async def get_analytics_overview(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    appts = list((await db.execute(select(Appointment))).scalars().all())
    sessions = list((await db.execute(select(CallSession))).scalars().all())
    handoffs = list((await db.execute(select(HandoffTicket))).scalars().all())
    logs = list((await db.execute(select(AIUsageLog))).scalars().all())

    ai_booked = sum(1 for a in appts if a.source in {"AI_VOICE", "AI_CHAT"})
    open_handoffs = sum(1 for h in handoffs if h.status in {"OPEN", "CLAIMED"})
    total_tokens = sum(u.input_tokens + u.output_tokens for u in logs)
    total_cost = round(sum(u.estimated_cost_usd for u in logs), 6)

    return {
        "total_calls": len(sessions),
        "total_appointments": len(appts),
        "ai_booked_appointments": ai_booked,
        "open_handoffs": open_handoffs,
        "total_ai_tokens": total_tokens,
        "total_ai_cost_usd": total_cost,
        "containment_rate_pct": round(
            ((len(sessions) - len(handoffs)) / max(1, len(sessions))) * 100, 1
        ),
    }


@ws_router.websocket("/ws/voice/{session_id}")
async def voice_ws_endpoint(websocket: WebSocket, session_id: str, ticket: str = "") -> None:
    consumed = ws_hub.consume_ticket(ticket, expected_session_id=session_id)
    if consumed is None:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    ws_hub.voice_sockets.setdefault(session_id, set()).add(websocket)
    factory = get_session_factory()

    try:
        async with factory() as db:
            sess = (
                await db.execute(select(CallSession).where(CallSession.id == session_id))
            ).scalar_one_or_none()
            if sess is None:
                await websocket.close(code=4404)
                return
            await websocket.send_json(
                {
                    "type": "session_ready",
                    "session_id": session_id,
                    "mode": "sandbox-booking-fsm",
                    "prompt_version": "v1.1-clinic-empathetic",
                }
            )

        while True:
            frame = await websocket.receive_json()
            ftype = frame.get("type", "")
            if ftype == "ping":
                await websocket.send_json({"type": "pong", "ts": frame.get("ts")})
                continue
            if ftype == "interrupt":
                await websocket.send_json({"type": "interrupted", "reason": "barge_in"})
                continue

            if ftype in {"user_text", "user_transcript", "select_slot"}:
                text_val = str(frame.get("text") or "Reserve highlighted time slot")
                slot_tok = frame.get("slot_token")
                async with factory() as db:
                    sess = (
                        await db.execute(select(CallSession).where(CallSession.id == session_id))
                    ).scalar_one()
                    await websocket.send_json(
                        {
                            "type": "tool_status",
                            "status": "RUNNING",
                            "summary": "Checking provider schedule availability...",
                        }
                    )
                    res = await process_voice_turn(
                        db,
                        session=sess,
                        user_text=text_val,
                        slot_token=slot_tok,
                    )
                await websocket.send_json({"type": "assistant_turn", **res})
                if res.get("handoff_ticket"):
                    await ws_hub.broadcast_to_console(
                        sess.business_id,
                        {"type": "handoff_created", "ticket": res["handoff_ticket"], "session_id": sess.id},
                    )
    except WebSocketDisconnect:
        pass
    finally:
        ws_hub.voice_sockets.get(session_id, set()).discard(websocket)
