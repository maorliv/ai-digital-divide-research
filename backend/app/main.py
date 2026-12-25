from fastapi import FastAPI

from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.routing import researcher_router
from app.modules.ai_interaction.errors import register_ai_interaction_error_handlers
from app.modules.ai_interaction.router import router as ai_interaction_router
from app.modules.experiments import router as _experiments_router  # noqa: F401  (adds routes)
from app.modules.experiments.errors import register_experiments_error_handlers
from app.modules.participants import router as _participants_router  # noqa: F401  (adds routes)
from app.modules.participants.errors import register_participants_error_handlers
from app.modules.runtime.router import router as runtime_router


def create_app(settings: Settings | None = None) -> FastAPI:
    # The release scope is read once here; Minimum V1 has no AI interaction route (Spec 04 C2).
    release_scope = (settings or get_settings()).release_scope
    app = FastAPI(title="AI Divide Research Platform", openapi_url="/api/v1/openapi.json")
    register_exception_handlers(app)
    register_experiments_error_handlers(app)
    register_participants_error_handlers(app)
    app.include_router(researcher_router)
    app.include_router(runtime_router)
    if release_scope == "full":
        register_ai_interaction_error_handlers(app)
        app.include_router(ai_interaction_router)
    return app


app = create_app()
