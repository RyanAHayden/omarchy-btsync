#!/usr/bin/env bash
# Installs btsync into ~/.local/bin and adds a Trigger > Hardware menu entry.
# No sudo required to install — the scripts only ask for sudo when you
# actually run the sync from the menu.
set -euo pipefail

DEST=~/.local/bin
MENU=~/.config/omarchy/extensions/omarchy-menu.jsonc
SRC="$(dirname "$(readlink -f "$0")")"

mkdir -p "$DEST"
install -m755 "$SRC/btsync.py" "$SRC/btsync-run.sh" "$DEST/"
echo "installed $DEST/btsync.py and $DEST/btsync-run.sh"

if ! command -v reged >/dev/null; then
    echo "note: chntpw isn't installed. Run: sudo pacman -S chntpw"
fi

mkdir -p "$(dirname "$MENU")"
[[ -f "$MENU" ]] || printf '{\n}\n' >"$MENU"

python3 - "$MENU" "$DEST/btsync-run.sh" <<'PY'
import sys, pathlib

menu_path, run_script = pathlib.Path(sys.argv[1]), sys.argv[2]
entry_id = "trigger.hardware.bluetooth-sync"
text = menu_path.read_text()

if f'"{entry_id}"' in text:
    print("menu entry already present, skipping")
else:
    line = (
        f'  "{entry_id}": {{"icon":"\U000f00af","label":"Resync Bluetooth Keys",'
        '"description":"Copy Bluetooth pairing keys from Windows so paired devices '
        'don\'t need re-pairing each boot",'
        f'"action":"omarchy-launch-floating-terminal-with-presentation \'sudo {run_script}\'"}},\n'
    )
    idx = text.rfind("}")
    menu_path.write_text(text[:idx] + line + text[idx:])
    print(f"added menu entry to {menu_path}")
PY

echo "done — open the Omarchy Trigger menu > Hardware > Resync Bluetooth Keys"
