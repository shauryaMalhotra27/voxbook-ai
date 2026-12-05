from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.db.models import Appointment, Business, Provider, Service, User
from app.db.session import get_db
from app.routers.auth import get_current_user
from app.services.slot_engine import (
    book_appointment_atomic,
    build_ics_calendar,
    find_open_slots,
)

router = APIRouter(tags=["booking"])


@router.get("/health")
async def health(db: Annotated[AsyncSession, Depends(get_db)]) -> dict:
    await db.execute(text("SELECT 1"))
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "engine": "sqlite" if settings.is_sqlite else "postgresql",
        "ai_mode": "gemini-live" if settings.has_live_gemini else "sandbox-booking-fsm",
    }


@router.get("/businesses")
async def list_businesses(db: Annotated[AsyncSession, Depends(get_db)]) -> list[dict]:
    list_res = list((await db.execute(select(Business).order_by(Business.name.asc()))).scalars().all())
    return [
        {
            "id": b.id,
            "name": b.name,
            "slug": b.slug,
            "vertical": b.vertical,
            "timezone": b.timezone,
            "greeting_text": b.greeting_text,
            "ai_mode": b.ai_mode,
        }
        for b in list_res
    ]


@router.get("/businesses/{slug}")
async def get_business_detail(slug: str, db: Annotated[AsyncSession, Depends(get_db)]) -> dict:
    biz = (await db.execute(select(Business).where(Business.slug == slug))).scalar_one_or_none()
    if biz is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business not found")

    services = list(
        (
            await db.execute(
                select(Service).where(Service.business_id == biz.id, Service.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )
    providers = list(
        (
            await db.execute(
                select(Provider).where(Provider.business_id == biz.id, Provider.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )
    return {
        "id": biz.id,
        "name": biz.name,
        "slug": biz.slug,
        "vertical": biz.vertical,
        "timezone": biz.timezone,
        "greeting_text": biz.greeting_text,
        "services": [
            {
                "id": s.id,
                "name": s.name,
                "description": s.description,
                "duration_minutes": s.duration_minutes,
                "price_cents": s.price_cents,
            }
            for s in services
        ],
        "providers": [
            {"id": p.id, "name": p.name, "specialty": p.specialty} for p in providers
        ],
    }


@router.get("/availability/slots")
async def get_availability(
    db: Annotated[AsyncSession, Depends(get_db)],
    business_slug: Annotated[str, Query()],
    service_id: Annotated[str, Query()],
    target_date: Annotated[date, Query(alias="date")],
    window: Annotated[str | None, Query()] = None,
) -> dict:
    biz = (await db.execute(select(Business).where(Business.slug == business_slug))).scalar_one_or_none()
    srv = (await db.execute(select(Service).where(Service.id == service_id))).scalar_one_or_none()
    if biz is None or srv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business or service not found")

    slots = await find_open_slots(db, business=biz, service=srv, target_date=target_date, window=window)
    return {
        "business_slug": biz.slug,
        "service": {"id": srv.id, "name": srv.name, "duration_minutes": srv.duration_minutes},
        "slots": [
            {
                "slot_token": sl.slot_token,
                "provider_id": sl.provider_id,
                "provider_name": sl.provider_name,
                "start_at": sl.start_at.isoformat(),
                "local_label": sl.local_label,
            }
            for sl in slots
        ],
    }


class BookAppointmentBody(BaseModel):
    business_slug: str
    service_id: str
    provider_id: str
    start_at: datetime
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=6, max_length=32)
    customer_email: str | None = None
    source: str = "WEB_PORTAL"
    notes: str = ""


@router.post("/appointments", status_code=status.HTTP_201_CREATED)
async def create_appointment(
    body: BookAppointmentBody,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    biz = (await db.execute(select(Business).where(Business.slug == body.business_slug))).scalar_one_or_none()
    srv = (await db.execute(select(Service).where(Service.id == body.service_id))).scalar_one_or_none()
    prov = (await db.execute(select(Provider).where(Provider.id == body.provider_id))).scalar_one_or_none()
    if biz is None or srv is None or prov is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking resource not found")

    appt = await book_appointment_atomic(
        db,
        business=biz,
        service=srv,
        provider=prov,
        start_at=body.start_at,
        customer_name=body.customer_name,
        customer_phone=body.customer_phone,
        customer_email=body.customer_email,
        source=body.source,
        notes=body.notes,
    )
    return {
        "id": appt.id,
        "confirmation_code": appt.confirmation_code,
        "status": appt.status,
        "start_at": appt.start_at.isoformat(),
        "end_at": appt.end_at.isoformat(),
        "service_name": srv.name,
        "provider_name": prov.name,
        "ics_download_url": f"/api/v1/appointments/{appt.id}/ics",
    }


@router.get("/appointments")
async def list_appointments(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict]:
    stmt = (
        select(Appointment)
        .options(
            selectinload(Appointment.customer),
            selectinload(Appointment.service),
            selectinload(Appointment.provider),
        )
        .order_by(Appointment.start_at.asc())
    )
    if user.business_id:
        stmt = stmt.where(Appointment.business_id == user.business_id)
    appts = list((await db.execute(stmt)).scalars().all())
    return [
        {
            "id": a.id,
            "confirmation_code": a.confirmation_code,
            "status": a.status,
            "source": a.source,
            "start_at": a.start_at.isoformat(),
            "end_at": a.end_at.isoformat(),
            "customer_name": a.customer.full_name,
            "customer_phone": a.customer.phone,
            "service_name": a.service.name,
            "provider_name": a.provider.name,
            "ics_url": f"/api/v1/appointments/{a.id}/ics",
        }
        for a in appts
    ]


@router.post("/appointments/{appt_id}/cancel")
async def cancel_appointment(
    appt_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    appt = (await db.execute(select(Appointment).where(Appointment.id == appt_id))).scalar_one_or_none()
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
    appt.status = "CANCELLED"
    appt.cancellation_reason = f"Cancelled by {user.full_name}"
    await db.commit()
    return {"id": appt.id, "status": appt.status}


@router.get("/appointments/{appt_id}/ics")
async def download_ics(appt_id: str, db: Annotated[AsyncSession, Depends(get_db)]) -> Response:
    appt = (
        await db.execute(
            select(Appointment)
            .options(selectinload(Appointment.provider), selectinload(Appointment.service))
            .where(Appointment.id == appt_id)
        )
    ).scalar_one_or_none()
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
    biz = (await db.execute(select(Business).where(Business.id == appt.business_id))).scalar_one()
    ics = build_ics_calendar(appt, biz, appt.provider, appt.service)
    return Response(
        content=ics,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="{appt.confirmation_code}.ics"'},
    )
