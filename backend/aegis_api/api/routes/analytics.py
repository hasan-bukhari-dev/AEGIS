from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from aegis_api.db.session import get_db
from aegis_api.services.analytics import AnalyticsFilters, AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


def filters(
    period: str = Query("30d", pattern="^(7d|30d|90d|365d|all)$"),
    start: str | None = None,
    end: str | None = None,
    library_id: str | None = None,
    document_id: str | None = None,
    owner: str | None = None,
    lifecycle: str | None = None,
    risk: str | None = None,
    workflow_state: str | None = None,
    change_type: str | None = None,
) -> AnalyticsFilters:
    return AnalyticsFilters.from_query(
        period=period, start=start, end=end, library_id=library_id,
        document_id=document_id, owner=owner, lifecycle=lifecycle, risk=risk,
        workflow_state=workflow_state, change_type=change_type,
    )


@router.get("/overview")
def overview(f: AnalyticsFilters = Depends(filters), db: Session = Depends(get_db)):
    return AnalyticsService(db).overview(f)


@router.get("/filters")
def filter_options(db: Session = Depends(get_db)):
    return AnalyticsService(db).filter_options()


@router.get("/records")
def records(
    metric: str | None = None,
    value: str | None = None,
    limit: int = Query(500, ge=1, le=5000),
    f: AnalyticsFilters = Depends(filters),
    db: Session = Depends(get_db),
):
    return AnalyticsService(db).records(f, metric=metric, value=value, limit=limit)


@router.get("/records.csv")
def records_csv(
    metric: str | None = None,
    value: str | None = None,
    f: AnalyticsFilters = Depends(filters),
    db: Session = Depends(get_db),
):
    text = AnalyticsService(db).records_csv(f, metric=metric, value=value)
    return Response(
        content=text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="aegis-intelligence.csv"'},
    )
