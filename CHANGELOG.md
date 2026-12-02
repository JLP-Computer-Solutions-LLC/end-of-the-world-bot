# Release and contribution history

This summary covers published source releases through `v0.1.0-beta.2` and the
local `v0.1.0-beta.3` release candidate based on PR #26 at exact commit
`4258ebbeb4fc17de360840ce2b4e9e3f048f9ac0`. Dates below are UTC.

- **2026-12-02 — v0.1.0-beta.3 (local release candidate):**
  Added consent-based automatic WSL and Ubuntu 24.04 LTS setup to the Windows
  assistant. Readiness checks tolerate unrelated WSL stdout warnings, distinguish
  a required Windows restart from a generic installation failure, fall back to
  Microsoft's documented distribution-specific command on older Windows builds,
  and distinguish incomplete or cancelled Ubuntu account setup from an unusable
  distribution. Added native Windows CI parsing and installer-source checks.
  Synthetic PowerShell/WSL command tests, the full local suite (262 tests), the
  privacy scan, manifest verification and the release build passed locally. A disposable physical
  clean-Windows host was not available in this release cycle, so the automatic
  WSL flow on real hardware remains unverified.
- **2026-11-27 — v0.1.0-beta.2 (release candidate):**
  Added separately consented AtomicChat LFM3 setup with exact artifact size and
  SHA-256 verification, a project-owned model store and loopback Ollama
  configuration. Added guided clean-machine Linux/Windows-WSL dependency and
  optional-AI setup, plus recovery that preserves existing installations and
  quarantines damaged pinned model blobs. Expanded synthetic installer/recovery
  tests and Windows release-payload checks. Real model download/inference and
  physical clean-machine setup remain host qualification, not completed claims.
- **2026-09-22 — v0.1.0-beta.1 ([#13](https://github.com/JLP-Computer-Solutions-LLC/end-of-the-world-bot/pull/13),
  [#20](https://github.com/JLP-Computer-Solutions-LLC/end-of-the-world-bot/pull/20)):**
  Added the native PowerShell `create-usb.ps1` copier and its Windows static-reader
  workflow, which prepares a non-bootable data folder on an already mounted drive.
  Bot runtime and content indexing remain Linux-only; only a separately prepared
  `reference.html` is readable on Windows. Added the application icon, and pinned
  shipped binaries by SHA-256 in the privacy scanner. Supersedes PR #9, whose
  copier was byte-identical and whose tests were a subset.
- **2026-09-13 — v0.1.0-alpha.3 ([#3](https://github.com/JLP-Computer-Solutions-LLC/end-of-the-world-bot/pull/3)):**
  Added the publisher-referenced manual catalog and terminal-agent setup
  documentation. The source package contains no manuals or model weights.
- **2026-09-13 — v0.1.0-alpha.1 ([#2](https://github.com/JLP-Computer-Solutions-LLC/end-of-the-world-bot/pull/2)):**
  Added the Linux source ZIP, user-local installer, portable launcher and synthetic
  packaging/install tests. This is not a bootable image or bundled runtime.
- **2026-09-12 — resource cleanup ([#1](https://github.com/JLP-Computer-Solutions-LLC/end-of-the-world-bot/pull/1)):**
  Closed query locks and HTTP error responses deterministically, with regression
  tests for repeated failures and recovery.
- **2026-09-12 — initial public source:**
  Published bounded offline retrieval, source/page citations, optional routing and
  printing bridges, the Pipe/loopback adapter, and synthetic tests. Linked the
  public project introduction.

Open PRs and unmerged commits are not published release history. The beta.3 entry
remains a local candidate until independent review, merge, hosted CI and the
release workflow complete. It does not claim new update feeds, live external-data
integrations, additional hardware support, real-model/native-map qualification or
safety guarantees.

## Contributing

Open an issue or a focused pull request against `main`. Keep contributions under
GPL-3.0-only with existing attribution intact; identify any third-party code and
its license. Use synthetic fixtures rather than personal libraries or model/data
bundles. Run the tests, privacy scan and manifest checks in
[the publication guide](docs/PUBLISH.md), and describe exactly what was verified.
