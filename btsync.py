#!/usr/bin/env python3
"""Sync classic Bluetooth link keys from a mounted Windows SYSTEM hive into
Linux's BlueZ pairing files, so dual-booted devices don't need re-pairing.

Requires: chntpw (`sudo pacman -S chntpw`) and the Windows partition mounted
read-only somewhere, e.g.:
    sudo mkdir -p /mnt/windows
    sudo mount -o ro /dev/nvme0n1pX /mnt/windows

Usage:
    ./btsync.py /mnt/windows/Windows/System32/config/SYSTEM          # dry run
    sudo ./btsync.py /mnt/windows/Windows/System32/config/SYSTEM --apply
    sudo systemctl restart bluetooth
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

BT_DIR = Path("/var/lib/bluetooth")


def unwrap_continuations(text: str):
    buf = ""
    for line in text.splitlines():
        if buf:
            line = buf + line.strip()
            buf = ""
        if line.rstrip().endswith("\\"):
            buf = line.rstrip()[:-1]
            continue
        yield line
    if buf:
        yield buf


def export_keys(hive_path: Path) -> str:
    out = Path("/tmp/bt_keys.reg")
    text = ""
    for cs in ("ControlSet001", "ControlSet002"):
        subprocess.run(
            ["reged", "-x", str(hive_path), "HKEY_LOCAL_MACHINE\\SYSTEM",
             f"\\{cs}\\Services\\BTHPORT\\Parameters\\Keys", str(out)],
            check=True, capture_output=True, text=True,
        )
        text = out.read_text(errors="replace")
        if re.search(r"\[.*Keys\\[0-9a-fA-F]{12}\]", text):
            return text
    return text  # last attempt, may be empty


def parse_keys(reg_text: str) -> dict[str, dict[str, str]]:
    """adapter MAC (no colons, upper) -> {device MAC (no colons, upper): 32-hex link key}"""
    keys: dict[str, dict[str, str]] = {}
    adapter = None
    for line in unwrap_continuations(reg_text):
        line = line.strip()
        m = re.match(r"^\[.*\\Keys\\([0-9a-fA-F]{12})\]$", line)
        if m:
            adapter = m.group(1).upper()
            continue
        m = re.match(r'^"([0-9a-fA-F]{12})"=hex:(.+)$', line)
        if m and adapter:
            device = m.group(1).upper()
            raw = re.sub(r"[,\s]", "", m.group(2))
            if len(raw) == 32:  # classic BR/EDR link key is exactly 16 bytes; skip BLE key blobs
                keys.setdefault(adapter, {})[device] = raw.upper()
    return keys


def mac_colons(nocolon: str) -> str:
    return ":".join(nocolon[i:i + 2] for i in range(0, 12, 2))


def sync(keys: dict, apply: bool) -> None:
    changed = False
    for adapter_dir in sorted(BT_DIR.glob("*:*:*:*:*:*")):
        win_devices = keys.get(adapter_dir.name.replace(":", "").upper(), {})
        if not win_devices:
            continue
        for device_dir in sorted(p for p in adapter_dir.iterdir() if p.is_dir()):
            info = device_dir / "info"
            new_key = win_devices.get(device_dir.name.replace(":", "").upper())
            if not info.is_file() or not new_key:
                continue
            text = info.read_text()
            m = re.search(r"^Key=([0-9A-Fa-f]{32})$", text, re.MULTILINE)
            current = m.group(1).upper() if m else None
            if current == new_key:
                print(f"{device_dir.name}: already in sync")
                continue
            changed = True
            print(f"{device_dir.name}: {current or '(no key)'} -> {new_key}")
            if not apply:
                continue
            if "[LinkKey]" not in text:
                text = text.rstrip("\n") + f"\n\n[LinkKey]\nKey={new_key}\nType=4\nPINLength=0\n"
            elif m:
                text = text[:m.start()] + f"Key={new_key}" + text[m.end():]
            else:
                text = text.replace("[LinkKey]", f"[LinkKey]\nKey={new_key}", 1)
            shutil.copy(info, info.with_suffix(".info.bak"))
            info.write_text(text)
    if not changed:
        print("nothing to sync (already matching, or no shared paired devices found)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("system_hive", type=Path,
                     help="path to the mounted Windows SYSTEM hive, e.g. "
                          "/mnt/windows/Windows/System32/config/SYSTEM")
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry run)")
    args = ap.parse_args()

    if not args.system_hive.is_file():
        sys.exit(f"not found: {args.system_hive}")
    if shutil.which("reged") is None:
        sys.exit("chntpw not installed: sudo pacman -S chntpw")
    if args.apply and os.geteuid() != 0:
        sys.exit("--apply needs root (sudo), to write /var/lib/bluetooth")

    keys = parse_keys(export_keys(args.system_hive))
    if not keys:
        sys.exit("no classic (16-byte) link keys found in the hive — wrong hive path, "
                 "or these devices only paired over BLE")
    sync(keys, args.apply)
    if not args.apply:
        print("\ndry run only — rerun with sudo and --apply, then: sudo systemctl restart bluetooth")


if __name__ == "__main__":
    main()
