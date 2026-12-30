import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.database import Base, engine
from app.routes import auth, banking
from app.utils.exceptions import BankingException

logger = logging.getLogger(__name__)


def _allowed_origins() -> list[str]:
    configured = os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    )
    origins = [origin.strip() for origin in configured.split(",") if origin.strip()]
    if "*" in origins and len(origins) > 1:
        raise RuntimeError("ALLOWED_ORIGINS cannot combine '*' with explicit origins")
    return origins


def create_app(initialize_schema: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if initialize_schema:
            Base.metadata.create_all(bind=engine)
        yield

    application = FastAPI(
        title="Enterprise Banking API",
        description="REST API for accounts, transfers, and ledger-backed reporting",
        version="1.1.0",
        lifespan=lifespan,
    )

    origins = _allowed_origins()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    )

    application.include_router(auth.router)
    application.include_router(banking.router)

    @application.exception_handler(BankingException)
    async def banking_exception_handler(
        _request: Request, exc: BankingException
    ) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @application.exception_handler(HTTPException)
    async def http_exception_handler(
        _request: Request, exc: HTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=exc.headers,
        )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "loc": list(error["loc"]),
                "msg": error["msg"],
                "type": error["type"],
            }
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    @application.exception_handler(Exception)
    async def unexpected_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error("Unhandled API exception (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    @application.get("/")
    async def root() -> dict[str, object]:
        return {
            "message": "Welcome to Enterprise Banking API",
            "version": "1.1.0",
            "endpoints": {"auth": "/api/auth", "banking": "/api/banking"},
        }

    @application.get("/health")
    async def health_check() -> dict[str, str]:
        return {
            "status": "healthy",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
