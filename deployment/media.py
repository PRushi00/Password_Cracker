"""Removable-media and filesystem-capability detection (Linux).

Two independent questions:

* :func:`is_removable` — is the project root on removable media? Determined by
  the *nature* of the backing block device (``/sys/block/<dev>/removable``),
  not by a hardcoded path or serial, so it survives a changed mount point or a
  restore to a different USB. A mount-prefix heuristic is the fallback.
* :func:`preserves_unix_perms` — can this filesystem enforce ``0600``? exFAT /
  FAT / NTFS cannot, so a plaintext credential written there is not protected
  by permissions (use an encrypted volume instead).

These are best-effort and Linux-specific; callers treat a negative removable
result as "refuse", and the perms result gates credential storage.
"""

from __future__ import annotations

import os
import stat
import tempfile

_REMOVABLE_MOUNT_PREFIXES = ("/run/media/", "/media/", "/mnt/")
_UNSAFE_FSTYPES = {"vfat", "fat", "fat32", "exfat", "ntfs", "ntfs3", "msdos"}


def _mountpoint(path: str) -> str:
    path = os.path.realpath(path)
    while not os.path.ismount(path):
        parent = os.path.dirname(path)
        if parent == path:
            break
        path = parent
    return path


def _mount_source_and_fstype(mountpoint: str) -> tuple[str, str] | None:
    """Return (source_device, fstype) for a mount point via /proc/self/mountinfo."""
    try:
        with open("/proc/self/mountinfo", encoding="utf-8") as fh:
            found = None
            for line in fh:
                parts = line.split(" ")
                if len(parts) < 10:
                    continue
                mp = parts[4].replace("\\040", " ")
                if mp != mountpoint:
                    continue
                try:
                    sep = parts.index("-")
                except ValueError:
                    continue
                fstype = parts[sep + 1]
                source = parts[sep + 2]
                found = (source, fstype)  # last match wins (overmounts)
            return found
    except OSError:
        return None


def _parent_block_device(source: str) -> str | None:
    """Map a partition device (/dev/sda1, /dev/nvme0n1p1) to its disk (sda)."""
    name = os.path.basename(source)
    sysfs = f"/sys/class/block/{name}"
    if not os.path.exists(sysfs):
        return None
    if os.path.exists(f"{sysfs}/partition"):
        target = os.path.realpath(sysfs)  # .../block/sda/sda1
        return os.path.basename(os.path.dirname(target))
    return name  # already a whole-disk device


def is_removable(path: str) -> tuple[bool, str]:
    mp = _mountpoint(path)
    info = _mount_source_and_fstype(mp)
    if info:
        source, _fstype = info
        parent = _parent_block_device(source)
        if parent:
            try:
                with open(f"/sys/block/{parent}/removable", encoding="utf-8") as fh:
                    if fh.read().strip() == "1":
                        return True, f"backing device '{parent}' is removable"
            except OSError:
                pass
    for prefix in _REMOVABLE_MOUNT_PREFIXES:
        if mp.startswith(prefix):
            return True, f"mounted under {prefix} (heuristic)"
    return False, f"'{mp}' does not appear to be removable media"


def fstype(path: str) -> str | None:
    info = _mount_source_and_fstype(_mountpoint(path))
    return info[1] if info else None


def preserves_unix_perms(path: str) -> bool:
    """Probe whether ``path``'s filesystem actually enforces 0600."""
    ft = fstype(path)
    if ft and ft.lower() in _UNSAFE_FSTYPES:
        return False
    try:
        fd, tmp = tempfile.mkstemp(dir=path)
        os.close(fd)
        try:
            os.chmod(tmp, 0o600)
            mode = stat.S_IMODE(os.stat(tmp).st_mode)
            return mode == 0o600
        finally:
            os.unlink(tmp)
    except OSError:
        return False
