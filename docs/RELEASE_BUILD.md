# AEGIS 1.0 Windows Release Build

## Required build host

Use Windows 10/11 x64 with Python 3.12+, Node 20+, npm, Rust stable/MSVC target, Microsoft C++ Build Tools and WebView2. Internet access is needed for first dependency installation and the WebView2 bootstrapper unless your organization provides an internal mirror.

## One-command release build

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\build_release_windows.ps1
```

The script:

1. creates a clean Python venv;
2. installs development/release dependencies including PyInstaller;
3. runs the Phase 8 QA suite;
4. installs/audits/builds the React frontend;
5. freezes AEGIS Core into `aegis-core.exe`;
6. renames the sidecar using the Tauri target-triple convention;
7. builds NSIS and MSI Tauri bundles;
8. copies installers to `release/`.

Tauri's documented external-binary mechanism is used so the installed application can launch the packaged Python backend without requiring Python on the user's machine.

## Expected outputs

Typical Tauri output locations:

```text
frontend/src-tauri/target/release/bundle/nsis/*-setup.exe
frontend/src-tauri/target/release/bundle/msi/*.msi
release/
```

Rename the final approved NSIS artifact to `AEGIS-Setup-1.0.0.exe` for GitHub publication if the generated filename differs.

## Clean-machine gate

On a Windows VM with **no Python, Node, Rust or developer dependencies**:

1. Install AEGIS.
2. Launch it; confirm AEGIS Core becomes online automatically.
3. Select `sample-library/controlled` and create a trusted baseline.
4. Use one scenario from `sample-library/scenarios` to modify a controlled document.
5. Scan/detect and open exact Change Review.
6. Create/review an action.
7. Open Intelligence and drill back to the event.
8. Create an `.aegisbackup`.
9. Close/reopen AEGIS and verify state.
10. Uninstall/reinstall and verify documented data-retention behavior.

No Gold release is allowed if this journey fails.
