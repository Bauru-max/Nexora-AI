from fastapi import FastAPI
from pydantic import BaseModel

from app.api.status import router


class HealthResponse(BaseModel):
    status: str = "ok"


app = FastAPI(title="Nexora AI", version="0.1.0")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


app.include_router(router, prefix="/api/v1")
