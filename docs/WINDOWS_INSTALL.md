# Windows installation

## The short version

On a current 64-bit Windows 10 or Windows 11 PC, download
**EndOfWorldBot-Windows-Setup-&lt;version&gt;.exe** from the project's official GitHub
release. Verify it against `SHA256SUMS`, double-click it, and leave **Run the
Windows/WSL setup assistant** checked at the end.

The Setup EXE installs only the project files for your Windows user; it does not
need Administrator rights. The full Bot then runs inside **Windows Subsystem for
Linux (WSL)**. This is not a native Windows rewrite.

On a clean PC, approve the WSL and Ubuntu 24.04 LTS prompt to let Setup install
what is missing. Windows may ask for Administrator approval to enable WSL.
Ubuntu may ask you to create a Linux username and password. If Ubuntu leaves you
at a Linux shell prompt, type `exit` to return to Setup.

When WSL is ready, Setup continues to the Linux prerequisites and offline base
application in the same run. If Windows needs a restart, restart it and run
**End of the World Bot Setup** again from the Start menu. A usable default WSL
distribution is reused automatically. On older Windows builds that do not
support installing WSL without a distribution, Setup falls back to Microsoft's
documented `wsl --install -d Ubuntu-24.04` command.

**Default path:** say no to optional AI. Search, citations, PDF support, and the
static browser export need no model and work offline after setup. Documents and
manual collections are still yours to supply separately.

## What each prompt means

Every network or privilege-changing step is separate and defaults to **No**.
Declining one step does not approve a later one.

| Step | Trusted source | What changes |
| --- | --- | --- |
| Windows Setup EXE | Project GitHub release, checked against `SHA256SUMS` | Copies verified project files under `%LOCALAPPDATA%\Programs\EndOfWorldBot`; per-user only |
| WSL and Ubuntu | Microsoft's `wsl.exe` and Windows feature servicing (DISM) | Uses Windows Administrator approval and the Internet; enables WSL features as needed and may require you to restart Windows |
| Python, SQLite/FTS5, Poppler and certificates | The selected Linux distribution's configured APT or DNF repositories | May ask for your Linux password; installs the displayed system packages |
| Ollama, only if optional AI is selected | `https://ollama.com/install.sh`, fetched over HTTPS through only its official GitHub release redirect chain and saved before execution | Ollama's own installer downloads its runtime and may request privilege or configure its service; review its MIT license |
| AtomicChat model, only if optional AI is selected | The exact Hugging Face artifact through Ollama | Downloads about 1.13 GB into the project-owned model folder after another prompt |

The project pins the model's exact filename, revision, byte size, and SHA-256 and
independently verifies the complete cached file. The project does **not** pin the
bytes of Ollama's separately maintained installer. Do not bypass a download error,
TLS failure, or model checksum mismatch.

The base package step supports APT (Ubuntu/Debian) and DNF (Fedora/RHEL-family)
commands. **Ubuntu 24.04 LTS or newer is the recommended WSL distribution** because
older Ubuntu releases can provide Python older than 3.11. Other WSL distributions
receive manual package guidance and are not claimed installer-tested.

## The offline base installation

The Windows assistant reuses the same release-verifying `install.sh` entry point as
a source installation. It installs into Ubuntu/WSL at:

`~/.local/share/end-of-world-bot/<version>`

A `current` link is created when that name is available or already belongs to this
application. An unrelated existing file or link is kept and the versioned path is
shown instead. Existing installations and documents are not overwritten.

When a rerun finds an older same-version beta installation without the optional
AI helpers, setup restores only missing `local-ai.sh` and `model_setup.py` files
from the verified release. It does not overwrite existing helpers, customized
files, documents, indexes or models. Symlinked or non-regular helper paths are
refused rather than followed or replaced.

Open Ubuntu and use the displayed versioned path, or substitute `current`:

```sh
cd ~/.local/share/end-of-world-bot/current
sh launch.sh doctor
```

Add only documents you have the right to use in `library/guides/`, then:

```sh
sh launch.sh index
sh launch.sh search "your question"
```

Search returns source excerpts and citations, not generated answers. After the
application and your documents are present, these commands need no Internet,
Ollama, or AI model. For managed additions later, use `data/intake/` and the
[document intake guide](DOCUMENT_INTAKE.md).

## Optional local AI

At the end of base setup, answer **yes** only if you want Ollama and the pinned
AtomicChat LFM3 model. The assistant explains the model's separate **LFM Open
License v1.0** and safety-ablated weights before downloading. Generated text is
untrusted and is not search evidence.

This guided path uses a project-owned model store and numeric loopback port:

- Models: `~/.local/share/end-of-world-bot/<version>/models`
- Setup logs: unique files under `~/.local/share/end-of-world-bot/<version>/runtime/`
- Ollama address: `127.0.0.1:11435`

A temporary Ollama process is started only for download/verification and stopped
when setup ends. It does not reuse an existing server's unknown model store or
start a second process on an occupied port. Ollama's separately approved official
installer can still make its own operating-system service changes; the project
does not claim otherwise.

To use the verified model offline later, open **two Ubuntu terminals**.

First terminal:

```sh
cd ~/.local/share/end-of-world-bot/current
sh local-ai.sh serve
```

Second terminal:

```sh
cd ~/.local/share/end-of-world-bot/current
sh launch.sh ask "your question" \
  --model 'hf.co/AtomicChat/LFM3-1.7B-Uncensored-GGUF:LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf' \
  --ollama-url http://127.0.0.1:11435/api/chat
```

Keep the first terminal open while using AI and press **Ctrl+C** there to stop the
project-owned server. Search remains available without it. Port `11435` can be
changed by setting `EOTW_OLLAMA_PORT` consistently for both `local-ai.sh` and the
`--ollama-url` address; use an unused numeric loopback port from 1024 to 65535.

You can also add or resume optional AI later:

```sh
cd ~/.local/share/end-of-world-bot/current
sh local-ai.sh setup
```

## If something does not finish

- **Cancelled / exit 2:** no consent was given for the displayed step. Nothing was
  downloaded for that step. You can run Setup again.
- **Unsupported Linux packages / exit 3:** neither APT nor DNF is available.
  This is not a consent cancellation and no package installation was attempted.
  Install Python 3.11+ with SQLite FTS5 and Poppler from that distribution's
  official packages, then run Setup again. Ubuntu 24.04 LTS or newer remains the
  supported, recommended WSL choice.
- **Optional AI failed / exit 4:** the offline base installation succeeded. Search
  remains usable. Read the Ollama/model error and rerun Setup to retry only AI.
- **WSL setup pending / exit 5:** Windows reported that a restart is required,
  or Ubuntu is installed but its Linux account setup is incomplete or was
  cancelled. Finish that Microsoft/Ubuntu step, then run **End of the World Bot
  Setup** again. A generic WSL or Ubuntu installation failure is reported
  separately with exit 1; it is not described as a pending reboot.
- **A partial application folder is reported:** its files were deliberately kept.
  Do not delete documents to force a retry. Move the incomplete versioned folder
  aside, preserving anything you added, and run Setup again.
- **Port 11435 is already in use:** the helper refuses to guess which model store
  that server uses. Stop only your own project server with Ctrl+C before model
  setup, or follow the port-override example above. Do not stop an unrelated
  service just to make the installer pass.
- **Model verification fails:** no other model is substituted. A missing or
  damaged regular GGUF blob with a valid pinned manifest can be repaired by an
  explicitly approved Ollama pull on rerun. Wrong manifests, ambiguous blobs,
  symlinks and non-regular entries still fail without a pull; unrelated cached
  files are not deleted. Fix the reported runtime/download issue and rerun
  `sh local-ai.sh setup`.
- **Python is still too old:** use current Ubuntu 24.04 LTS or newer, or install a
  trusted Python 3.11+ with SQLite FTS5. The assistant does not silently select a
  different runtime.

The general [recovery guide](RECOVERY.md) explains document/index backup. No
failure message is permission to erase an existing library, model cache, or WSL
distribution.

## SmartScreen / "Unknown publisher"

Windows may show **Microsoft Defender SmartScreen** or an **Unknown publisher**
warning. End of the World Bot is a free, open-source project and currently does
not have a commercial Windows code-signing certificate.

Before choosing **More info → Run anyway**, verify that the EXE came from the
project's official GitHub release and that its SHA-256 matches `SHA256SUMS` from
that release. A checksum detects a changed file; it does not replace checking the
publisher/source or make an unverified download safe.

## Other platforms and actual coverage

- **Linux:** use the existing `sh install.sh` source entry point. It needs Python
  3.11+ with SQLite FTS5; Poppler is needed for PDF indexing. The Windows/WSL
  assistant additionally offers APT/DNF package installation. On an installed
  Linux copy, `sh local-ai.sh setup` is also available for the separately approved,
  project-managed Ollama/model path.
- **macOS:** not supported or qualified by this release. The application uses
  Linux/Unix filesystem and process behavior; do not present the Windows shell
  scripts as macOS installers.
- **Windows without WSL:** only a Linux-prepared static `reference.html` can be
  opened directly for reading/search/printing. Native Bot execution, indexing,
  and local AI are not provided.

Repository tests exercise shell syntax, consent/refusal, clean temporary-folder
installation, rerun preservation, exact model-store/server arguments, cleanup
with synthetic commands and a fake loopback Ollama server, and the PowerShell
WSL flow with simulated Windows commands. Native Windows CI parses the setup
assistant and runs the installer-source checks. The release workflow builds the
Inno Setup EXE on `windows-2025` and smoke-tests silent per-user file
installation. Those checks do **not** prove a physical clean-Windows/WSL install,
APT/DNF downloads, Ollama's real installer, the 1.13 GB model download, real LFM3
inference, or every Windows 10/11 release. Those require host-specific verification.

## Uninstall

Use **Settings > Apps > Installed apps > End of the World Bot** to remove the
Windows launcher/install files.

The WSL copy is deliberately separate, so Windows uninstall does not silently
delete Linux documents, indexes, or models. After backing up anything you want to
keep, remove only the project-owned folder from inside WSL:

`~/.local/share/end-of-world-bot`

Do not remove the entire WSL distribution or a shared Ollama model cache as part
of ordinary application cleanup.
