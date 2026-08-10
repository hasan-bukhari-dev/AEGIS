param(
  [Parameter(Mandatory=$true)][string]$InstallerPath,
  [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$InstallerPath = (Resolve-Path $InstallerPath).Path

if ($env:OS -ne "Windows_NT") {
  throw "Run this on Windows."
}

Write-Host "AEGIS 1.0.0 - DEVICE GOLD VALIDATION" -ForegroundColor Green
Write-Host "This validates the native package on this Windows device." -ForegroundColor Yellow

# ------------------------------------------------------------
# Verify installer checksum
# ------------------------------------------------------------

$ReleaseDir = Split-Path $InstallerPath -Parent
$Checksums = Join-Path $ReleaseDir "SHA256SUMS.txt"

if (Test-Path $Checksums) {
  $installerName = Split-Path $InstallerPath -Leaf

  $expectedLine = Get-Content $Checksums |
    Where-Object { $_ -match ([regex]::Escape($installerName) + '$') } |
    Select-Object -First 1

  if ($expectedLine) {
    $expected = ($expectedLine -split '\s+')[0].ToLower()
    $actual = (Get-FileHash $InstallerPath -Algorithm SHA256).Hash.ToLower()

    if ($expected -ne $actual) {
      throw "Installer SHA-256 mismatch."
    }

    Write-Host "PASS: installer checksum verified" -ForegroundColor Green
  }
  else {
    Write-Warning "Installer was not found in SHA256SUMS.txt."
  }
}
else {
  Write-Warning "SHA256SUMS.txt was not found beside the installer."
}

# ------------------------------------------------------------
# Install
# ------------------------------------------------------------

if (-not $SkipInstall) {
  Write-Host "Launching installer..." -ForegroundColor Cyan

  $process = Start-Process `
    -FilePath $InstallerPath `
    -Wait `
    -PassThru

  if ($process.ExitCode -ne 0) {
    throw "Installer exited with code $($process.ExitCode)."
  }
}

# ------------------------------------------------------------
# Locate installed desktop executable
# ------------------------------------------------------------

$candidates = @(
  "$env:LOCALAPPDATA\Programs\AEGIS\AEGIS.exe",
  "$env:LOCALAPPDATA\Programs\AEGIS\aegis-desktop.exe",
  "$env:LOCALAPPDATA\AEGIS\AEGIS.exe",
  "$env:LOCALAPPDATA\AEGIS\aegis-desktop.exe",
  "$env:ProgramFiles\AEGIS\AEGIS.exe",
  "$env:ProgramFiles\AEGIS\aegis-desktop.exe"
)

$AppExe = $candidates |
  Where-Object { Test-Path $_ } |
  Select-Object -First 1

if (-not $AppExe) {
  $searchRoots = @(
    "$env:LOCALAPPDATA\Programs",
    "$env:LOCALAPPDATA",
    "$env:ProgramFiles"
  )

  foreach ($searchRoot in $searchRoots) {
    if (-not (Test-Path $searchRoot)) {
      continue
    }

    $AppExe = Get-ChildItem `
      $searchRoot `
      -Include "AEGIS.exe","aegis-desktop.exe" `
      -File `
      -Recurse `
      -ErrorAction SilentlyContinue |
      Select-Object -ExpandProperty FullName -First 1

    if ($AppExe) {
      break
    }
  }
}

# ------------------------------------------------------------
# Launch application and validate packaged Core
# ------------------------------------------------------------

if (-not $AppExe) {
  Write-Warning "Installed AEGIS executable could not be auto-located."
  Write-Warning "Open AEGIS manually, then complete the checklist below."
}
else {
  Write-Host "Found installed application:" -ForegroundColor Cyan
  Write-Host $AppExe

  Write-Host "Launching AEGIS..." -ForegroundColor Cyan
  Start-Process -FilePath $AppExe

  $healthy = $false

  for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1

    try {
      $health = Invoke-RestMethod `
        "http://127.0.0.1:8765/api/v1/health" `
        -TimeoutSec 2

      if (
        $health.status -eq "ok" -and
        $health.version -eq "1.0.0"
      ) {
        $healthy = $true
        break
      }
    }
    catch {
      # Core may still be starting.
    }
  }

  if (-not $healthy) {
    throw "Installed AEGIS launched but Core did not become healthy on 127.0.0.1:8765."
  }

  Write-Host "PASS: packaged AEGIS Core is online and reports 1.0.0" -ForegroundColor Green
}

# ------------------------------------------------------------
# Manual Gold journey
# ------------------------------------------------------------

Write-Host ""
Write-Host "MANDATORY MANUAL GOLD JOURNEY" -ForegroundColor Cyan

$checks = @(
  "First-run onboarding is understandable without documentation",
  "Select the QA controlled library and create a trusted baseline",
  "Close AEGIS fully and reopen; baseline and document IDs persist",
  "Apply a replacement scenario and run Scan now",
  "Change Review shows the exact expected before and after text",
  "Assign, review, classify, and comment on the change",
  "Create an action and move it through completion and verification",
  "Close the change workflow",
  "Intelligence updates and drills to the same exact record",
  "Create an .aegisbackup file",
  "Restore that backup successfully",
  "Export an evidence package and inspect its manifest and checksums",
  "Global search finds the test document and change",
  "Tray Open, Scan now, Pause, and Exit behave correctly",
  "No terminal, Python, Node, or Rust is required while using installed AEGIS",
  "Capture Home, Baseline Wizard, Documents, Change Review, and Intelligence screenshots"
)

$checks | ForEach-Object {
  Write-Host "[ ] $_"
}

Write-Host ""
Write-Host "UNINSTALL / REINSTALL" -ForegroundColor Cyan

Write-Host "[ ] Uninstall AEGIS using Windows Installed Apps."
Write-Host "[ ] Confirm application binaries are removed."
Write-Host "[ ] Confirm workspace data retention matches USER_GUIDE.md."
Write-Host "[ ] Reinstall from the same installer."
Write-Host "[ ] Confirm the retained workspace opens and validates correctly."

Write-Host ""
Write-Host "If every box above passes, this device has completed the native Gold journey." -ForegroundColor Green