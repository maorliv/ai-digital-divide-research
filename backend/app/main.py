from fastapi import FastAPI

from app.core.errors import register_exception_handlers
from app.core.routing import researcher_router

app = FastAPI(title="AI Divide Research Platform", openapi_url="/api/v1/openapi.json")
register_exception_handlers(app)
app.include_router(researcher_router)
