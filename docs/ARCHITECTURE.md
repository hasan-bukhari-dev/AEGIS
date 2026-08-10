# AEGIS 1.0 Architecture

## Design principles

1. **Evidence is deterministic.** AI is not required to detect a change.
2. **Evidence is separate from governance.** Human decisions cannot rewrite what the diff engine observed.
3. **Trusted state wins.** Inaccessible or uncertain observations do not overwrite the last known-good state.
4. **Paths are locations, not identity.** Documents and versions have immutable UUIDs.
5. **Reconciliation is truth.** Real-time filesystem events provide responsiveness; scheduled reconciliation repairs missed observations.
6. **Local-first simplicity.** AEGIS Desktop uses SQLite and a bundled backend sidecar; users install one Windows application.

## Runtime topology

```mermaid
flowchart TD
    SRC[Controlled folders / network shares] --> WATCH[AEGIS Watch]
    WATCH --> ID[Identity + SHA-256]
    ID --> STORE[Retained Version Store]
    STORE --> PARSE[OOXML Semantic Parser]
    PARSE --> DIFF[Deterministic Diff]
    DIFF --> DB[(SQLite)]
    DB --> GOV[Review + Governance + Audit]
    DB --> INTEL[Analytics + Search]
    GOV --> API[FastAPI AEGIS Core]
    INTEL --> API
    API --> UI[React + TypeScript]
    UI --> TAURI[Tauri Windows Desktop]
```

## Desktop packaging

Release builds package FastAPI and all Python dependencies into `aegis-core.exe` using PyInstaller. Tauri bundles that executable as an external sidecar and starts it on application startup. The API binds to `127.0.0.1:8765` only. End users therefore do not install Python or run a separate service. Tauri produces the Windows NSIS/WiX installers.

## Persistence

SQLite stores metadata, workflow, risk, analytics and audit records. Original controlled document versions remain filesystem objects under the AEGIS data directory, referenced by SQL metadata and verified with SHA-256. Alembic owns database schema evolution. SQLAlchemy keeps the application portable toward PostgreSQL for a future Server edition.

## Evidence pipeline

1. Reconciliation reads a supported source file.
2. A verified copy is retained.
3. A semantic snapshot is parsed from that immutable retained copy.
4. The snapshot is compared against the last trusted version.
5. Exact `ADDED`, `REMOVED`, and `REPLACED` fragments are stored with clause/table/word/character coordinates and context.
6. Metadata-only or non-content changes create event types without fabricated text fragments.

## Governance

Change-event state is independent from document lifecycle and monitoring health. Workflow transitions are validated and recorded. Reviews, comments, classifications, actions and requests are human governance objects. Deterministic risk rules store both score and contributing factors. Audit events are append-only in normal operation and SHA-256 chained for tamper detection.

## Major modules

- `monitoring.py` — discovery, baselines, reconciliation, identity and health.
- `versioning.py` — retained versions and change-event orchestration.
- `docx_parser.py` — deterministic OOXML semantic extraction.
- `diff_engine.py` — exact fragment comparison.
- `governance.py` — review workflow, actions and document governance.
- `risk.py` — explainable deterministic risk.
- `audit.py` — tamper-evident audit history.
- `analytics.py` — centralized metrics and drill-through.
- `experience.py` — onboarding, backup, restore, notifications and diagnostics.
