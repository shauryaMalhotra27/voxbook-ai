import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models import (
    Appointment,
    Business,
    CallSession,
    Customer,
    HandoffTicket,
    PromptVersion,
    Provider,
    ProviderSchedule,
    ProviderService,
    Service,
    TranscriptTurn,
    User,
)
from app.db.session import get_session_factory, init_db
from app.services.slot_engine import resolve_tz


async def ensure_seed_data(db: AsyncSession) -> None:
    existing = await db.execute(select(Business).where(Business.slug == "harborview-dental"))
    if existing.scalar_one_or_none() is not None:
        return

    pw = hash_password("Password123!")

    dental = Business(
        name="Harborview Dental Care",
        slug="harborview-dental",
        vertical="CLINIC",
        timezone="America/New_York",
        greeting_text="Hello! Welcome to Harborview Dental Care. How can I help schedule or manage your appointment today?",
        cancellation_notice_hours=12,
        slot_step_minutes=30,
        ai_mode="AUTO",
    )
    salon = Business(
        name="Atelier K Salon",
        slug="atelier-k-salon",
        vertical="SALON",
        timezone="America/New_York",
        greeting_text="Hi there! Welcome to Atelier K Salon. Ready to reserve a haircut or color session?",
        cancellation_notice_hours=12,
        slot_step_minutes=30,
        ai_mode="AUTO",
    )
    tax = Business(
        name="Northstar Tax & Legal",
        slug="northstar-advisory",
        vertical="CONSULTANCY",
        timezone="America/New_York",
        greeting_text="Good day! You've reached Northstar Tax & Legal scheduling desk. Would you like to book a consultation?",
        cancellation_notice_hours=24,
        slot_step_minutes=30,
        ai_mode="AUTO",
    )
    db.add_all([dental, salon, tax])
    await db.flush()

    db.add_all(
        [
            User(business_id=dental.id, email="admin@voxbook.ai", password_hash=pw, full_name="Dr. Elena Vance", role="ADMIN"),
            User(business_id=dental.id, email="reception@voxbook.ai", password_hash=pw, full_name="Samira Patel", role="STAFF"),
            User(business_id=dental.id, email="hannah@example.com", password_hash=pw, full_name="Hannah Brooks", role="CUSTOMER"),
        ]
    )

    # Services & Providers for Harborview Dental
    s_clean = Service(
        business_id=dental.id,
        name="Teeth Cleaning",
        description="Routine preventive prophylaxis & ultrasonic polish",
        duration_minutes=30,
        buffer_minutes=10,
        price_cents=11000,
    )
    s_exam = Service(
        business_id=dental.id,
        name="Comprehensive Exam",
        description="Full oral wellness evaluation & digital imaging",
        duration_minutes=45,
        buffer_minutes=15,
        price_cents=16000,
    )
    s_emerg = Service(
        business_id=dental.id,
        name="Emergency Toothache Visit",
        description="Rapid triage & acute pain relief visit",
        duration_minutes=30,
        buffer_minutes=10,
        price_cents=14000,
    )
    s_cut = Service(
        business_id=salon.id,
        name="Signature Cut & Style",
        description="Tailored precision haircut and blowout",
        duration_minutes=45,
        buffer_minutes=10,
        price_cents=9500,
    )
    s_tax = Service(
        business_id=tax.id,
        name="Executive Tax Strategy Review",
        description="CPA & entity optimization advisory session",
        duration_minutes=45,
        buffer_minutes=15,
        price_cents=25000,
    )
    db.add_all([s_clean, s_exam, s_emerg, s_cut, s_tax])
    await db.flush()

    p_lin = Provider(business_id=dental.id, name="Dr. Maya Lin", specialty="Preventive & Cosmetic Dentistry")
    p_aziz = Provider(business_id=dental.id, name="Dr. Omar Aziz", specialty="Restorative & Urgent Dental Care")
    p_kai = Provider(business_id=salon.id, name="Kai Sorensen", specialty="Master Creative Director")
    p_claire = Provider(business_id=tax.id, name="Claire Dubois, CPA", specialty="Corporate Tax Strategy")
    db.add_all([p_lin, p_aziz, p_kai, p_claire])
    await db.flush()

    db.add_all(
        [
            ProviderService(provider_id=p_lin.id, service_id=s_clean.id),
            ProviderService(provider_id=p_lin.id, service_id=s_exam.id),
            ProviderService(provider_id=p_aziz.id, service_id=s_clean.id),
            ProviderService(provider_id=p_aziz.id, service_id=s_emerg.id),
            ProviderService(provider_id=p_kai.id, service_id=s_cut.id),
            ProviderService(provider_id=p_claire.id, service_id=s_tax.id),
        ]
    )

    # All 7 days active 08:00-19:00 for deterministic testing across any weekday
    for prov in [p_lin, p_aziz, p_kai, p_claire]:
        for dow in range(7):
            db.add(
                ProviderSchedule(
                    provider_id=prov.id,
                    day_of_week=dow,
                    start_time="08:00",
                    end_time="19:00",
                    break_start="12:00",
                    break_end="13:00",
                )
            )

    pv1 = PromptVersion(
        business_id=dental.id,
        version_tag="v1.0-clinic-baseline",
        model_name="gemini-3.8-live",
        temperature=0.3,
        system_instruction="Help patients schedule dental cleanings and exams using verified open slots.",
        is_active=False,
    )
    pv2 = PromptVersion(
        business_id=dental.id,
        version_tag="v1.1-clinic-empathetic",
        model_name="gemini-3.8-live",
        temperature=0.2,
        system_instruction="Respond concisely with warm clinical clarity. Always verify availability via SlotEngine tools before confirming any time, and escalate severe pain or bleeding immediately to reception.",
        is_active=True,
    )
    db.add_all([pv1, pv2])
    await db.flush()

    hannah = Customer(
        business_id=dental.id,
        full_name="Hannah Brooks",
        phone="+15550192834",
        email="hannah@example.com",
        preferred_channel="VOICE",
    )
    daniel = Customer(
        business_id=dental.id,
        full_name="Daniel Cho",
        phone="+15550184422",
        email="daniel.cho@example.com",
        preferred_channel="VOICE",
    )
    db.add_all([hannah, daniel])
    await db.flush()

    tz = resolve_tz(dental.timezone)
    tomorrow_10 = (datetime.now(tz) + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0).astimezone(UTC)
    appt1 = Appointment(
        confirmation_code="VB-49201",
        business_id=dental.id,
        customer_id=hannah.id,
        service_id=s_clean.id,
        provider_id=p_lin.id,
        start_at=tomorrow_10,
        end_at=tomorrow_10 + timedelta(minutes=30),
        buffer_end_at=tomorrow_10 + timedelta(minutes=40),
        status="CONFIRMED",
        source="AI_VOICE",
        notes="Booked via VoxBook Live Voice Studio",
    )
    db.add(appt1)
    await db.flush()

    sess_ok = CallSession(
        business_id=dental.id,
        customer_id=hannah.id,
        appointment_id=appt1.id,
        prompt_version_id=pv2.id,
        channel="VOICE_WS",
        status="COMPLETED",
        detected_intent="BOOK",
        summary="Hannah Brooks booked Teeth Cleaning tomorrow at 10:00 AM with Dr. Maya Lin (VB-49201).",
    )
    sess_handoff = CallSession(
        business_id=dental.id,
        customer_id=daniel.id,
        prompt_version_id=pv2.id,
        channel="VOICE_WS",
        status="HANDOFF_PENDING",
        detected_intent="HANDOFF",
        summary="Caller reported severe tooth pain & gum swelling; escalated to live receptionist queue.",
    )
    db.add_all([sess_ok, sess_handoff])
    await db.flush()

    db.add_all(
        [
            TranscriptTurn(session_id=sess_ok.id, turn_index=1, speaker="USER", text="Book a teeth cleaning tomorrow morning."),
            TranscriptTurn(session_id=sess_ok.id, turn_index=2, speaker="ASSISTANT", text="Confirmed Teeth Cleaning with Dr. Maya Lin (VB-49201).", tool_name="book_appointment"),
            TranscriptTurn(session_id=sess_handoff.id, turn_index=1, speaker="USER", text="I have severe toothache swelling on my lower left jaw, please connect me to a human receptionist."),
            TranscriptTurn(session_id=sess_handoff.id, turn_index=2, speaker="ASSISTANT", text="Transferring to live receptionist desk immediately.", tool_name="trigger_human_handoff"),
            HandoffTicket(
                session_id=sess_handoff.id,
                business_id=dental.id,
                reason="Caller reported severe toothache swelling and requested urgent receptionist assistance.",
                urgency="EMERGENCY",
                status="OPEN",
                context_snapshot_json={"phone": daniel.phone, "caller": daniel.full_name},
            ),
        ]
    )
    await db.commit()


async def seed_cli() -> None:
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        await ensure_seed_data(db)


if __name__ == "__main__":
    asyncio.run(seed_cli())
