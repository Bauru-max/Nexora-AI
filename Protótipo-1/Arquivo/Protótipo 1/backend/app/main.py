from fastapi import FastAPI
from pydantic import BaseModel

from app.api.quality import router as quality_router
from app.api.imports import router as imports_router
from app.api.receivables import router as receivables_router
from app.api.records import router as records_router
from app.api.status import router as status_router


class HealthResponse(BaseModel):
    status: str = "ok"


app = FastAPI(title="Nexora AI", version="0.1.0")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


app.include_router(status_router, prefix="/api/v1")
app.include_router(records_router, prefix="/api/v1")

app.include_router(imports_router, prefix="/api/v1")

app.include_router(quality_router, prefix="/api/v1")

app.include_router(receivables_router, prefix="/api/v1")
