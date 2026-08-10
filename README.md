<p align="center">
  <img src="docs/assets/aegis-logo.png" width="180" alt="AEGIS logo" />
</p>

<h1 align="center">AEGIS</h1>
<p align="center"><strong>Controlled Document Intelligence & Governance</strong></p>
<p align="center"><em>Detect. Understand. Govern. Prove.</em></p>

<p align="center">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows-0078D4?logo=windows11&logoColor=white">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white">
  <img alt="Tauri" src="https://img.shields.io/badge/Tauri-2-24C8DB?logo=tauri&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=111">
  <img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-5C2D91">
</p>

AEGIS is a local-first Windows desktop application for controlled documents. It watches one or more document libraries, establishes a trusted baseline, preserves retained versions, detects exact deterministic changes, routes those changes through a governance workflow, and turns the resulting evidence into searchable operational intelligence.

**No AI is required to decide whether a document changed.** The evidence layer is deterministic; people remain responsible for governance decisions.

> **Release status:** the repository is the AEGIS 1.0.0 release candidate. Source QA and native Windows build/installer testing are passing. Final multi-format device QA and release packaging are completed before the `v1.0.0` Gold tag is published.

---

## Why AEGIS exists

A controlled-document system should be able to answer five questions without guesswork:

| Question | AEGIS |
|---|---|
| **What changed?** | Exact retained before/after evidence |
| **Where did it change?** | Format-aware locations: clause, page, cell, slide, line |
| **Does it matter?** | Explainable deterministic risk rules |
| **Who reviewed it?** | Review, decisions, comments, actions and ownership |
| **Can we prove it later?** | SHA-256 version integrity and chained audit history |

AEGIS is built around a strict separation:

> **Evidence is deterministic. Governance is human.**

The monitoring engine establishes what objectively changed. Reviewers decide what that change means and what should happen next.

---

## What it does

### Watch
- Monitor multiple independent local, network or locally synchronized OneDrive libraries
- Create an explicit trusted baseline
- Combine real-time filesystem observation with full reconciliation scans
- Preserve document identity across safe rename/move scenarios
- Refuse to invent deletions when a source disappears or becomes unavailable

### Diff
- Retain immutable source versions with SHA-256 verification
- Parse supported document formats into deterministic evidence
- Report additions, removals and replacements
- Attach human-readable locations to evidence

### Govern
- Review and classify detected changes
- Record comments and decisions
- Create and track actions
- Preserve document lifecycle and governance history
- Maintain an append-only, hash-chained audit trail

### Understand
- Search documents and changes
- Drill from dashboards to the exact underlying record
- Track risk, workflow, overdue actions and monitoring health
- Export evidence packages and CSV analytics

---

## Supported formats

| Format | Extensions | Evidence location |
|---|---|---|
| **Word** | `.docx`, `.docm` | heading / clause / paragraph / table |
| **PDF** | `.pdf` | page |
| **Excel** | `.xlsx`, `.xlsm` | worksheet / cell |
| **PowerPoint** | `.pptx`, `.pptm` | slide / shape |
| **Text** | `.txt`, `.md` | line |
| **CSV** | `.csv` | row / cell |

Text-based PDFs are supported. Image-only/scanned PDFs are identified as requiring OCR rather than being treated as valid text evidence.

Legacy binary Office formats (`.doc`, `.xls`, `.ppt`) are not part of the 1.0 scope.

---

## How it works

<p align="center">
  <img src="docs/assets/architecture.svg" width="880" alt="AEGIS architecture" />
</p>

```text
Controlled libraries
        │
        ▼
   AEGIS Watch
real-time + reconciliation
        │
        ▼
trusted identity + SHA-256
        │
        ▼
 retained version store
        │
        ▼
 parser registry
Word · PDF · Excel · PowerPoint · Text
        │
        ▼
 deterministic Diff
        │
        ▼
governance + audit + analytics
        │
        ▼
 FastAPI AEGIS Core
        │
        ▼
React + TypeScript + Tauri
```

AEGIS is local-first. Runtime databases, retained versions, backups and logs live in the user's local AEGIS data directory rather than in the source repository.

---

## Quick start

### End users

The public Windows installer will be published under **Releases** after the 1.0.0 Gold gate is complete.

Once installed:

1. Open AEGIS and create a workspace.
2. Add one or more controlled-document folders.
3. Review discovery and create the trusted baseline.
4. Work with those files normally.
5. AEGIS records eligible saved changes automatically; **Scan now** provides reconciliation on demand.
6. Open **Changes** for exact evidence and governance.
7. Open **Intelligence** for monitoring, risk and workflow visibility.

A synthetic demonstration library is included in [`sample-library/`](sample-library/README.md).

### OneDrive

Locally synchronized OneDrive folders can be monitored like normal filesystem libraries. For reliable hashing and parsing, keep controlled files locally available — for example with **Always keep on this device**.

Cloud-only placeholders are not treated as reliable source content.

---

## Develop locally

### Requirements

- Python 3.12+
- Node.js 20+
- Rust stable
- Windows WebView2
- Microsoft C++ Build Tools for native Windows packaging

### Setup

```powershell
git clone https://github.com/glitchmatrix-jpg/AEGIS.git
cd AEGIS

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements-dev.lock
python -m pip install -e . --no-deps

cd frontend
npm ci
cd ..

python scripts/init_db.py
python scripts/dev.py
```

---

## Test

Backend and adversarial regression suite:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Public-release QA:

```powershell
.\.venv\Scripts\python.exe scripts\qa_release.py
```

Performance benchmark:

```powershell
.\.venv\Scripts\python.exe scripts\benchmark_release.py
```

The test suite covers normal monitoring plus source disappearance, ambiguous identity, parser failures, backup traversal, audit tampering, governance, analytics and the full detect → govern → analyze journey.

---

## Build the Windows application

On an x64 Windows build machine:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\build_release_windows.ps1
```

The release build:

1. installs the locked Python runtime dependencies;
2. runs source/public-release QA;
3. runs `npm ci`, frontend build and npm audit;
4. validates the locked Rust dependency graph;
5. packages FastAPI as the `aegis-core` PyInstaller sidecar;
6. builds the Tauri NSIS and MSI bundles;
7. writes SHA-256 checksums for the release artifacts.

The recommended end-user package is the NSIS installer:

```text
release\AEGIS-Setup-1.0.0.exe
```

See [`docs/RELEASE_BUILD.md`](docs/RELEASE_BUILD.md).

---

## Safety model

AEGIS follows four priorities:

**Correctness → Traceability → Reliability → Performance**

If AEGIS cannot establish trustworthy evidence, it reports uncertainty instead of fabricating state.

> AEGIS may temporarily fail to observe a change. It must never fabricate one.

Examples:
- a disconnected library is an availability failure, not “every document was deleted”;
- an unreadable file becomes a monitoring exception, not invented content;
- ambiguous rename/move identity is not guessed;
- a baseline cannot be silently replaced or removed.

---

## Privacy and security

AEGIS is designed as a local-first desktop application. It does not require a hosted database or cloud document service to perform monitoring and diffing.

Security-relevant design includes:
- SHA-256 version verification
- hash-chained audit events
- hardened backup extraction
- defensive XML parsing
- explicit baseline reset semantics
- localhost-only AEGIS Core binding
- generated runtime databases, logs, backups and version stores excluded from Git

See [`SECURITY.md`](SECURITY.md) for the security policy.

---

## Repository map

```text
backend/                 FastAPI Core, monitoring, parsers, governance, analytics
frontend/src/            React desktop UI
frontend/src-tauri/      Tauri shell, tray, sidecar lifecycle, installer hooks
backend/tests/           regression + adversarial tests
backend/alembic/         database migrations
sample-library/          synthetic demonstration documents
scripts/                 development, QA, benchmark and Windows release automation
docs/                    architecture, QA, performance and release documentation
installer/               PyInstaller sidecar specification
```

---

## Current 1.0 limitations

AEGIS 1.0 does not provide:
- SharePoint/Graph API integration
- server-hosted multi-user collaboration
- SSO/RBAC
- OCR for scanned PDFs
- semantic/AI-generated evidence detection
- legacy `.doc`, `.xls` or `.ppt` parsing
- complete extraction of every advanced Office object such as all tracked changes, comments and footnotes

These are intentionally separate from the deterministic 1.0 evidence core.

---

## Documentation

- [User Guide](USER_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [QA Report](docs/QA_REPORT.md)
- [Performance](docs/PERFORMANCE.md)
- [Release Build](docs/RELEASE_BUILD.md)
- [Security](SECURITY.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

---

## Contributing

Issues and focused pull requests are welcome. Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) before making substantial changes.

For bugs, include the AEGIS version, reproduction steps, expected behavior and whether the monitored source is local, networked or OneDrive-synchronized. Do **not** attach confidential controlled documents.

---

## License

Licensed under the [Apache License 2.0](LICENSE).

<p align="center">
  <strong>AEGIS</strong><br/>
  <sub>Detect. Understand. Govern. Prove.</sub>
</p>
