# Release checklist

## Automated/local verification

- Run the complete isolated test suite and source startup self-test.
- Build both portable ZIP and setup EXE using `scripts/build_release.py`.
- Run the frozen app self-test; retain build hashes and QA evidence.
- Verify the Git source set excludes personal data, credentials, build outputs,
  and the development environment.

## Owner/distribution checks before publication

- Supply the legal publisher identity, app ownership/branding rights, public support
  contact, and a publicly hosted privacy-policy URL.
- Decide and add the source-code license. No permission to relicense the owner's
  existing source/assets has been assumed. Publishing on GitHub alone grants no
  general license to reuse the code.
- Review included third-party notices and satisfy the applicable license terms.
- Sign public direct-download executables with the publisher's trusted certificate.
  Unsigned local builds can trigger Windows SmartScreen.
- For Store: reserve the app name, use the exact Partner Center identity, install
  Windows SDK packaging/certification tools, build MSIX, run certification tests,
  complete listing/support/privacy/age-rating fields, and submit for review.
- Test on a clean Windows 11 x64 machine: install, upgrade without data loss,
  university setup, keyboard/high-DPI UI, pause/idle/sleep/recovery, Unicode reports,
  uninstall while keeping data, and reinstall. Do not substitute unit tests for a
  clean-machine installer and Microsoft Store certification run.

The build can prepare release candidates; it cannot assign a publisher identity,
create a signing certificate, accept legal declarations, or guarantee certification.
