import re
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import (
    AIUsageLog,
    Appointment,
    Business,
    CallSession,
    HandoffTicket,
    PromptVersion,
    Provider,
    Service,
    TranscriptTurn,
)
from app.services.slot_engine import (
    book_appointment_atomic,
    find_open_slots,
    resolve_tz,
)


def parse_slot_token(slot_token: str) -> tuple[str, str, datetime] | None:
    parts = slot_token.split("::")
    if len(parts) != 3:
        return None
    prov_id, srv_id, ts_str = parts
    try:
        dt = datetime.strptime(ts_str, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
        return prov_id, srv_id, dt
    except ValueError:
        return None


async def process_voice_turn(
    db: AsyncSession,
    *,
    session: CallSession,
    user_text: str,
    slot_token: str | None = None,
) -> dict:
    t0 = time.perf_counter()
    business = (
        await db.execute(select(Business).where(Business.id == session.business_id))
    ).scalar_one()
    services = list(
        (
            await db.execute(
                select(Service).where(Service.business_id == business.id, Service.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )

    max_idx = (
        await db.execute(
            select(func.coalesce(func.max(TranscriptTurn.turn_index), 0)).where(
                TranscriptTurn.session_id == session.id
            )
        )
    ).scalar_one()
    next_idx = int(max_idx) + 1

    db.add(
        TranscriptTurn(
            session_id=session.id,
            turn_index=next_idx,
            speaker="USER",
            text=user_text,
            stt_confidence=0.97,
        )
    )
    next_idx += 1

    lower = user_text.lower()
    ctx = dict(session.context_json or {})
    tool_events: list[dict] = []
    suggested_slots: list[dict] = []
    confirmation_card: dict | None = None
    handoff_ticket: HandoffTicket | None = None

    # 1. Check urgent or explicit human escalation intent
    if any(
        kw in lower
        for kw in ["human", "receptionist", "real person", "agent", "severe", "bleeding", "swelling", "emergency help"]
    ):
        session.status = "HANDOFF_PENDING"
        session.detected_intent = "HANDOFF"
        existing_ticket = (
            await db.execute(select(HandoffTicket).where(HandoffTicket.session_id == session.id))
        ).scalar_one_or_none()
        if existing_ticket is None:
            urgency = (
                "EMERGENCY"
                if any(w in lower for w in ["severe", "bleeding", "swelling", "emergency"])
                else "HIGH"
            )
            handoff_ticket = HandoffTicket(
                session_id=session.id,
                business_id=business.id,
                reason=f"Caller requested human or urgent escalation: '{user_text[:120]}'",
                urgency=urgency,
                status="OPEN",
                context_snapshot_json={"last_user_text": user_text, "extracted": ctx},
            )
            db.add(handoff_ticket)
            await db.flush()
        else:
            handoff_ticket = existing_ticket

        reply_text = (
            "I'm transferring you directly to our live receptionist desk right now with full context "
            "from our conversation. Someone will join momentarily."
        )
        tool_events.append({"tool": "trigger_human_handoff", "ticket_id": handoff_ticket.id})

    # 2. Check cancellation by code e.g. VB-49201
    elif "cancel" in lower:
        session.detected_intent = "CANCEL"
        code_match = re.search(r"vb-\d{4,6}", lower)
        if code_match:
            code = code_match.group(0).upper()
            appt = (
                await db.execute(
                    select(Appointment).where(
                        Appointment.confirmation_code == code,
                        Appointment.business_id == business.id,
                    )
                )
            ).scalar_one_or_none()
            if appt:
                appt.status = "CANCELLED"
                appt.cancellation_reason = "Cancelled via Voice/Chat assistant"
                reply_text = f"Appointment {code} has been cancelled. Let me know if you'd like to rebook another time."
                tool_events.append({"tool": "cancel_appointment", "code": code, "status": "CANCELLED"})
            else:
                reply_text = f"I could not find an active appointment with code {code}. Please verify the confirmation code."
        else:
            reply_text = "I can help cancel your booking right away. Please share your confirmation code (for example, VB-49201)."

    # 3. Handle slot chip click or explicit confirmation booking
    else:
        session.detected_intent = "BOOK"
        if slot_token:
            ctx["selected_slot_token"] = slot_token

        # Extract service if mentioned
        for srv in services:
            srv_words = [w for w in srv.name.lower().split() if len(w) > 3]
            if srv.name.lower() in lower or any(w in lower for w in srv_words):
                ctx["service_id"] = srv.id
                ctx["service_name"] = srv.name
                break
        if "service_id" not in ctx and services:
            ctx["service_id"] = services[0].id
            ctx["service_name"] = services[0].name

        # Extract date preference (today / tomorrow)
        tz = resolve_tz(business.timezone)
        today_local = datetime.now(tz).date()
        if "tomorrow" in lower:
            ctx["target_date"] = (today_local + timedelta(days=1)).isoformat()
        elif "today" in lower:
            ctx["target_date"] = today_local.isoformat()
        elif "target_date" not in ctx:
            ctx["target_date"] = (today_local + timedelta(days=1)).isoformat()

        if "morning" in lower:
            ctx["window"] = "morning"
        elif "afternoon" in lower:
            ctx["window"] = "afternoon"

        # Extract phone & name from conversational input
        phone_match = re.search(r"(\+?\d[\d\s\-().]{7,}\d)", user_text)
        if phone_match:
            ctx["customer_phone"] = re.sub(r"[^\d+]", "", phone_match.group(1))
        name_match = re.search(r"(?:my name is|i am|this is|for)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", user_text, re.IGNORECASE)
        if name_match and not any(x in name_match.group(1).lower() for x in ["tomorrow", "today", "cleaning", "morning", "afternoon"]):
            ctx["customer_name"] = name_match.group(1).title()

        selected_tok = ctx.get("selected_slot_token")
        if selected_tok and ctx.get("customer_name") and ctx.get("customer_phone"):
            parsed = parse_slot_token(selected_tok)
            srv = next((s for s in services if s.id == (parsed[1] if parsed else ctx["service_id"])), services[0])
            prov = (
                await db.execute(select(Provider).where(Provider.id == parsed[0]))
            ).scalar_one_or_none() if parsed else None

            if parsed and prov:
                appt = await book_appointment_atomic(
                    db,
                    business=business,
                    service=srv,
                    provider=prov,
                    start_at=parsed[2],
                    customer_name=ctx["customer_name"],
                    customer_phone=ctx["customer_phone"],
                    source="AI_VOICE" if session.channel == "VOICE_WS" else "AI_CHAT",
                )
                session.appointment_id = appt.id
                session.status = "COMPLETED"
                confirmation_card = {
                    "appointment_id": appt.id,
                    "confirmation_code": appt.confirmation_code,
                    "service_name": srv.name,
                    "provider_name": prov.name,
                    "start_at": appt.start_at.isoformat(),
                    "ics_url": f"/api/v1/appointments/{appt.id}/ics",
                }
                reply_text = (
                    f"All set, {ctx['customer_name']}! Your {srv.name} with {prov.name} is confirmed. "
                    f"Your confirmation code is {appt.confirmation_code}. You can download your calendar invite below."
                )
                tool_events.append(
                    {
                        "tool": "book_appointment",
                        "confirmation_code": appt.confirmation_code,
                        "provider": prov.name,
                    }
                )
            else:
                reply_text = "That time slot reference expired. Let me check fresh availability for you."
                ctx.pop("selected_slot_token", None)
        elif selected_tok:
            reply_text = (
                "Great choice! To finalize that reservation, please tell me your full name and phone number "
                "(for example: 'My name is Hannah Brooks, phone +15550192834')."
            )
        else:
            srv = next((s for s in services if s.id == ctx["service_id"]), services[0])
            target_dt = datetime.fromisoformat(ctx["target_date"]).date()
            open_slots = await find_open_slots(
                db,
                business=business,
                service=srv,
                target_date=target_dt,
                window=ctx.get("window"),
            )
            suggested_slots = [
                {
                    "slot_token": sl.slot_token,
                    "provider_id": sl.provider_id,
                    "provider_name": sl.provider_name,
                    "service_name": sl.service_name,
                    "local_label": sl.local_label,
                    "start_at": sl.start_at.isoformat(),
                }
                for sl in open_slots[:4]
            ]
            tool_events.append(
                {
                    "tool": "check_availability",
                    "service": srv.name,
                    "date": ctx["target_date"],
                    "slots_found": len(suggested_slots),
                }
            )
            if suggested_slots:
                opts = ", ".join(f"{s['local_label']} with {s['provider_name']}" for s in suggested_slots[:3])
                reply_text = (
                    f"I checked live availability for {srv.name} on {ctx['target_date']}. "
                    f"Open times include {opts}. Tap a time chip or tell me which slot works along with your name and phone number."
                )
            else:
                reply_text = (
                    f"I checked {srv.name} on {ctx['target_date']} and didn't find matching open slots in that window. "
                    f"Would you like to check another day or morning/afternoon?"
                )

    latency_ms = max(6, int((time.perf_counter() - t0) * 1000))
    session.context_json = ctx

    db.add(
        TranscriptTurn(
            session_id=session.id,
            turn_index=next_idx,
            speaker="ASSISTANT",
            text=reply_text,
            tool_name=tool_events[0]["tool"] if tool_events else None,
            tool_result_json={"suggested_slots": suggested_slots, "confirmation_card": confirmation_card},
            latency_ms=latency_ms,
        )
    )

    active_prompt = (
        await db.execute(
            select(PromptVersion).where(
                PromptVersion.business_id == business.id,
                PromptVersion.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()

    settings = get_settings()
    model_used = settings.gemini_text_model if settings.has_live_gemini else "sandbox-booking-fsm"
    in_tok = max(12, len(user_text.split()) * 2 + 45)
    out_tok = max(12, len(reply_text.split()) * 2)
    cost_usd = round((in_tok * 0.0001 + out_tok * 0.0004) / 1000.0, 6) if settings.has_live_gemini else 0.0

    db.add(
        AIUsageLog(
            session_id=session.id,
            business_id=business.id,
            prompt_version_id=active_prompt.id if active_prompt else None,
            provider="GEMINI" if settings.has_live_gemini else "SANDBOX",
            model=model_used,
            input_tokens=in_tok,
            output_tokens=out_tok,
            estimated_cost_usd=cost_usd,
        )
    )
    session.total_cost_usd += cost_usd
    await db.commit()

    return {
        "session_id": session.id,
        "status": session.status,
        "text": reply_text,
        "suggested_slots": suggested_slots,
        "tool_events": tool_events,
        "confirmation_card": confirmation_card,
        "handoff_ticket": {
            "id": handoff_ticket.id,
            "urgency": handoff_ticket.urgency,
            "reason": handoff_ticket.reason,
        }
        if handoff_ticket
        else None,
        "latency_ms": latency_ms,
        "context": ctx,
    }
