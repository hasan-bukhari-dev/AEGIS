from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, Field

class LibraryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    root_path: str = Field(min_length=1)
    source_type: str = "LOCAL_FOLDER"
    extensions: list[str] = [".docx", ".docm", ".pdf", ".xlsx", ".xlsm", ".pptx", ".pptm", ".txt", ".md", ".csv"]
    realtime_enabled: bool = True
    reconciliation_interval_minutes: int = Field(default=360, ge=5, le=10080)

class LibraryUpdate(BaseModel):
    name: str | None = None
    root_path: str | None = None
    extensions: list[str] | None = None
    realtime_enabled: bool | None = None
    reconciliation_interval_minutes: int | None = Field(default=None, ge=5, le=10080)

class BaselineCreate(BaseModel):
    created_by: str = "Local user"
    notes: str | None = None

class LibraryOut(BaseModel):
    library_id: str
    name: str
    source_type: str
    root_path: str
    status: str
    extensions: list[str]
    realtime_enabled: bool
    reconciliation_interval_minutes: int
    is_paused: bool
    created_at: datetime
    last_scan_at: datetime | None
    current_baseline_id: str | None

class DiscoveryItem(BaseModel):
    relative_path: str
    filename: str
    extension: str
    status: str
    sha256: str | None = None
    size_bytes: int | None = None
    error: str | None = None

class DiscoveryPreview(BaseModel):
    library_id: str
    discovered_count: int
    healthy_count: int
    exception_count: int
    items: list[DiscoveryItem]

class HealthSummary(BaseModel):
    library_id: str
    library_name: str
    status: str
    documents_monitored: int
    healthy: int
    inaccessible: int
    missing: int
    unsupported: int
    errors: int
    coverage_percent: float
    last_scan_at: datetime | None
