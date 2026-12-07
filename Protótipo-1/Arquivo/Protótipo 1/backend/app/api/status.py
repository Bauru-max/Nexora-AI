from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class SystemStatus(BaseModel):
    status: str = "operational"
    product: str = "Nexora AI"
    module: str = "Nexora Discovery"
    version: str = "0.1"
    environment: str = "development"


@router.get("/status", response_model=SystemStatus)
def get_status() -> SystemStatus:
    return SystemStatus()
