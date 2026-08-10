from __future__ import annotations
import json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = ["en"+"gro", "ec"+"hse", "tanzila"+".ashrafi", "i_has"+"an.bukhari", "c:"+"\\users\\"]
TEXT_EXT = {'.py','.md','.txt','.json','.toml','.ts','.tsx','.css','.html','.rs','.ps1','.yml','.yaml','.ini','.example','.svg'}
SECRET_PATTERNS = {
    'OpenAI-style secret': re.compile(r'\bsk-[A-Za-z0-9_-]{20,}\b'),
    'AWS access key': re.compile(r'\bAKIA[0-9A-Z]{16}\b'),
    'GitHub token': re.compile(r'\bgh[pousr]_[A-Za-z0-9]{20,}\b'),
    'private key block': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
}
JUNK_DIRS = {'.venv','venv','node_modules','target','build','dist','.pytest_cache','__pycache__','.mypy_cache','.ruff_cache'}
RUNTIME_SUFFIXES = {'.db','.db-wal','.db-shm','.aegisbackup','.log','.pfx','.p12','.pem','.key'}


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    raise SystemExit(1)


def main() -> int:
    required = [
        'LICENSE','SECURITY.md','CONTRIBUTING.md','CHANGELOG.md','USER_GUIDE.md','RELEASE_NOTES.md',
        'docs/ARCHITECTURE.md','docs/RELEASE_BUILD.md','docs/QA_REPORT.md','docs/PUBLIC_RELEASE_CHECKLIST.md',
        'scripts/build_release_windows.ps1','scripts/clean_machine_qa.ps1','scripts/device_gold_qa.ps1','installer/aegis-core.spec','docs/GOLD_DEVICE_VALIDATION.md',
        'sample-library/controlled/AEGIS-Demo-Procedure.docx',
    ]
    for rel in required:
        if not (ROOT/rel).exists():
            fail(f"missing release file: {rel}")

    for p in ROOT.rglob('*'):
        # During a local Windows release build, .venv is generated intentionally.
        # Ignore the entire subtree so machine-specific activation paths are not
        # mistaken for public source content.
        # Local release builds intentionally generate temporary build trees
        # such as .venv, node_modules, dist, build, target and caches.
        # Ignore those during build-context QA only. Normal public-release QA
        # still rejects them if they are present in a source archive/repository.
        if os.environ.get("AEGIS_BUILD_CONTEXT") == "1" and any(part in JUNK_DIRS for part in p.parts):
            continue

        rel = p.relative_to(ROOT)
        if p.is_dir() and p.name in JUNK_DIRS:
            # During a local release build, .venv is an intentional ephemeral
            # build environment. It remains forbidden in a public source archive.
            if os.environ.get("AEGIS_BUILD_CONTEXT") == "1" and p.name == ".venv":
                continue
            fail(f"generated/junk directory in public tree: {rel}")
        if not p.is_file() or any(part in {'.git','release'} for part in p.parts):
            continue
        if p.suffix.lower() in RUNTIME_SUFFIXES:
            fail(f"runtime/secret artifact in public tree: {rel}")
        if p.suffix.lower() in TEXT_EXT or p.name in {'.gitignore','.gitattributes','.env.example'}:
            text = p.read_text(errors='ignore')
            lower = text.lower()
            for token in FORBIDDEN:
                if token in lower:
                    fail(f"forbidden public-release token {token!r} in {rel}")
            for label, pattern in SECRET_PATTERNS.items():
                if pattern.search(text):
                    fail(f"possible {label} in {rel}")

    if 'version = "1.0.0"' not in (ROOT/'pyproject.toml').read_text():
        fail('Python package version is not 1.0.0')
    package = json.loads((ROOT/'frontend/package.json').read_text(encoding='utf-8-sig'))
    if package.get('version') != '1.0.0':
        fail('frontend version is not 1.0.0')
    tauri = json.loads((ROOT/'frontend/src-tauri/tauri.conf.json').read_text())
    if tauri.get('version') != '1.0.0':
        fail('Tauri version is not 1.0.0')
    if tauri.get('bundle',{}).get('externalBin') != ['binaries/aegis-core']:
        fail('Tauri sidecar is not configured')

    build_script = (ROOT/'scripts/build_release_windows.ps1').read_text(errors='ignore')
    for required_token in ['npm audit --audit-level=high','cargo audit','cargo generate-lockfile','AEGIS-Setup-1.0.0.exe']:
        if required_token not in build_script:
            fail(f'Windows release build is missing Gold gate: {required_token}')

    env = dict(__import__('os').environ); env['PYTHONDONTWRITEBYTECODE'] = '1'
    rc = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider'], cwd=ROOT, env=env)
    if rc.returncode:
        return rc.returncode
    print('PASS: AEGIS 1.0.0 source/public-release QA')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())



