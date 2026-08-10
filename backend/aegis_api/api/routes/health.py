from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from aegis_api.db.session import get_db
from aegis_api.services.health import HealthService

router = APIRouter(prefix="/health", tags=["health"])
service = HealthService()


@router.get("")
def health(db: Session = Depends(get_db)) -> dict:
    return service.status(db)
