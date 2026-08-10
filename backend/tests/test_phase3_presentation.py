from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from aegis_api.db.base import Base
from aegis_api.db.session import get_db
from aegis_api.main import app
from aegis_api.schemas.monitoring import LibraryCreate
from aegis_api.services.monitoring import MonitoringService
from tests.docx_factory import write_docx


def test_phase3_overview_documents_search_and_history(tmp_path: Path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'phase3.db').as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    LocalSession = sessionmaker(bind=engine, expire_on_commit=False)
    root = tmp_path / "library"; root.mkdir()
    write_docx(root / "Policy-01.docx", [("1 Scope", "Heading1"), ("Isolation shall be verified.", None)])
    with LocalSession() as db:
        svc = MonitoringService(db)
        lib = svc.create_library(LibraryCreate(name="Policies", root_path=str(root)))
        svc.create_baseline(lib.library_id, "QA", "Phase 3")
        db.commit()

    def override_db():
        db = LocalSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            overview = client.get("/api/v1/overview")
            assert overview.status_code == 200
            assert overview.json()["protected_documents"] == 1
            docs = client.get("/api/v1/documents?query=Policy")
            assert docs.status_code == 200 and len(docs.json()) == 1
            doc_id = docs.json()[0]["document_id"]
            detail = client.get(f"/api/v1/documents/{doc_id}")
            assert detail.status_code == 200 and detail.json()["library_name"] == "Policies"
            history = client.get(f"/api/v1/documents/{doc_id}/history")
            assert history.status_code == 200 and len(history.json()) == 1
            search = client.get("/api/v1/search?q=Policy")
            assert search.status_code == 200 and search.json()[0]["type"] == "document"
    finally:
        app.dependency_overrides.clear()
