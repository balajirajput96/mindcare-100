"""FastAPI application entry point for MindCare ₹100."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import FIXED_SESSION_PRICE_INR, Settings, load_settings
from .database import init_db
from .routes_auth import router as auth_router
from .routes_bookings import router as bookings_router
from .routes_therapists import router as therapists_router
from .routes_web import router as web_router


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    settings = custom_settings or load_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        init_db(app_instance.state.settings.db_path)
        yield

    application = FastAPI(
        title=settings.app_name,
        description="Online Psychologist & Therapist Platform with Fixed ₹100 Consultation Sessions.",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.state.settings = settings
    init_db(settings.db_path)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health", tags=["Health"])
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "session_price_inr": FIXED_SESSION_PRICE_INR,
            "payment_mode": "razorpay" if settings.is_razorpay_enabled else "demo",
        }

    application.include_router(auth_router)
    application.include_router(therapists_router)
    application.include_router(bookings_router)
    application.include_router(web_router)
    return application


app = create_app()
