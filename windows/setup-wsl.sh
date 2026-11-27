#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Windows assistant's Linux-side, consent-first dependency and application setup.
set -eu

APP_SOURCE="${1:-}"
if [ -z "$APP_SOURCE" ] || [ ! -f "$APP_SOURCE/VERSION" ] || [ ! -f "$APP_SOURCE/RELEASE_FILES.txt" ] || [ ! -f "$APP_SOURCE/install.sh" ]; then
  echo "End of the World Bot setup could not find the installed release files." >&2
  exit 1
fi

VERSION=$(tr -d '[:space:]' < "$APP_SOURCE/VERSION")
BASE="$HOME/.local/share/end-of-world-bot"
DEST="$BASE/$VERSION"
CURRENT="$BASE/current"

ask() {
  printf '%s [y/N] ' "$1"
  IFS= read -r answer || answer=
  case "$answer" in y|Y|yes|YES|Yes) return 0 ;; *) return 1 ;; esac
}

python_ready() {
  command -v python3 >/dev/null 2>&1 && python3 -I -B - <<'PY'
import sqlite3
import sys
if sys.version_info < (3, 11):
    raise SystemExit(1)
db = sqlite3.connect(':memory:')
try:
    db.execute('CREATE VIRTUAL TABLE probe USING fts5(text)')
finally:
    db.close()
PY
}

run_as_root() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  else
    if ! command -v sudo >/dev/null 2>&1; then
      echo "sudo is missing. Ask the WSL/Linux owner to install the listed packages, then rerun setup." >&2
      return 1
    fi
    sudo "$@"
  fi
}

install_prerequisites() {
  if command -v apt-get >/dev/null 2>&1; then
    echo "Source: your Debian/Ubuntu distribution's configured APT repositories."
    echo "Packages: python3 python3-venv python3-pip poppler-utils ca-certificates"
    if ask "Install the missing base prerequisites with apt-get now?"; then
      if run_as_root apt-get update && run_as_root apt-get install -y python3 python3-venv python3-pip poppler-utils ca-certificates; then
        return 0
      fi
      echo "APT did not finish. Your existing files were kept; fix the package error above and rerun setup." >&2
      return 1
    fi
    return 2
  elif command -v dnf >/dev/null 2>&1; then
    echo "Source: your Fedora/RHEL-family distribution's configured DNF repositories."
    echo "Packages: python3 python3-pip poppler-utils ca-certificates"
    if ask "Install the missing base prerequisites with dnf now?"; then
      if run_as_root dnf install -y python3 python3-pip poppler-utils ca-certificates; then
        return 0
      fi
      echo "DNF did not finish. Your existing files were kept; fix the package error above and rerun setup." >&2
      return 1
    fi
    return 2
  fi
  cat <<'EOF'
No supported package manager was found. Install Python 3.11+ with SQLite FTS5
and Poppler (pdftotext) using your distribution's official package sources.
Ubuntu 24.04 LTS or newer is the recommended Windows/WSL choice. Then rerun setup.
EOF
  return 3
}

copy_missing() {
  python3 -I -B - "$1" "$2" <<'PY'
import os
import shutil
import sys
with open(sys.argv[1], 'rb') as source:
    fd = os.open(sys.argv[2], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, 'wb') as output:
        shutil.copyfileobj(source, output)
PY
}

restore_missing_optional_ai() {
  for name in local-ai.sh model_setup.py; do
    if [ -L "$DEST/$name" ]; then
      echo "Refusing a symlinked optional-AI helper: $DEST/$name" >&2
      return 1
    elif [ ! -e "$DEST/$name" ]; then
      if [ -L "$APP_SOURCE/$name" ] || [ ! -f "$APP_SOURCE/$name" ]; then
        echo "The installed release cannot repair missing optional-AI helper: $name" >&2
        return 1
      fi
      echo "Restoring only the missing optional-AI helper: $name"
      if ! copy_missing "$APP_SOURCE/$name" "$DEST/$name"; then
        echo "Could not restore $name. Existing files were kept; fix the reported error and rerun setup." >&2
        return 1
      fi
    elif [ ! -f "$DEST/$name" ]; then
      echo "Optional-AI helper is not a regular file: $DEST/$name" >&2
      return 1
    fi
  done
}

printf '\nEnd of the World Bot - Windows/WSL setup\n'
printf 'Release: %s\n\n' "$VERSION"
printf 'The base installation works offline after setup and needs no AI model.\n'

if ! python_ready || ! command -v pdftotext >/dev/null 2>&1; then
  cat <<'EOF'
Some base prerequisites are missing: Python 3.11+ with SQLite FTS5 and/or
Poppler PDF support. Installation uses the Internet and may ask for your Linux
password. Nothing is installed until you say yes.
EOF
  if install_prerequisites; then
    :
  else
    package_status=$?
    if [ "$package_status" -eq 2 ]; then
      echo "Setup stopped before changing Linux packages. Offline files were not installed."
      exit 2
    elif [ "$package_status" -eq 3 ]; then
      echo "Setup cannot install prerequisites automatically without APT or DNF; no package installation was attempted."
      exit 3
    fi
    exit 1
  fi
fi

if ! python_ready; then
  cat <<'EOF' >&2
Python 3.11+ with SQLite FTS5 is still unavailable. Ubuntu 22.04 normally has
an older Python; use a current Ubuntu 24.04 LTS WSL distribution or install a
trusted newer Python. No substitute runtime was selected.
EOF
  exit 1
fi
if ! command -v pdftotext >/dev/null 2>&1; then
  echo "Poppler pdftotext is still unavailable. Text search can be prepared manually; rerun setup after installing poppler-utils." >&2
  exit 1
fi

if [ -L "$DEST" ]; then
  echo "Refusing a symlinked installation destination: $DEST" >&2
  exit 1
elif [ -e "$DEST" ]; then
  if [ ! -f "$DEST/VERSION" ] || [ ! -f "$DEST/launch.sh" ] || [ "$(tr -d '[:space:]' < "$DEST/VERSION")" != "$VERSION" ]; then
    cat <<EOF >&2
A previous setup did not finish, and its files were kept at:
  $DEST
Do not delete any documents you added. Move that incomplete folder aside or ask
the project owner for recovery help, then run Windows Setup again.
EOF
    exit 1
  fi
  echo "Release $VERSION is already installed. Checking it without overwriting your files."
  if ! restore_missing_optional_ai; then
    exit 1
  fi
else
  echo "Installing the verified release into: $DEST"
  if ! (cd "$APP_SOURCE" && sh ./install.sh --dest "$DEST" --mode bot); then
    cat <<EOF >&2
The base installer did not finish. The new partial folder was kept for inspection:
  $DEST
Fix the reported problem. Move the incomplete folder aside before retrying;
no existing installation or documents should be deleted to force success.
EOF
    exit 1
  fi
fi

mkdir -p "$BASE"
if [ -L "$CURRENT" ]; then
  existing=$(readlink "$CURRENT")
  case "$existing" in
    "$BASE"/*)
      ln -sfn "$DEST" "$CURRENT"
      ;;
    *)
      echo "Kept the unrelated existing current link: $CURRENT"
      echo "Use the versioned installation path shown below."
      ;;
  esac
elif [ ! -e "$CURRENT" ]; then
  ln -s "$DEST" "$CURRENT"
else
  echo "Kept the existing non-link path: $CURRENT"
  echo "Use the versioned installation path shown below."
fi

printf '\nRunning the offline base self-check...\n'
if ! (cd "$DEST" && sh launch.sh doctor); then
  echo "The self-check failed. Your installation was kept; fix the reported prerequisite and rerun setup." >&2
  exit 1
fi

cat <<EOF
Base setup is complete. No AI model is required.
Your Linux installation is:
  $DEST
Put documents you are allowed to use in:
  $DEST/library/guides
Then run:
  cd "$DEST"
  sh launch.sh index
  sh launch.sh search "your question"

EOF

if [ ! -f "$DEST/local-ai.sh" ]; then
  echo "The optional local-AI helper is missing from this release. Base search remains ready." >&2
  exit 1
fi
if (cd "$DEST" && sh ./local-ai.sh setup); then
  ai_status=ready
else
  ai_code=$?
  if [ "$ai_code" -eq 2 ]; then
    ai_status=skipped
  else
    ai_status=failed
  fi
fi

if [ "$ai_status" = failed ]; then
  cat <<EOF >&2
Base setup succeeded, but optional local AI is not ready. Search and citations
remain available offline. Rerun Windows Setup to retry only the optional step,
or open Ubuntu and run:
  cd "$DEST"
  sh local-ai.sh setup
EOF
  exit 4
fi

if [ "$ai_status" = skipped ]; then
  echo "Setup finished with the offline base path. You can add local AI later with: sh $DEST/local-ai.sh setup"
else
  echo "Setup finished with offline search and verified optional local AI."
fi
