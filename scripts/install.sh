#!/usr/bin/env bash
set -euo pipefail

repo=https://github.com/luca-labarbera/CapCutMCP-unofficial.git
install_dir="${XDG_DATA_HOME:-$HOME/.local/share}/capcut-mcp-unofficial"
skill_dir="${CODEX_HOME:-$HOME/.codex}/skills/capcut-mcp-unofficial"

if [[ "$(uname -s)" != Darwin ]]; then
  printf '%s\n' 'CapCutMCP-unofficial targets CapCut Desktop on macOS.' >&2
  exit 1
fi
for command in git codex; do
  if ! command -v "$command" >/dev/null; then
    printf 'Install %s first, then run this installer again.\n' "$command" >&2
    exit 1
  fi
done

if [[ -x /opt/homebrew/bin/brew ]] || [[ -x /usr/local/bin/brew ]]; then
  export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
fi
packages=()
if ! command -v python3 >/dev/null || ! python3 -c 'import sys; assert sys.version_info >= (3,10)' 2>/dev/null; then
  packages+=(python)
fi
if ! command -v ffprobe >/dev/null; then
  packages+=(ffmpeg)
fi
if (( ${#packages[@]} )); then
  if ! command -v brew >/dev/null; then
    printf '%s\n' 'Install Python 3.10+ and FFmpeg, or install Homebrew and run this again.' >&2
    exit 1
  fi
  brew install "${packages[@]}"
  export PATH="$(brew --prefix)/bin:$PATH"
fi

skill_source="$install_dir/skills/capcut-mcp-unofficial"
if [[ -e "$skill_dir" || -L "$skill_dir" ]]; then
  if [[ ! -L "$skill_dir" || "$(readlink "$skill_dir")" != "$skill_source" ]]; then
    printf 'A different skill already exists at %s.\n' "$skill_dir" >&2
    exit 1
  fi
fi
if [[ -d "$install_dir/.git" ]]; then
  if [[ "$(git -C "$install_dir" remote get-url origin)" != "$repo" ]]; then
    printf 'A different repository already exists at %s.\n' "$install_dir" >&2
    exit 1
  fi
  git -C "$install_dir" pull --ff-only origin main
else
  mkdir -p "$(dirname "$install_dir")"
  git clone --depth 1 "$repo" "$install_dir"
fi

python3 -m venv "$install_dir/.venv"
"$install_dir/.venv/bin/python" -m pip install -r "$install_dir/requirements.txt" -r "$install_dir/requirements-mcp.txt"
codex mcp add capcut-mcp-unofficial --env "PATH=$PATH" -- "$install_dir/.venv/bin/python" "$install_dir/mcp_server.py"
mkdir -p "$(dirname "$skill_dir")"
if [[ ! -L "$skill_dir" ]]; then
  ln -s "$skill_source" "$skill_dir"
fi
codex mcp get capcut-mcp-unofficial
printf '\nCapCutMCP-unofficial is installed. Open a new Codex chat to use it.\n'
