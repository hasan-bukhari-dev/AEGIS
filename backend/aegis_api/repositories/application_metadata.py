from sqlalchemy import select
from sqlalchemy.orm import Session

from aegis_api.models.application_metadata import ApplicationMetadata


class ApplicationMetadataRepository:
    def get(self, db: Session) -> ApplicationMetadata | None:
        return db.scalar(select(ApplicationMetadata).limit(1))

    def create(self, db: Session, *, app_version: str) -> ApplicationMetadata:
        record = ApplicationMetadata(app_version=app_version)
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
