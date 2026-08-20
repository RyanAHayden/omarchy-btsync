# omarchy-btsync

Fixes the classic dual-boot Bluetooth annoyance: a device (AirPods, a mouse,
whatever) paired in both Windows and Linux gets a *different* pairing key on
each OS, so Linux says "wrong key" and forces a re-pair every boot.

This copies the link keys Windows already has into BlueZ, so Linux stops
generating its own. Adds a **Trigger → Hardware → Resync Bluetooth Keys**
entry to the Omarchy menu that does it in one click (asks for your sudo
password in a terminal, shows what changed, restarts bluetooth).

## Requirements

- Omarchy (uses `omarchy-launch-floating-terminal-with-presentation`, part
  of the Trigger menu)
- `chntpw` — reads the Windows registry hive without booting Windows:
  ```
  sudo pacman -S chntpw
  ```
- A dual-boot setup where the device is already paired in **both** Windows
  and Linux at least once

## Install

```bash
git clone <this-repo-url> ~/repos/omarchy-btsync
~/repos/omarchy-btsync/install.sh
```

This copies `btsync.py` and `btsync-run.sh` into `~/.local/bin` and adds a
menu entry to `~/.config/omarchy/extensions/omarchy-menu.jsonc` (only if it's
not already there — safe to re-run). No sudo needed for install; the scripts
only ask for sudo when you actually run the sync, because they need to
mount a partition and write to `/var/lib/bluetooth`.

### Manual install

If you'd rather not run a script against your menu config, do it by hand:

1. Copy `btsync.py` and `btsync-run.sh` to the same directory, e.g.
   `~/.local/bin/`, and `chmod +x` both.
2. Add this entry to `~/.config/omarchy/extensions/omarchy-menu.jsonc`,
   before the final `}`:
   ```jsonc
   "trigger.hardware.bluetooth-sync": {"icon":"󰂯","label":"Resync Bluetooth Keys","description":"Copy Bluetooth pairing keys from Windows so paired devices don't need re-pairing each boot","action":"omarchy-launch-floating-terminal-with-presentation 'sudo ~/.local/bin/btsync-run.sh'"},
   ```
   The menu hot-reloads on save.

## Use

Open the Omarchy Trigger menu → Hardware → **Resync Bluetooth Keys**. Or run
directly:

```bash
sudo ~/.local/bin/btsync-run.sh
```

## How it works

- `btsync-run.sh` mounts every NTFS partition on the system read-only, one
  at a time, and checks for `Windows/System32/config/SYSTEM`. The first
  match is the Windows install — disk device names like `/dev/nvme1n1p2`
  aren't stable across reboots, so it detects the right one fresh every run
  instead of hardcoding a path.
- `btsync.py` reads `BTHPORT\Parameters\Keys` out of that hive with
  `chntpw`'s `reged`, and for every device paired on both OSes, copies the
  16-byte classic (BR/EDR) link key into BlueZ's
  `/var/lib/bluetooth/<adapter>/<device>/info` — byte-for-byte, no
  reversal needed. Each `info` file is backed up to `info.bak` before being
  touched.
- Only classic BR/EDR keys are handled. BLE-only devices use a different,
  longer key structure (LTK/IRK) that this doesn't parse.

## Uninstall

```bash
rm ~/.local/bin/btsync.py ~/.local/bin/btsync-run.sh
```

Then remove the `trigger.hardware.bluetooth-sync` entry from
`~/.config/omarchy/extensions/omarchy-menu.jsonc`.
