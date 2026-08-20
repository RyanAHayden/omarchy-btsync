#!/usr/bin/env bash
# Mounts the Windows partition, syncs Bluetooth link keys (btsync.py), unmounts,
# and restarts bluetooth. Run with sudo.
#
# How it picks the Windows partition: NVMe device names (/dev/nvme0n1 vs
# /dev/nvme1n1 etc.) are NOT stable across reboots -- the kernel assigns them
# in whatever order it probes the controllers. So instead of hardcoding a
# device path, this mounts every NTFS partition on the system read-only, one
# at a time, and checks for Windows/System32/config/SYSTEM. The first one
# that has it is the Windows install; the rest get unmounted immediately.
set -euo pipefail

MNT=/mnt/windows
HIVE_REL=Windows/System32/config/SYSTEM
SYNC="$(dirname "$(readlink -f "$0")")/btsync.py"

if [[ $EUID -ne 0 ]]; then
    echo "run with sudo" >&2
    exit 1
fi

mkdir -p "$MNT"

windows_part=""
for part in $(lsblk -rno NAME,FSTYPE | awk '$2=="ntfs"{print "/dev/"$1}'); do
    mount -o ro "$part" "$MNT"
    if [[ -f "$MNT/$HIVE_REL" ]]; then
        echo "Windows install found on $part"
        windows_part="$part"
        break
    fi
    umount "$MNT"
done

if [[ -z "$windows_part" ]]; then
    echo "no NTFS partition with a Windows install found" >&2
    exit 1
fi

python3 "$SYNC" "$MNT/$HIVE_REL" --apply
umount "$MNT"
systemctl restart bluetooth
echo "done"
