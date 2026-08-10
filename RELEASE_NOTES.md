# AEGIS 1.0.0 Release Candidate Notes

AEGIS 1.0.0 is the first public release candidate of **Controlled Document Intelligence & Governance**.

## Highlights

- Monitor multiple independent controlled-document libraries.
- Establish explicit trusted baselines and preserve document identity.
- Detect deterministic changes across Word, text-based PDF, Excel, PowerPoint, TXT, Markdown and CSV.
- Retain exact before/after evidence with format-aware locations.
- Review, classify, comment, assign actions and close changes through a controlled workflow.
- Use explainable risk factors rather than black-box scoring.
- Drill from Intelligence metrics to underlying records and evidence.
- Back up the local workspace and export portable evidence packages.
- Monitor locally synchronized OneDrive folders when source files are locally available.

## Validation status

The audited source snapshot passes 55 backend regression/adversarial tests. Native Windows build and installer creation have succeeded on a real Windows system, including upgrade/reinstall while AEGIS is running.

The `v1.0.0` Gold tag is held until the final mixed-format installed-app QA journey, evidence/backup checks, screenshots and final release checksums are complete.

## Known 1.0 boundaries

- No OCR for image-only/scanned PDFs.
- No legacy `.doc`, `.xls` or `.ppt` parser.
- No SharePoint/Graph API integration.
- No multi-user hosted server, SSO or RBAC.
- Advanced Office constructs such as every tracked-change/comment/footnote case are not yet fully normalized.
