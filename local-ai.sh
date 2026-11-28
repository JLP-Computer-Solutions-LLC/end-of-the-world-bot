#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Guided optional Ollama + pinned AtomicChat setup, with a project-owned model store.
set -eu

case "$0" in */*) directory=${0%/*} ;; *) directory=. ;; esac
ROOT=$(CDPATH='' cd -- "$directory" && pwd -P)
PYTHON=${PYTHON:-python3}
PORT=${EOTW_OLLAMA_PORT:-11435}
OLLAMA_URL="http://127.0.0.1:$PORT"
MODEL_REFERENCE='hf.co/AtomicChat/LFM3-1.7B-Uncensored-GGUF:LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf'
INSTALLER_DIR=
SERVER_PID=
SERVER_LOG=

case "$PORT" in ''|*[!0-9]*)
  echo "EOTW_OLLAMA_PORT must be a number from 1024 to 65535." >&2
  exit 1
  ;;
esac
if [ "$PORT" -lt 1024 ] || [ "$PORT" -gt 65535 ]; then
  echo "EOTW_OLLAMA_PORT must be a number from 1024 to 65535." >&2
  exit 1
fi

cleanup() {
  if [ -n "$SERVER_PID" ]; then
    kill "$SERVER_PID" 2>/dev/null || :
    wait "$SERVER_PID" 2>/dev/null || :
  fi
  # This is only a new temporary directory created by this script. Existing
  # installations, Ollama services and model-store files are never removed.
  if [ -n "$INSTALLER_DIR" ]; then
    rm -rf -- "$INSTALLER_DIR"
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

ask() {
  printf '%s [y/N] ' "$1"
  IFS= read -r answer || answer=
  case "$answer" in y|Y|yes|YES|Yes) return 0 ;; *) return 1 ;; esac
}

server_ready() {
  "$PYTHON" -I -B - "$OLLAMA_URL" <<'PY'
import http.client
import sys
import urllib.request
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('Redirect forbidden')
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
try:
    with opener.open(sys.argv[1] + '/api/tags', timeout=1) as response:
        if response.status != 200:
            raise SystemExit(1)
        response.read(1)
except (OSError, ValueError, http.client.HTTPException):
    raise SystemExit(1)
PY
}

require_project_files() {
  if [ ! -f "$ROOT/model_setup.py" ] || [ ! -f "$ROOT/launch.sh" ]; then
    echo "Run this from a complete End of the World Bot installation; model_setup.py or launch.sh is missing." >&2
    exit 1
  fi
  if ! "$PYTHON" -I -B -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
    echo "Python 3.11 or newer is required. Run the base setup first." >&2
    exit 1
  fi
}

check_private_directories() {
  for path in "$ROOT/models" "$ROOT/runtime"; do
    if [ -L "$path" ]; then
      echo "Refusing a symlinked optional-AI directory: $path" >&2
      exit 1
    fi
  done
  mkdir -p "$ROOT/models" "$ROOT/runtime"
}

download_ollama_installer() {
  INSTALLER_DIR=$(mktemp -d "${TMPDIR:-/tmp}/eotw-ollama-install.XXXXXX")
  "$PYTHON" -I -B - "$INSTALLER_DIR/install.sh" <<'PY'
import sys
import re
import urllib.parse
import urllib.request

url = 'https://ollama.com/install.sh'

def installer_location(value):
    parsed = urllib.parse.urlsplit(value)
    try:
        port = parsed.port
    except ValueError:
        return None
    if (parsed.scheme != 'https' or parsed.username or parsed.password or
            parsed.fragment or port not in (None, 443)):
        return None
    if (parsed.hostname == 'ollama.com' and parsed.path == '/install.sh' and
            not parsed.query):
        return 'source'
    if parsed.hostname == 'github.com' and not parsed.query:
        if parsed.path == '/ollama/ollama/releases/latest/download/install.sh':
            return 'latest'
        if re.fullmatch(r'/ollama/ollama/releases/download/[A-Za-z0-9][A-Za-z0-9._-]*/install[.]sh', parsed.path):
            return 'versioned'
    if (parsed.hostname == 'release-assets.githubusercontent.com' and parsed.query and
            re.fullmatch(r'/github-production-release-asset/[0-9]+/[0-9A-Fa-f-]+', parsed.path)):
        return 'asset'
    return None

class OfficialInstallerHttps(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        current = installer_location(req.full_url)
        target = installer_location(newurl)
        allowed = {
            'source': {'latest'},
            'latest': {'versioned', 'asset'},
            'versioned': {'asset'},
        }
        if target not in allowed.get(current, set()):
            raise ValueError('Ollama installer redirect left the trusted Ollama/GitHub HTTPS release chain')
        return super().redirect_request(req, fp, code, msg, headers, newurl)

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), OfficialInstallerHttps)
request = urllib.request.Request(url, headers={'User-Agent': 'EndOfWorldBot-optional-setup'})
with opener.open(request, timeout=30) as response:
    if response.status != 200 or installer_location(response.geturl()) is None:
        raise ValueError('Ollama installer did not come from the expected official GitHub release chain')
    body = response.read(1024 * 1024 + 1)
if len(body) > 1024 * 1024 or not body.startswith(b'#!'):
    raise ValueError('Ollama installer response was not a bounded shell script')
with open(sys.argv[1], 'xb') as output:
    output.write(body)
PY
}

setup_ai() {
  require_project_files
  cat <<EOF
Optional local AI
-----------------
Search and source citations already work without this step.
This option installs Ollama if needed and prepares the exact pinned 1.13 GB
AtomicChat LFM3 generation model. The model has safety-ablated weights and a
separate LFM Open License v1.0. Generated text is not search evidence.
Model store: $ROOT/models
Loopback only: $OLLAMA_URL
EOF
  if ! ask "Set up optional local AI now?"; then
    echo "Local AI skipped. Offline search is still ready."
    exit 2
  fi

  if ! command -v ollama >/dev/null 2>&1; then
    cat <<'EOF'
Ollama is not installed. Its official Linux installer comes from:
  https://ollama.com/install.sh
The project does not pin that installer's bytes. It is fetched over HTTPS and
saved before execution. Ollama's installer downloads its runtime and may ask
for your Linux/Administrator-equivalent password or configure its own service.
Ollama license: https://github.com/ollama/ollama/blob/main/LICENSE
EOF
    if ! ask "Download and run Ollama's official installer now?"; then
      echo "Ollama installation cancelled. Offline search is still ready."
      exit 2
    fi
    if ! download_ollama_installer; then
      echo "Could not download Ollama's installer. Check the connection and rerun local-ai.sh setup." >&2
      exit 1
    fi
    if ! sh "$INSTALLER_DIR/install.sh"; then
      echo "Ollama's installer did not finish. Offline search is unchanged; see its output and retry." >&2
      exit 1
    fi
    if ! command -v ollama >/dev/null 2>&1; then
      echo "Ollama still is not on PATH. Open a new WSL/Linux terminal and rerun local-ai.sh setup." >&2
      exit 1
    fi
  fi

  check_private_directories
  if server_ready; then
    cat <<EOF >&2
Port $PORT is already serving Ollama. Setup will not reuse an unknown server
because its model store could differ. Stop only your project-owned server with
Ctrl+C, then rerun: sh local-ai.sh setup
EOF
    exit 1
  fi

  SERVER_LOG=$(mktemp "$ROOT/runtime/local-ai.XXXXXX")
  echo "Starting a temporary project-owned Ollama server on numeric loopback."
  echo "It will stop when setup finishes; no existing server is selected."
  echo "Setup log: $SERVER_LOG"
  OLLAMA_HOST="127.0.0.1:$PORT" OLLAMA_MODELS="$ROOT/models" \
    ollama serve >>"$SERVER_LOG" 2>&1 &
  SERVER_PID=$!

  attempts=0
  while ! server_ready; do
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then
      echo "Ollama stopped before it was ready. See $SERVER_LOG; search remains available." >&2
      exit 1
    fi
    attempts=$((attempts + 1))
    if [ "$attempts" -ge 30 ]; then
      echo "Ollama did not become ready in 30 seconds. See $SERVER_LOG and retry." >&2
      exit 1
    fi
    sleep 1
  done

  if "$PYTHON" -I -B "$ROOT/model_setup.py" --fetch --test \
      --model-store "$ROOT/models" --ollama-url "$OLLAMA_URL"; then
    model_status=0
  else
    model_status=$?
  fi
  if [ "$model_status" -eq 2 ]; then
    echo "Model download cancelled. The base installation and any existing model files were kept."
    exit 2
  elif [ "$model_status" -ne 0 ]; then
    cat <<EOF >&2
Optional model setup did not complete. No substitute was selected and nothing
was deleted. Offline search still works. Review the message above, then resume:
  sh local-ai.sh setup
EOF
    exit 1
  fi

  cat <<EOF
Local AI is verified and ready for offline use.

First terminal:
  cd "$ROOT"
  sh local-ai.sh serve
Second terminal:
  cd "$ROOT"
  sh launch.sh ask "your question" --model '$MODEL_REFERENCE' --ollama-url $OLLAMA_URL/api/chat

Keep the first terminal open while using AI. Search needs no model or server.
EOF
}

serve_ai() {
  require_project_files
  if ! command -v ollama >/dev/null 2>&1; then
    echo "Ollama is missing. Run sh local-ai.sh setup while online first." >&2
    exit 1
  fi
  check_private_directories
  if server_ready; then
    echo "Port $PORT is already in use. Use the running project server or choose an unused EOTW_OLLAMA_PORT." >&2
    exit 1
  fi
  cat <<EOF
Starting project-owned Ollama on $OLLAMA_URL with $ROOT/models.
Keep this terminal open. Press Ctrl+C to stop Ollama.
In another terminal, ask with:
  sh launch.sh ask "your question" --model '$MODEL_REFERENCE' --ollama-url $OLLAMA_URL/api/chat
EOF
  exec env OLLAMA_HOST="127.0.0.1:$PORT" OLLAMA_MODELS="$ROOT/models" ollama serve
}

case "${1:-setup}" in
  setup) setup_ai ;;
  serve) serve_ai ;;
  *)
    echo "Usage: sh local-ai.sh [setup|serve]" >&2
    exit 2
    ;;
esac
