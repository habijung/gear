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

if [[ "${1:-}" == --check && $# -eq 1 ]]; then
  errors=0
  python3 "$GEAR_PATH/scripts/gear_setup.py" --check || errors=1
  manage_pi_packages --check || errors=1
  if [[ $errors -eq 0 ]]; then
    echo "✨ All systems nominal! Gear-managed local checks passed (not a runtime or latest-version check)."
  fi
  exit "$errors"
fi

if [[ $# -eq 0 ]]; then
  echo "ℹ️  No agents specified. Defaulting to: claude, gemini, opencode, pi"
  set -- claude gemini opencode pi
fi

with_pi=false
for agent in "$@"; do
  case "$agent" in
    pi) with_pi=true ;;
    claude|gemini|opencode) ;;
    *) echo "❌ Unknown agent or option: $agent"; exit 1 ;;
  esac
done

if [[ "$with_pi" == true ]] && ! manage_pi_packages --preflight; then
  echo "❌ Setup stopped: Pi package prerequisites are not satisfied."
  exit 1
fi

if ! python3 "$GEAR_PATH/scripts/gear_setup.py" --install "$@"; then
  exit 1
fi

if [[ "$with_pi" == true ]] && ! manage_pi_packages; then
  echo "❌ Setup incomplete: Pi package setup failed. Existing successful steps are preserved."
  exit 1
fi

echo "🏁 Setup complete!"
