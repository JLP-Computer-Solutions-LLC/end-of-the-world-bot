# Release and contribution history

This summary covers published source releases through `v0.1.0-beta.1` and the
local `v0.1.0-beta.2` release candidate based on `main` at
`702dbb0c2781abb1dab985a0f8e9fc9226970e68`, with feature work through
`72cf1366ba09c645c5059e01f59402d50b5eb679`. Dates below are UTC.

- **2026-11-27 — v0.1.0-beta.2 (local release candidate):**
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

Open PRs and unmerged commits are not published release history. The beta.2 entry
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
