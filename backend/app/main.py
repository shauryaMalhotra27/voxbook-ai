from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.db.seed import ensure_seed_data
from app.db.session import get_session_factory, init_db
from app.routers import auth, booking, sessions


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        await ensure_seed_data(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="VoxBook AI Voice Booking API",
        version="1.0.0",
        description="Real-Time WebSocket Voice/Chat Scheduling Engine & Human Handoff",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            settings.frontend_url,
            "http://localhost:3005",
            "http://127.0.0.1:3005",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(booking.router, prefix="/api/v1")
    app.include_router(sessions.router, prefix="/api/v1")
    app.include_router(sessions.ws_router)
    return app


app = create_app()
