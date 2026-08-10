# Public Release Checklist

## Repository
- [x] Apache-2.0 license present
- [x] no private/company controlled data detected in the audited source snapshot
- [x] no runtime DB/log/version/backups included
- [x] `.env` and key/certificate patterns ignored
- [x] synthetic sample library included
- [x] Python and frontend dependency locks included
- [x] GitHub CI and Windows release workflows present

## Source QA
- [x] backend regression/adversarial suite passes (55 tests in audited snapshot)
- [x] frontend TypeScript/Vite production build passes
- [x] npm audit reports no high-severity blocker in tested build
- [x] native PyInstaller sidecar build passes
- [x] Tauri NSIS/MSI packaging passes

## Native behavior
- [x] packaged Core starts and reports healthy
- [x] production Tauri-to-Core CORS path works
- [x] normal document change detection observed in installed app
- [x] upgrade/reinstall while AEGIS is open succeeds without locked-file failure
- [ ] mixed-format installed-app QA complete
- [ ] multiple-library isolation/reset/remove QA complete
- [ ] OneDrive synchronized-folder QA complete
- [ ] backup/restore and evidence package revalidated after mixed-format changes
- [ ] clean-machine install/uninstall/reinstall complete
- [ ] current product screenshots captured

## Release
- [ ] final NSIS/MSI artifacts rebuilt from committed source
- [ ] final `SHA256SUMS.txt` verified
- [ ] release artifacts signed if a signing certificate is available
- [ ] `v1.0.0` tag created only after all mandatory Gold gates pass
