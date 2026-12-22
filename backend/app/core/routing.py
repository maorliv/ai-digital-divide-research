from fastapi import APIRouter

API_PREFIX = "/api/v1"

# Researcher route area; modules attach their researcher endpoints to this router.
researcher_router = APIRouter(prefix=f"{API_PREFIX}/researcher", tags=["researcher"])
