# Optional pinned AtomicChat LFM3 generation model

The current-source Bot installer can explicitly prepare
**`AtomicChat/LFM3-1.7B-Uncensored-GGUF`** from Hugging Face. This is an optional
last-mile **text-generation** model. It is not an embedding model and does not
replace the SQLite FTS5 index, verbatim retrieval, source citations or the
browser/database-only mode. Generated text is untrusted and is not search evidence.

The reviewed artifact is:

- File: `LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf`
- Hugging Face revision: `3ad712542eb9de349dbd28f2739b69c925cdec7d`
- Size: `1,132,208,000` bytes (about 1.13 GB)
- SHA-256: `b22df65673b54ed326f18f74826d76f3b65dadc237ffd6306cd52be04544827d`
- Exact Ollama reference:
  `hf.co/AtomicChat/LFM3-1.7B-Uncensored-GGUF:LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf`
- License: **LFM Open License v1.0**, supplied in the Hugging Face repository.
  Review its commercial-use threshold, redistribution and other terms before use
  or redistribution. The project's GPL license does not relicense model weights.

The filename and Ollama reference are **mutable locators**: a successful pull or
an existing file with that name does not prove which bytes Ollama received. The
reviewed revision documents the upstream snapshot, while the independent
immutable acceptance check is the exact byte size **and** SHA-256 of the complete
GGUF blob, together with the matching Ollama manifest layer. Never treat a name,
reference or completed download as a substitute for that verification.

These are safety-ablated weights: the publisher reports that safety refusals were
removed. The installer displays this fact. Use the model responsibly and verify
answers against retrieved sources. No other model or quantization is substituted.

## Guided Windows/WSL or installed-Linux setup

The Windows/WSL assistant offers the offline base first, then asks separately
whether to prepare optional AI. From a complete installed Linux copy, the same
helper is available directly:

```sh
sh local-ai.sh setup
```

The default answer is No. If Ollama is missing, the helper displays and asks
before fetching `https://ollama.com/install.sh` over HTTPS through only the
official Ollama-to-GitHub release redirect chain, saving the bounded script
before running it. The project does not pin Ollama's installer;
its separate installer can download the runtime, request privilege and configure
its own service. The base installer and model-only `model_setup.py` do not make
those changes.

For its own work, `local-ai.sh` starts a temporary Ollama process on numeric
loopback `127.0.0.1:11435`, with `OLLAMA_MODELS` set to the installed `models/`
folder. It refuses to reuse an unknown occupied-port server, passes that exact
store and base URL to `model_setup.py --fetch --test`, and stops only the process
it started. A failure leaves lexical search and existing files available.

For later offline use, keep `sh local-ai.sh serve` running in one terminal. In a
second terminal, from the same installed folder:

```sh
sh launch.sh ask 'your question' \
  --model 'hf.co/AtomicChat/LFM3-1.7B-Uncensored-GGUF:LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf' \
  --ollama-url http://127.0.0.1:11435/api/chat
```

`EOTW_OLLAMA_PORT` can select another unused port from 1024 to 65535; use the
same value in the ask URL. See [Windows installation and recovery](WINDOWS_INSTALL.md)
for the double-click flow. Shell fixtures test consent, exact arguments and owned
process cleanup, not the real Ollama installer, model download or Windows host.

## Host installation through the flash installer

Use the exact store of a compatible server you manage. For example, start a
separate server in one terminal (choose another free numeric loopback port if
needed):

```sh
export OLLAMA_MODELS="$HOME/.local/share/end-of-world-bot/ollama-models"
export OLLAMA_HOST=127.0.0.1:11435
ollama serve
```

Preview in a second terminal without writes or downloads, then use the printed
new destination and normal confirmation requirements:

```sh
MODEL_STORE="$HOME/.local/share/end-of-world-bot/ollama-models"
OLLAMA_URL=http://127.0.0.1:11435
sh install.sh --dest "$PWD/../My Offline Bot" --fetch-model \
  --model-store "$MODEL_STORE" --ollama-url "$OLLAMA_URL" --dry-run
sh install.sh --dest "$PWD/../My Offline Bot" --fetch-model \
  --model-store "$MODEL_STORE" --ollama-url "$OLLAMA_URL"
```

An interactive install asks a separate default-No model question. `--fetch-model`
requires Bot mode and begins with host model placement. With neither advanced option,
interactive YES plans the new installation's own `models/` store and default
loopback URL `http://127.0.0.1:11435`, then invokes `sh local-ai.sh setup` after
the base files are installed. That helper—not an existing service—owns the
temporary server and applies all the guided consent/install safeguards above.
`EOTW_OLLAMA_PORT` selects its alternate port (1024–65535) and is reflected in
the plan. Interactive dry-run prints this project-owned plan but creates no
store, starts no server and invokes no model/Ollama installer. Project-owned setup
resumes with `sh local-ai.sh setup` from the installed folder. On removable media,
that store is on USB: the installer says so before the review, changes the
displayed placement to `usb` and records `model_location: "models"`.
Unattended `--models usb --fetch-model` remains refused. An explicitly paired
store/URL is required to retain a separate host store during an interactive
removable-drive install.

For unattended `--fetch-model`, or interactive use with an explicitly selected
existing server, both `--model-store` and `--ollama-url` are required as a pair.
This prevents verification and free-space checks from accidentally using your
login account's `~/.ollama/models` while a service account receives the pull.
Supplying only one is refused; the installer never guesses the other. A network
permission prompt is still required. Non-interactive input, EOF or any answer
other than yes cancels the download.

For the explicit existing-server route, Ollama must already be installed and
running on numeric loopback. That route does not install Ollama, start or
reconfigure a service, change its model directory, or pull through a shell. (The
separate, explicitly approved `local-ai.sh setup` route above does install Ollama
when requested and manages its own temporary loopback process.) Ollama's documented
Hugging Face integration uses the full filename as its request locator. The setup
then independently reads the Ollama manifest and hashes the complete cached GGUF
blob; matching the locator alone is never sufficient.
With `--fetch`, a valid pinned manifest with an absent or damaged regular blob
can be repaired by an Ollama pull. Wrong manifests, ambiguous blobs and
non-regular or symlinked entries still fail without a pull. Existing manifests
and unrelated model-store data are not deleted to force success.

After artifact verification, a bounded CPU `/api/chat` request checks actual LFM3
generation with a 2,048-token context and at most 16 output tokens. This probe
uses no documents and no embeddings API. An old Ollama/llama.cpp runtime without
LFM3 support therefore fails instead of being reported ready. LFM3 support was
added to llama.cpp in upstream PR #31252; a compatible Ollama build is required.

`portable-install.json` records the exact reference, expected SHA-256 and one of
`ready`, `cancelled` or `setup_failed`, plus the model store and server. The
project-owned journey also records `setup: "project-owned"`. A cancelled or
failed optional model setup leaves the new installation and lexical search
usable; it is not described as verified or ready. Its resume instruction repeats
`--fetch --test` and the same explicit store/server pair, or selects
`sh local-ai.sh setup` for the project-owned journey.

Once ready, use the exact local reference offline:

```sh
sh launch.sh ask 'Where are the beacon batteries?' \
  --model 'hf.co/AtomicChat/LFM3-1.7B-Uncensored-GGUF:LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf' \
  --ollama-url http://127.0.0.1:11435/api/chat
```

## Verify or resume later

From the installed folder:

```sh
# Offline: rehash the cached artifact, then perform the localhost generation probe.
python3 -I -B model_setup.py --test

# Online: fetch only if the exact verified artifact is not already present.
python3 -I -B model_setup.py --fetch --test

# Public provenance/plan only; no network or writes.
python3 -I -B model_setup.py
```

For standalone `model_setup.py`, the default model store is `$OLLAMA_MODELS`
when set, otherwise `~/.ollama/models`, and the default server is
`http://127.0.0.1:11434`. Use those defaults only when that server actually
uses that store. Otherwise pass `--model-store` and `--ollama-url` together, as
in the examples above. Remote hosts, credentials, URL paths and HTTPS are
rejected by the bounded probe. Model-store free space must cover the artifact
plus a 256 MiB safety margin before a new pull.

## Explicit USB model store

The installer deliberately refuses `--models usb --fetch-model`: changing the
client's `OLLAMA_MODELS` does not change an already running server's store, and
silently starting another service would violate the install boundary. The empty
USB placement plan remains available. To prepare it, start your own separate
Ollama process on a free loopback port with the USB store, then run the installed
setup against that process:

```sh
# First terminal, from the installed USB folder; this is your managed process.
export OLLAMA_MODELS="$PWD/models"
export OLLAMA_HOST=127.0.0.1:11435
ollama serve
```

```sh
# Second terminal, from the same folder, while online.
python3 -I -B model_setup.py --model-store "$PWD/models" \
  --ollama-url http://127.0.0.1:11435 --fetch --test
```

Keep using that separately managed server and store for offline inference, and
pass `--ollama-url http://127.0.0.1:11435/api/chat` to `bot.py` when using the CLI
directly. USB speed/latency and filesystem behavior need their own qualification.
Do not start a second process on an occupied port or point this workflow at an
existing server's store while that server is running.

## Evidence boundary

Unit and installer tests use tiny synthetic blobs, manifests, subprocess doubles
and a loopback fake Ollama response. They prove exact selection, checksum and
manifest rejection behavior, dry-run/no-write behavior, status recording and the
generation request shape. Guided-shell tests also check default-No consent, exact
project-owned model-store/server arguments, preserved base installations and
cleanup of the fake server. They do not prove that the real 1.13 GB download,
Ollama installer or a particular host's Ollama runtime succeeds. Only a completed
`--fetch --test` run on that host establishes the artifact hash and real
generation compatibility; physical Windows/WSL, USB, disconnected operation and
answer quality remain separate checks.
