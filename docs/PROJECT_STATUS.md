# Project status

## Current source state

The project is a Linux-first, offline reference assistant. It can index a bounded
local document library, produce cited retrieval results, and export a static
offline browser reader.

The current source has two distinct Windows paths:

- **Windows Setup EXE → WSL assistant.** The per-user Inno Setup installer launches
  a consent-first assistant for Microsoft's WSL/Ubuntu, APT/DNF prerequisites and
  the existing verified Linux `install.sh` entry point. The offline base needs no
  model. Optional AI separately offers Ollama's official installer and the pinned
  AtomicChat model, using a project-owned model store and numeric loopback server.
  See [Windows installation, recovery and coverage](WINDOWS_INSTALL.md).
- **USB data-folder copier.** `create-usb.ps1` copies only release-allowlisted,
  SHA-256-verified files into a new folder on an already mounted drive. It can
  include one explicitly selected, Linux-generated `reference.html` for offline
  Windows reading, search and printing. It does not format media or install/run
  the Bot natively on Windows. See [Windows USB preparation](WINDOWS_USB.md).

## Current limitations

- The Bot runtime, indexing, document intake and model/chat features remain
  Linux/WSL-based. There is no native Windows or macOS application runtime.
- Windows does not automatically scan the user's Windows Documents folder. Users
  deliberately place approved documents in the project-owned WSL library.
- A static `reference.html` is a snapshot. Refreshing it from new documents needs
  the Linux/WSL indexing/export workflow.
- Optional local AI is not part of the offline base requirement. The project does
  not bundle Python, Ollama, model weights, manuals or maps. Each runtime/content
  download remains separate and consent-based.
- Shell fixtures and the Windows Inno Setup build/silent-install smoke test do not
  qualify a physical clean-Windows/WSL journey, real APT/DNF downloads, Ollama's
  installer, real LFM3 generation, every WSL distribution, native Windows drives,
  or physical removable-media power loss. See [verification](VERIFICATION.md).

## Recovery boundary

Rerunning the Windows assistant preserves a complete existing installation and
can retry optional AI. A partial new installation is retained rather than erased;
move it aside only after preserving anything added. Existing libraries, unrelated
`current` links, unknown Ollama servers and unrelated model stores are not deleted
or repurposed to make setup succeed.
