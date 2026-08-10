# Security Policy

## Supported version

Security fixes are targeted at the latest AEGIS 1.x release.

## Reporting a vulnerability

Do not open a public issue containing an exploit, secret, or private controlled document. Use the repository's private security advisory/reporting channel when enabled. Include reproduction steps, affected version and impact, but remove confidential document content.

## Security design

- Local API binds to loopback (`127.0.0.1`) by default.
- SQLAlchemy parameterization is used instead of concatenating untrusted SQL.
- DOCX XML parsing uses hardened XML parsing.
- Backup restore validates archive members and checksums before replacing live data.
- Controlled document versions are never included in diagnostic bundles unless explicitly exported as evidence.
- Audit history is SHA-256 chained to reveal modification of prior events.
- AEGIS treats temporary source unavailability as uncertainty, not deletion.

## Release security gates

Public releases should run Python tests, `npm audit`, Rust dependency auditing (`cargo audit` where available), secret scanning, the Windows installer smoke test and a clean-machine test before release signing/publication.
