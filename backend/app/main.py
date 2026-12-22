from fastapi import FastAPI

app = FastAPI(title="AI Divide Research Platform", openapi_url="/api/v1/openapi.json")


@app.get("/api/v1/throwaway-drift-check")
def throwaway_drift_check() -> dict[str, str]:
    return {"status": "ok"}
