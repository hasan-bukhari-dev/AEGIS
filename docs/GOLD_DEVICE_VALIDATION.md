# AEGIS 1.0.0 — Gold Device Validation

The source release is frozen. The final native gates must be resolved on Windows because they require Microsoft's Windows toolchain, the public npm/Cargo registries, and an actual installed Tauri application.

## One build command

From an x64 Windows release machine with Python 3.12, Node 20+, Rust stable and Microsoft C++ Build Tools:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\build_release_windows.ps1
```

The build script now performs the previously open release gates itself:

1. full Python regression QA;
2. generation of `frontend/package-lock.json` when absent;
3. deterministic `npm ci` install;
4. `npm audit --audit-level=high`;
5. frontend production build;
6. generation of `frontend/src-tauri/Cargo.lock` when absent;
7. locked Cargo fetch;
8. `cargo audit` (installing `cargo-audit` when necessary);
9. PyInstaller freeze of AEGIS Core;
10. Tauri NSIS and MSI builds;
11. normalized installer names;
12. SHA-256 checksums for native artifacts.

A High/Critical npm audit finding, RustSec finding, failed regression test, failed frontend build, missing sidecar, missing NSIS installer or missing MSI causes the build to stop.

## Expected outputs

```text
release/
├── AEGIS-Setup-1.0.0.exe
├── AEGIS-1.0.0-x64.msi
├── package-lock.json
├── Cargo.lock
└── SHA256SUMS.txt
```

## Device run

```powershell
.\scripts\device_gold_qa.ps1 -InstallerPath .\release\AEGIS-Setup-1.0.0.exe
```

This verifies the installer checksum, launches the installer, finds the packaged application when possible, launches it, and probes the packaged AEGIS Core health endpoint. It then prints the mandatory manual Gold user journey.

## Strongest final certification

The final release should additionally be tested on a clean Windows 10/11 VM with **no Python, Node, npm, Rust or Cargo** using:

```powershell
.\scripts\clean_machine_qa.ps1 -InstallerPath .\release\AEGIS-Setup-1.0.0.exe
```

Gold is approved only after the installed application completes the entire baseline → change → review → action → analytics → backup/restore journey without developer tools.
