from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
import traceback
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import structlog

from app.db import models
from app.db.database import engine
from app.logging_config import SAFE_IDENTIFIER, configure_logging, safe_device_id
from app.routes.analytics import router as analytics_router
from app.routes.devices import router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError

logger = structlog.get_logger("netpulse.http")


@asynccontextmanager
async def lifespan(app: FastAPI):
	configure_logging()
	models.Base.metadata.create_all(bind=engine)
	yield


app = FastAPI(title="NetPulse", description="A persistent device-monitoring API.", lifespan=lifespan)
app.include_router(router)
app.include_router(analytics_router)


@app.middleware("http")
async def request_tracing(request: Request, call_next):
	structlog.contextvars.clear_contextvars()
	provided_id = request.headers.get("X-Request-ID", "")
	request_id = provided_id if SAFE_IDENTIFIER.fullmatch(provided_id) else uuid4().hex
	request.state.request_id = request_id
	structlog.contextvars.bind_contextvars(request_id=request_id)
	started = perf_counter()
	status_code = 500
	try:
		response = await call_next(request)
		status_code = response.status_code
		response.headers["X-Request-ID"] = request_id
		return response
	except Exception as error:
		frames = traceback.extract_tb(error.__traceback__)
		stack_trace = [f"{Path(frame.filename).name}:{frame.lineno} in {frame.name}" for frame in frames]
		logger.exception("request_failed", error_type=type(error).__name__, stack_trace=stack_trace, exc_info=False)
		raise
	finally:
		route = request.scope.get("route")
		try:
			logger.info(
				"request_completed",
				method=request.method,
				path=getattr(route, "path", request.url.path),
				status_code=status_code,
				duration_ms=round((perf_counter() - started) * 1000, 3),
			)
		finally:
			structlog.contextvars.clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(request: Request, error: DeviceAlreadyExistsError):
	logger.warning("device_already_exists", error_type=type(error).__name__, device_id=safe_device_id(str(error)))
	return JSONResponse(status_code=409, content={"detail": "Device ID already exists"})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(request: Request, error: DeviceNotFoundError):
	logger.warning("device_not_found", error_type=type(error).__name__, device_id=safe_device_id(str(error)))
	return JSONResponse(status_code=404, content={"detail": "Device not found"})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, error: Exception):
	return JSONResponse(
		status_code=500,
		content={"detail": "Internal Server Error"},
		headers={"X-Request-ID": request.state.request_id},
	)