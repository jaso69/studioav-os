#!/usr/bin/env bash
# Rehace el logo de la pantalla de arranque a partir de logo.html. Solo al cambiar el logo.
set -euo pipefail
cd "$(dirname "$0")"
perfil=$(mktemp -d); trap 'rm -rf "$perfil"' EXIT
firefox --headless --no-remote --profile "$perfil" --window-size=1400,320 \
    --screenshot "$PWD/mkosi.extra/usr/share/plymouth/themes/studioav/studioav.png" "file://$PWD/logo.html"
