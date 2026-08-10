# AEGIS 1.0 User Guide

AEGIS is designed so normal use does not require a terminal, configuration file, SQL, Python, or Power BI.

## First run

1. Open **AEGIS**.
2. Choose **Create Workspace**.
3. Give the workspace a simple name.
4. Select **Add Library** and browse to the folder you want AEGIS to protect.
5. AEGIS discovers supported Word documents and shows any exceptions.
6. Choose **Create Trusted Baseline**.
7. When AEGIS shows **Protection active**, setup is complete.

## Everyday workflow

- **Home** shows protection health and items needing attention.
- **Documents** finds any protected document and its version history.
- **Changes** shows exactly what changed, where, and between which retained versions.
- **Actions** tracks follow-up work.
- **Intelligence** summarizes change activity, risk, governance, owner workload and monitoring health. Every useful number drills back to records.
- **Settings** manages libraries, monitoring, governance defaults, risk rules, notifications, backup and product information.

## Review a change

Open **Changes** and select an event. The default view shows human-readable before/after evidence. Expand **Technical details** only when you need hashes, version IDs or exact coordinates.

You can start a review, classify the change, add a comment, assign a reviewer, accept/reject/defer it, or create an action. AEGIS keeps the deterministic evidence separate from those human decisions.

## Backups

Go to **Settings → Backup** and create an `.aegisbackup`. A backup contains the database, retained versions, semantic snapshots, settings and audit history. Restore validates the backup before replacing live data and requires explicit destructive confirmation.

## Evidence package

From a change event, export an evidence package when you need portable proof. It can contain the previous/current Word versions, exact fragments, audit excerpt, manifest and SHA-256 checksums.

## Troubleshooting

If a library becomes unavailable, AEGIS should report the problem rather than pretend its documents were deleted. Reconnect the drive/share and run **Scan now**. For support diagnostics use **Settings → About → Export diagnostics**; diagnostic bundles intentionally exclude controlled documents.

## Multi-library and file-format support

AEGIS 1.0.0 can protect multiple independent libraries. Each library has its own path, trusted baseline, monitoring state, reconciliation interval, and supported file types. Baselined libraries must be explicitly reset before their path is changed or the library is removed.

Supported controlled-document formats:
- Word: `.docx`, `.docm`
- PDF: `.pdf` when text is extractable; image-only/scanned PDFs are reported as OCR-required
- Excel: `.xlsx`, `.xlsm`
- PowerPoint: `.pptx`, `.pptm`
- Text/data: `.txt`, `.md`, `.csv`

Locally synchronized OneDrive folders are supported as filesystem libraries. For reliable hashing and parsing, controlled files should be kept available locally (for example, using OneDrive's **Always keep on this device** option).
