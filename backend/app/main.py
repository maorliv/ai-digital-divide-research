from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.routing import researcher_router
from app.modules.experiments import router as _experiments_router  # noqa: F401  (adds routes)
from app.modules.experiments.errors import register_experiments_error_handlers
from app.modules.participants import router as _participants_router  # noqa: F401  (adds routes)
from app.modules.participants.credentials import ensure_secret_configured
from app.modules.participants.errors import register_participants_error_handlers
from app.modules.runtime.router import router as runtime_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Refuses to start without a valid credential secret outside the test environment.
    ensure_secret_configured(get_settings())
    yield


app = FastAPI(
    title="AI Divide Research Platform", openapi_url="/api/v1/openapi.json", lifespan=lifespan
)
register_exception_handlers(app)
register_experiments_error_handlers(app)
register_participants_error_handlers(app)
app.include_router(researcher_router)
app.include_router(runtime_router)
