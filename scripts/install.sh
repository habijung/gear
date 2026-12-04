#!/usr/bin/env bash

# Gear ⚙️ - AI Agent Config Installer

if [[ ! -f gear.sh || ! -f scripts/gear_setup.py ]]; then
  echo "❌ Error: Please run this script from the 'gear' root directory."
  exit 1
fi

GEAR_PATH="$(pwd -P)"
if ! command -v python3 >/dev/null 2>&1 || ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))'; then
  echo "❌ python3 is required (3.8 or newer) for Gear setup and diagnosis."
  exit 1
fi

# Migration changes only local Gear resources, never the Pi packages.
case "${1:-}" in
  --preview|--activate|--cleanup|--runtime-check)
    exec python3 "$GEAR_PATH/scripts/gear_setup.py" "$@"
    ;;
esac

manage_pi_packages() {
  python3 "$GEAR_PATH/scripts/pi_packages.py" "$GEAR_PATH/agents/pi/packages.txt" "$@"
}

# Agents used on this PC, appended on install and edited by hand to remove one.
AGENTS_FILE="$HOME/.config/gear/agents"

mode=install
if [[ "${1:-}" == --check ]]; then
  mode=check
  shift
fi

for agent in "$@"; do
  case "$agent" in
    claude|agy|opencode|pi) ;;
    gemini) echo "❌ Gemini CLI was replaced by Antigravity CLI; use agy instead of gemini."; exit 1 ;;
    *) echo "❌ Unknown agent or option: $agent"; exit 1 ;;
  esac
done

# Explicit agents win; otherwise use the recorded list; otherwise all agents.
if [[ $# -eq 0 && ( -e "$AGENTS_FILE" || -L "$AGENTS_FILE" ) ]]; then
  if [[ ! -f "$AGENTS_FILE" || ! -r "$AGENTS_FILE" ]]; then
    echo "❌ Cannot read agent record: $AGENTS_FILE"
    exit 1
  fi
  # Default IFS trims surrounding spaces; strip CR from files saved with CRLF.
  while read -r agent || [[ -n "$agent" ]]; do
    agent="${agent%$'\r'}"
    agent="${agent%"${agent##*[![:space:]]}"}"
    case "$agent" in
      ''|'#'*) ;;
      claude|agy|opencode|pi) set -- "$@" "$agent" ;;
      gemini) echo "❌ Gemini CLI was replaced by Antigravity CLI; change gemini to agy in $AGENTS_FILE."; exit 1 ;;
      *) echo "❌ Unknown agent in $AGENTS_FILE: $agent"; exit 1 ;;
    esac
  done < "$AGENTS_FILE"
  if [[ $# -gt 0 ]]; then
    echo "ℹ️  Using recorded agents from $AGENTS_FILE: $*"
  fi
fi

with_pi=false
if [[ $# -eq 0 ]]; then
  with_pi=true
fi
for agent in "$@"; do
  if [[ "$agent" == pi ]]; then
    with_pi=true
  fi
done

if [[ "$mode" == check ]]; then
  errors=0
  python3 "$GEAR_PATH/scripts/gear_setup.py" --check "$@" || errors=1
  if [[ "$with_pi" == true ]]; then
    manage_pi_packages --check || errors=1
  fi
  if [[ $errors -eq 0 ]]; then
    echo "✨ All systems nominal! Gear-managed local checks passed (not a runtime or latest-version check)."
  fi
  exit "$errors"
fi

if [[ $# -eq 0 ]]; then
  echo "ℹ️  No agents specified. Defaulting to: claude, agy, opencode, pi"
  set -- claude agy opencode pi
fi

# Normalize agent lines and a missing final newline while merging; keep comments as written.
RECORD_AWK='{ sub(/\r$/, "") } /^[[:space:]]*#/ { print; next } NF { $1 = $1; if (!seen[$0]++) print }'

record_agents() {
  local merged
  if [[ -f "$AGENTS_FILE" ]]; then
    merged="$(printf '%s\n' "$@" | awk "$RECORD_AWK" "$AGENTS_FILE" -)" || return 1
  else
    merged="$(printf '%s\n' "$@" | awk "$RECORD_AWK" -)" || return 1
  fi
  # Write through the path so a symlinked record (e.g. dotfiles) stays a symlink.
  mkdir -p "${AGENTS_FILE%/*}" && printf '%s\n' "$merged" > "$AGENTS_FILE"
}

if [[ "$with_pi" == true ]] && ! manage_pi_packages --preflight; then
  echo "❌ Setup stopped: Pi package prerequisites are not satisfied."
  exit 1
fi

if ! python3 "$GEAR_PATH/scripts/gear_setup.py" --install "$@"; then
  exit 1
fi

if ! record_agents "$@"; then
  echo "⚠️  Could not record agents in $AGENTS_FILE; later runs without agents will use the default list."
fi

if [[ "$with_pi" == true ]] && ! manage_pi_packages; then
  echo "❌ Setup incomplete: Pi package setup failed. Existing successful steps are preserved."
  exit 1
fi

echo "🏁 Setup complete!"
