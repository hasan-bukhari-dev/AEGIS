# Changelog

All notable changes to AEGIS are documented here.

## Unreleased - 1.0.0 release candidate

### Added
- Multi-library controlled-document monitoring and independent trusted baselines.
- First-class add, edit, pause/resume, reset, scan and remove library controls.
- Parser registry for Word, text-based PDF, Excel, PowerPoint, TXT, Markdown and CSV.
- Format-aware evidence locations for pages, worksheets/cells, slides/shapes and text lines.
- OneDrive synchronized-folder detection and local-availability guidance.
- Native Windows installer hooks that safely stop AEGIS Core and Desktop during upgrade/uninstall.

### Improved
- Startup now distinguishes Core availability from workspace-setup failures and retries the local health check.
- Release packaging uses deterministic npm/Cargo locks and produces SHA-256 artifact checksums.
- Library path changes are protected while a trusted baseline is active.

### Validation
- Backend regression/adversarial suite: 55 tests passing in the audited source snapshot.
- Native Windows build and NSIS/MSI packaging completed successfully on a real Windows device.
- Upgrade/reinstall while AEGIS is running has been tested successfully.
- Final mixed-format device QA remains a release gate before the `v1.0.0` Gold tag.

## 1.0.0 - original release-candidate foundation - 2026-08-08

### Added
- SQL-backed monitored libraries, trusted baselines and persistent document identity.
- Real-time filesystem observation plus scheduled/manual reconciliation.
- Verified retained versions and deterministic parsing/diff.
- Exact added/removed/replaced fragments.
- Change inbox, document profiles, version history, compare-any-two versions and universal search.
- Human governance workflow, comments, actions, document lifecycle and change requests.
- Explainable deterministic risk assessment.
- SHA-256 chained audit history.
- Native Intelligence with drill-through analytics and CSV export.
- First-run onboarding, tray integration, Windows notifications, backup/restore, evidence packages and diagnostics.
- Adversarial QA for source outages, ambiguous identity, parser abuse, interrupted operations and backup integrity.
- Release-mode Python sidecar packaging and Tauri Windows build scripts.

### Security
- Hardened backup extraction against traversal/symlink attacks.
- Hardened XML parsing.
- Trusted-state preservation when sources disappear or files become inaccessible.
