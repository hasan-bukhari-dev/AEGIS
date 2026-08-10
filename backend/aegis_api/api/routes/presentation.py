from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from aegis_api.core.errors import AegisError
from aegis_api.db.session import get_db
from aegis_api.services.presentation import PresentationService

router = APIRouter(tags=["presentation"])


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    return PresentationService(db).overview()


@router.get("/documents")
def documents(
    query: str | None = None,
    status: str | None = None,
    library_id: str | None = None,
    db: Session = Depends(get_db),
):
    return PresentationService(db).documents(query=query, status=status, library_id=library_id)


@router.get("/documents/{document_id}")
def document_detail(document_id: str, db: Session = Depends(get_db)):
    result = PresentationService(db).document_detail(document_id)
    if not result:
        raise AegisError("DOCUMENT_NOT_FOUND", "Document not found.", 404)
    return result


@router.get("/documents/{document_id}/history")
def document_history(document_id: str, db: Session = Depends(get_db)):
    service = PresentationService(db)
    if not service.document_detail(document_id):
        raise AegisError("DOCUMENT_NOT_FOUND", "Document not found.", 404)
    return service.version_history(document_id)


@router.get("/search")
def search(q: str = Query(min_length=1, max_length=200), limit: int = Query(20, ge=1, le=50), db: Session = Depends(get_db)):
    return PresentationService(db).search(q, limit=limit)
