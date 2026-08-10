# AEGIS 1.0 Release-Candidate Performance

Synthetic benchmark executed in the build environment on 2026-08-08. These are engineering indicators, not a Windows production SLA.

## Analytics / database scale

- 5,000 documents
- 50,000 change events
- 500,000 exact fragments
- SQLite database: ~248.2 MB
- Intelligence overview: **2.486 s**
- literal global search: **0.004 s**
- document detail: **0.005 s**
- peak benchmark process RSS: **~370 MB**

## Filesystem scale

- 1,000 actual synthetic DOCX files
- initial trusted baseline: **2.041 s**
- no-change reconciliation: **0.299 s**

The native Windows release should repeat these benchmarks because filesystem and WebView behavior differ by machine, storage, OneDrive/network configuration and antivirus policy.
