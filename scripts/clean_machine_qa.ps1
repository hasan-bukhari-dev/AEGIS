param(
  [Parameter(Mandatory=$true)][string]$InstallerPath
)
$ErrorActionPreference = "Stop"
if ($env:OS -ne "Windows_NT") { throw "Run on a clean Windows 10/11 VM." }
if (-not (Test-Path $InstallerPath)) { throw "Installer not found: $InstallerPath" }

Write-Host "AEGIS 1.0.0 CLEAN-MACHINE QA" -ForegroundColor Green
Write-Host "This machine should NOT have Python, Node, npm, Rust or Cargo installed." -ForegroundColor Yellow
foreach ($cmd in @("python","node","npm","cargo","rustc")) {
  $present = Get-Command $cmd -ErrorAction SilentlyContinue
  if ($present) { Write-Warning "$cmd exists on this machine: $($present.Source)" }
  else { Write-Host "PASS: $cmd not installed" }
}

Write-Host "`nInstall AEGIS using: $InstallerPath"
Write-Host "Then complete these required checks:" -ForegroundColor Cyan
@(
  "AEGIS opens and Core becomes online without a terminal",
  "Add sample-library\\controlled and create trusted baseline",
  "Close/reopen; document IDs and baseline persist",
  "Apply one scenario fixture; Scan now detects exact change",
  "Change Review shows correct before/after evidence",
  "Create/review/close an action",
  "Intelligence updates and drills back to the exact record",
  "Create .aegisbackup and verify it exists",
  "Export diagnostics; confirm controlled DOCX files are absent",
  "Uninstall/reinstall; verify data-retention behavior matches documentation"
) | ForEach-Object { Write-Host "[ ] $_" }

Write-Host "`nDo not approve Gold until every item is checked." -ForegroundColor Yellow


