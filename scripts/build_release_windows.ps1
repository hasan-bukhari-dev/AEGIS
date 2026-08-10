param(
    [switch]$SkipTests,
    [switch]$SkipMsi,
    [switch]$SkipAudits
)
$ErrorActionPreference = "Stop"

function Assert-NativeSuccess([string]$Step) {
    if ($LASTEXITCODE -ne 0) {
        throw "$Step failed with exit code $LASTEXITCODE."
    }
}
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

Write-Host "== AEGIS 1.0.0 Windows Release Build ==" -ForegroundColor Green
if ($env:OS -ne "Windows_NT") { throw "Run this release build on Windows." }

foreach ($cmd in @("node","npm","cargo","rustc")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { throw "Missing required build tool: $cmd" }
}

$PythonLauncher = $null

if (Get-Command python -ErrorAction SilentlyContinue) {
    $PythonLauncher = @("python")
}
elseif (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3.12 --version *> $null
    if ($LASTEXITCODE -eq 0) {
        $PythonLauncher = @("py", "-3.12")
    }
}

if (-not $PythonLauncher) {
    throw "Python 3.12 is required to build AEGIS."
}

Write-Host "Using Python 3.12 for AEGIS Core." -ForegroundColor Cyan

# ---------- Python release environment ----------
if (-not (Test-Path ".venv")) {
    if ($PythonLauncher.Count -eq 1) {
        & $PythonLauncher[0] -m venv .venv
    } else {
        & $PythonLauncher[0] $PythonLauncher[1] -m venv .venv
    }
}
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -r requirements-dev.lock
& ".\.venv\Scripts\python.exe" -m pip install -e . --no-deps
if (-not $SkipTests) {
    $env:AEGIS_BUILD_CONTEXT = "1"
    try {
        & ".\.venv\Scripts\python.exe" scripts\qa_release.py
        Assert-NativeSuccess "AEGIS source/release QA"
    } finally {
        Remove-Item Env:AEGIS_BUILD_CONTEXT -ErrorAction SilentlyContinue
    }
}

# ---------- Frontend lock + audit + build ----------
Push-Location frontend
try {
    if (-not (Test-Path "package-lock.json")) {
        Write-Host "Generating npm package-lock.json..." -ForegroundColor Cyan
        npm install --package-lock-only --ignore-scripts
        Assert-NativeSuccess "npm lock generation"
    }
    npm ci
    Assert-NativeSuccess "npm ci"
    if (-not $SkipAudits) {
        npm audit --audit-level=high
        Assert-NativeSuccess "npm security audit"
    }
    npm run build
    Assert-NativeSuccess "React/TypeScript production build"
} finally { Pop-Location }

# ---------- Rust lock + audit ----------
Push-Location frontend\src-tauri
try {
    if (-not (Test-Path "Cargo.lock")) {
        Write-Host "Generating Cargo.lock..." -ForegroundColor Cyan
        cargo generate-lockfile
        Assert-NativeSuccess "Cargo lock generation"
    }
    cargo fetch --locked
    Assert-NativeSuccess "Cargo locked dependency fetch"
    if (-not $SkipAudits) {
        if (-not (Get-Command cargo-audit -ErrorAction SilentlyContinue)) {
            Write-Host "Installing cargo-audit for release security gate..." -ForegroundColor Cyan
            cargo install cargo-audit --locked
            Assert-NativeSuccess "cargo-audit installation"
        }
        cargo audit
        Assert-NativeSuccess "Rust security audit"
    }
} finally { Pop-Location }

# ---------- Freeze Python backend sidecar ----------
$Triple = "x86_64-pc-windows-msvc"
$BinDir = Join-Path $Root "frontend\src-tauri\binaries"
New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
& ".\.venv\Scripts\pyinstaller.exe" --clean --noconfirm installer\aegis-core.spec
Assert-NativeSuccess "PyInstaller AEGIS Core build"
$Sidecar = Join-Path $BinDir "aegis-core-$Triple.exe"
Copy-Item "dist\aegis-core.exe" $Sidecar -Force
if (-not (Test-Path $Sidecar)) { throw "AEGIS Core sidecar was not produced." }

# ---------- Native Tauri bundles ----------
Push-Location frontend
try {
    if ($SkipMsi) {
        npm run tauri:build -- --bundles nsis
        Assert-NativeSuccess "Tauri NSIS build"
    } else {
        npm run tauri:build -- --bundles nsis,msi
        Assert-NativeSuccess "Tauri NSIS/MSI build"
    }
} finally { Pop-Location }

# ---------- Normalize release artifacts ----------
$Release = Join-Path $Root "release"
if (Test-Path $Release) { Remove-Item $Release -Recurse -Force }
New-Item -ItemType Directory -Force -Path $Release | Out-Null
Get-ChildItem "frontend\src-tauri\target\release\bundle" -Recurse -File |
    Where-Object { $_.Extension -in ".exe", ".msi" } |
    Copy-Item -Destination $Release -Force

$Nsis = Get-ChildItem $Release -Filter "*-setup.exe" -File | Select-Object -First 1
if (-not $Nsis) { throw "Tauri did not produce an NSIS installer." }
Copy-Item $Nsis.FullName (Join-Path $Release "AEGIS-Setup-1.0.0.exe") -Force

if (-not $SkipMsi) {
    $Msi = Get-ChildItem $Release -Filter "*.msi" -File | Select-Object -First 1
    if (-not $Msi) { throw "Tauri did not produce an MSI bundle." }
    Copy-Item $Msi.FullName (Join-Path $Release "AEGIS-1.0.0-x64.msi") -Force
}

# Include the exact resolved dependency locks used to produce the binaries.
Copy-Item "frontend\package-lock.json" (Join-Path $Release "package-lock.json") -Force
Copy-Item "frontend\src-tauri\Cargo.lock" (Join-Path $Release "Cargo.lock") -Force

# Native-artifact checksums only; checksum file does not hash itself.
Get-ChildItem $Release -File |
    Where-Object { $_.Name -ne "SHA256SUMS.txt" } |
    Sort-Object Name |
    Get-FileHash -Algorithm SHA256 |
    ForEach-Object { "$($_.Hash.ToLower())  $([IO.Path]::GetFileName($_.Path))" } |
    Set-Content (Join-Path $Release "SHA256SUMS.txt")

Write-Host "`nFinal release artifacts:" -ForegroundColor Green
Get-ChildItem $Release -File | Select-Object Name,Length,LastWriteTime
Write-Host "`nNEXT: run scripts\device_gold_qa.ps1 -InstallerPath .\release\AEGIS-Setup-1.0.0.exe" -ForegroundColor Yellow






