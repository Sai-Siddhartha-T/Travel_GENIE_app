"""Travel-Genie FastAPI application entrypoint."""

import asyncio
import sys
from contextlib import asynccontextmanager

if sys.platform == "win32":
    # psycopg async cannot run on the Proactor event loop.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import FastAPI  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.api.errors import (  # noqa: E402
    AppError,
    app_error_handler,
    unhandled_error_handler,
    validation_error_handler,
)
from app.api.middleware import RequestContextMiddleware  # noqa: E402
from app.api.a2a_routes import a2a_router  # noqa: E402
from app.api.observability_routes import observability_router  # noqa: E402
from app.api.platform_routes import platform_router  # noqa: E402
from app.api.routes import router  # noqa: E402
from app.core.config import settings, validate_production_settings  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.core.observability import configure_tracing  # noqa: E402
from app.db.engine import async_engine, sync_engine  # noqa: E402
from app.workflows.runtime import WorkflowRuntime  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(settings.log_level)
    validate_production_settings()
    configure_tracing()
    runtime = WorkflowRuntime()
    try:
        await runtime.start()
        app.state.workflow_runtime = runtime
        # Resume durable work before serving requests.
        await runtime.reconcile_workflows()
        yield
    finally:
        app.state.workflow_runtime = None
        try:
            await runtime.stop()
        finally:
            try:
                await async_engine.dispose()
            finally:
                sync_engine.dispose()


app = FastAPI(
    title="Travel-Genie API",
    version="0.1.0",
    description="Domestic India trip planning with LangGraph + bounded AutoGen.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestContextMiddleware)
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)
app.include_router(router)
app.include_router(platform_router)
app.include_router(a2a_router)
app.include_router(observability_router)
