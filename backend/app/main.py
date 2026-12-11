import asyncio
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api.routes import router
from app.config import Settings
from app.errors import CaptureError
from app.models.schemas import ErrorBody, ErrorResponse

log = logging.getLogger("uvicorn.error").getChild("packet_detective")


def error_response(status: int, code: str, message: str, headers: dict | None = None) -> JSONResponse:
    error = ErrorResponse(error=ErrorBody(code=code, message=message))
    return JSONResponse(status_code=status, content=error.model_dump(), headers=headers)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="Packet Detective API", version="1.0.0",
                  description="Analyze uploaded PCAP and PCAPNG traffic captures.",
                  responses={500: {"model": ErrorResponse}})
    app.state.settings = settings
    app.state.captures = {}
    app.state.upload_slots = asyncio.Semaphore(settings.max_concurrent_uploads)

    app.add_middleware(
        CORSMiddleware, allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"], expose_headers=["Location"],
    )

    @app.exception_handler(CaptureError)
    async def capture_error(request: Request, exc: CaptureError) -> JSONResponse:
        log.info("Capture request rejected code=%s status=%s", exc.code, exc.status)
        return error_response(exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        error = exc.errors()[0]
        field = ".".join(str(item) for item in error["loc"])
        return error_response(422, "validation_error", f"{field}: {error['msg']}")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return error_response(exc.status_code, "http_error", str(exc.detail), exc.headers)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        log.error("Unhandled backend error", exc_info=exc)
        return error_response(500, "internal_error", "An unexpected error occurred.")

    app.include_router(router)
    return app


app = create_app()
