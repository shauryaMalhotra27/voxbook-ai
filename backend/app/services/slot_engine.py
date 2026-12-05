import secrets
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Appointment,
    BlackoutDate,
    Business,
    Customer,
    NotificationLog,
    Provider,
    ProviderSchedule,
    ProviderService,
    Service,
)


def resolve_tz(tz_name: str):
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        offsets = {
            "America/New_York": timezone(timedelta(hours=-5)),
            "America/Los_Angeles": timezone(timedelta(hours=-8)),
            "America/Chicago": timezone(timedelta(hours=-6)),
            "UTC": UTC,
        }
        return offsets.get(tz_name, timezone(timedelta(hours=-5)))


@dataclass
class OpenSlot:
    slot_token: str
    provider_id: str
    provider_name: str
    service_id: str
    service_name: str
    start_at: datetime
    end_at: datetime
    local_label: str
    local_iso: str


async def find_open_slots(
    db: AsyncSession,
    *,
    business: Business,
    service: Service,
    target_date: date,
    provider_id: str | None = None,
    window: str | None = None,
) -> list[OpenSlot]:
    tz = resolve_tz(business.timezone)
    dow = target_date.weekday()

    stmt = (
        select(Provider)
        .join(ProviderService, ProviderService.provider_id == Provider.id)
        .where(
            Provider.business_id == business.id,
            Provider.is_active.is_(True),
            ProviderService.service_id == service.id,
        )
    )
    if provider_id:
        stmt = stmt.where(Provider.id == provider_id)
    providers = list((await db.execute(stmt)).scalars().all())
    if not providers:
        return []

    day_start_local = datetime.combine(target_date, time(0, 0), tzinfo=tz)
    day_end_local = day_start_local + timedelta(days=1)
    day_start_utc = day_start_local.astimezone(UTC)
    day_end_utc = day_end_local.astimezone(UTC)

    blackouts = list(
        (
            await db.execute(
                select(BlackoutDate).where(
                    BlackoutDate.business_id == business.id,
                    BlackoutDate.start_at < day_end_utc,
                    BlackoutDate.end_at > day_start_utc,
                )
            )
        )
        .scalars()
        .all()
    )

    slots: list[OpenSlot] = []
    step_mins = max(15, business.slot_step_minutes)
    total_block = timedelta(minutes=service.duration_minutes + service.buffer_minutes)
    service_dur = timedelta(minutes=service.duration_minutes)

    for prov in providers:
        sched = (
            await db.execute(
                select(ProviderSchedule).where(
                    ProviderSchedule.provider_id == prov.id,
                    ProviderSchedule.day_of_week == dow,
                )
            )
        ).scalar_one_or_none()
        if sched is None:
            continue

        sh, sm = (int(x) for x in sched.start_time.split(":"))
        eh, em = (int(x) for x in sched.end_time.split(":"))
        cursor = datetime.combine(target_date, time(sh, sm), tzinfo=tz)
        end_bound = datetime.combine(target_date, time(eh, em), tzinfo=tz)

        break_start_dt = break_end_dt = None
        if sched.break_start and sched.break_end:
            bsh, bsm = (int(x) for x in sched.break_start.split(":"))
            beh, bem = (int(x) for x in sched.break_end.split(":"))
            break_start_dt = datetime.combine(target_date, time(bsh, bsm), tzinfo=tz)
            break_end_dt = datetime.combine(target_date, time(beh, bem), tzinfo=tz)

        existing = list(
            (
                await db.execute(
                    select(Appointment).where(
                        Appointment.provider_id == prov.id,
                        Appointment.status.in_(["CONFIRMED", "CHECKED_IN", "RESCHEDULED"]),
                        Appointment.start_at < day_end_utc,
                        Appointment.buffer_end_at > day_start_utc,
                    )
                )
            )
            .scalars()
            .all()
        )

        now_utc = datetime.now(UTC)

        while cursor + total_block <= end_bound:
            cand_end = cursor + service_dur
            cand_buf_end = cursor + total_block
            cand_utc = cursor.astimezone(UTC)
            cand_buf_utc = cand_buf_end.astimezone(UTC)

            if cand_utc <= now_utc + timedelta(minutes=5):
                cursor += timedelta(minutes=step_mins)
                continue

            if window == "morning" and cursor.hour >= 12:
                cursor += timedelta(minutes=step_mins)
                continue
            if window == "afternoon" and cursor.hour < 12:
                cursor += timedelta(minutes=step_mins)
                continue

            if break_start_dt and break_end_dt and (cursor < break_end_dt and cand_buf_end > break_start_dt):
                cursor += timedelta(minutes=step_mins)
                continue

            is_blackout = False
            for blk in blackouts:
                if blk.provider_id in (None, prov.id):
                    b_start = blk.start_at.replace(tzinfo=UTC) if blk.start_at.tzinfo is None else blk.start_at
                    b_end = blk.end_at.replace(tzinfo=UTC) if blk.end_at.tzinfo is None else blk.end_at
                    if cand_utc < b_end and cand_buf_utc > b_start:
                        is_blackout = True
                        break
            if is_blackout:
                cursor += timedelta(minutes=step_mins)
                continue

            overlaps = False
            for ap in existing:
                ap_start = ap.start_at.replace(tzinfo=UTC) if ap.start_at.tzinfo is None else ap.start_at
                ap_end = ap.buffer_end_at.replace(tzinfo=UTC) if ap.buffer_end_at.tzinfo is None else ap.buffer_end_at
                if cand_utc < ap_end and cand_buf_utc > ap_start:
                    overlaps = True
                    break
            if not overlaps:
                slot_token = (
                    f"{prov.id}::{service.id}::{cand_utc.strftime('%Y%m%dT%H%M%SZ')}"
                )
                slots.append(
                    OpenSlot(
                        slot_token=slot_token,
                        provider_id=prov.id,
                        provider_name=prov.name,
                        service_id=service.id,
                        service_name=service.name,
                        start_at=cand_utc,
                        end_at=cand_end.astimezone(UTC),
                        local_label=cursor.strftime("%a %I:%M %p").lstrip("0"),
                        local_iso=cursor.isoformat(),
                    )
                )

            cursor += timedelta(minutes=step_mins)

    slots.sort(key=lambda s: s.start_at)
    return slots[:8]


async def book_appointment_atomic(
    db: AsyncSession,
    *,
    business: Business,
    service: Service,
    provider: Provider,
    start_at: datetime,
    customer_name: str,
    customer_phone: str,
    customer_email: str | None = None,
    source: str = "AI_VOICE",
    notes: str = "",
) -> Appointment:
    start_utc = start_at.astimezone(UTC) if start_at.tzinfo else start_at.replace(tzinfo=UTC)
    end_utc = start_utc + timedelta(minutes=service.duration_minutes)
    buf_end_utc = end_utc + timedelta(minutes=service.buffer_minutes)

    overlap = (
        await db.execute(
            select(Appointment).where(
                Appointment.provider_id == provider.id,
                Appointment.status.in_(["CONFIRMED", "CHECKED_IN", "RESCHEDULED"]),
                and_(
                    Appointment.start_at < buf_end_utc,
                    Appointment.buffer_end_at > start_utc,
                ),
            )
        )
    ).scalar_one_or_none()

    if overlap is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Requested slot overlaps an existing booking; please choose another open slot.",
        )

    clean_phone = customer_phone.strip() or "+15550100000"
    cust = (
        await db.execute(
            select(Customer).where(
                Customer.business_id == business.id,
                Customer.phone == clean_phone,
            )
        )
    ).scalar_one_or_none()

    if cust is None:
        cust = Customer(
            business_id=business.id,
            full_name=customer_name.strip() or "Walk-In Guest",
            phone=clean_phone,
            email=customer_email,
            preferred_channel="VOICE" if source == "AI_VOICE" else "TEXT",
        )
        db.add(cust)
        await db.flush()

    code = f"VB-{secrets.randbelow(89999) + 10000}"
    appt = Appointment(
        confirmation_code=code,
        business_id=business.id,
        customer_id=cust.id,
        service_id=service.id,
        provider_id=provider.id,
        start_at=start_utc,
        end_at=end_utc,
        buffer_end_at=buf_end_utc,
        status="CONFIRMED",
        source=source,
        notes=notes,
    )
    db.add(appt)
    await db.flush()

    db.add(
        NotificationLog(
            business_id=business.id,
            appointment_id=appt.id,
            recipient=customer_email or clean_phone,
            channel="EMAIL" if customer_email else "SMS",
            event_type="CONFIRMATION",
            subject=f"Appointment Confirmed: {service.name} ({code})",
            body_preview=f"Confirmed with {provider.name} at {start_utc.isoformat()}",
            status="LOGGED_SANDBOX",
        )
    )
    await db.commit()
    await db.refresh(appt)
    return appt


def build_ics_calendar(appt: Appointment, business: Business, provider: Provider, service: Service) -> str:
    start_fmt = appt.start_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    end_fmt = appt.end_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    now_fmt = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//VoxBook AI//Appointment Scheduler//EN",
            "BEGIN:VEVENT",
            f"UID:{appt.id}@voxbook.ai",
            f"DTSTAMP:{now_fmt}",
            f"DTSTART:{start_fmt}",
            f"DTEND:{end_fmt}",
            f"SUMMARY:{service.name} with {provider.name} ({business.name})",
            f"DESCRIPTION:Confirmation Code: {appt.confirmation_code}",
            f"LOCATION:{business.name}",
            "STATUS:CONFIRMED",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
