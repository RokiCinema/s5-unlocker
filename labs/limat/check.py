"""Offline DC-S5 evidence checks. Optional macOS registry inventory, no USB transfers."""
import argparse
import os
import plistlib
import subprocess
from pathlib import Path
from struct import unpack_from

SERVICE = (0x04DA, 0x2370)


def inventory(entries):
    # ioreg can include a nested USB device under both a hub and its own root.
    matches = set()
    pending = list(entries)
    while pending:
        entry = pending.pop()
        pending.extend(entry.get("IORegistryEntryChildren", ()))
        if (entry.get("idVendor"), entry.get("idProduct")) == SERVICE:
            key = entry.get("IORegistryEntryID")
            if not isinstance(key, int):
                raise ValueError("Cannot distinguish service devices")
            matches.add(key)
    return len(matches)


def offline():
    sample = dict(idVendor=SERVICE[0], idProduct=SERVICE[1], IORegistryEntryID=1)
    hub = dict(IORegistryEntryChildren=[sample])
    cases = [([], 0), ([dict(sample, idProduct=1)], 0), ([hub, sample], 1),
             ([sample, dict(sample, IORegistryEntryID=2)], 2)]
    for devices, expected in cases:
        if inventory(plistlib.loads(plistlib.dumps(devices))) != expected:
            raise ValueError("Registry fixture failed")

    if not os.getenv("LIMAT_EVIDENCE"):
        print("PASS synthetic USB inventory. Skipping optional captures. See LIMAT_EVIDENCE in README.md.")
        return
    ARCHIVE = Path(os.environ["LIMAT_EVIDENCE"])
    base = ARCHIVE / "s5-unlocker-exp/.build"
    for label in ("like709_isp4", "vlog_isp4", "vlog_isp5"):
        shadow = (base / f"lv_{label}_08AB30E0.bin").read_bytes()
        hardware = (base / f"lv_{label}_7B198000.bin").read_bytes()
        # Offsets in archived files only. Never treat RAM and hardware as interchangeable.
        state = unpack_from("<I12hI", hardware, 0xAC)
        route = unpack_from("<I4xI", hardware, 0x3AC)
        if state != unpack_from("<I12hI", shadow, 0x7C) or route != unpack_from("<II", shadow, 0x14C):
            raise ValueError(f"{label} paired states disagree")
        if state != (16,) + (0,) * 13 or route != (0x11100, 4):
            raise ValueError(f"{label} unexpected historical baseline")
        print(label, "paired baseline matches, bypass on, enable off, coefficients zero")

    batch = ARCHIVE / "dumps/mc801-2.9-20261209T2038-v3-readonly"
    for label in ("6a_vlog", "6b_like709"):
        data = (batch / f"batch{label}_08A00000_8m.bin").read_bytes()
        state = unpack_from("<I12hI", data, 0xB315C)
        if state != (16,) + (0,) * 13 or unpack_from("<I", data, 0xB3230)[0] & 4:
            raise ValueError(f"{label} unexpected shadow state")
        print(label, "shadow bypass clear, enable off, coefficients zero, no matching hardware sample")

    print("Signed truncation model only. Actual Movie precision unknown.")
    print(" input    9b   10b   11b   12b   16b")
    for value in (2048, 1024, 128, -128):
        row = [value]
        for width in (9, 10, 11, 12, 16):
            half = 1 << (width - 1)
            row.append((value + half) % (2 * half) - half)
        print("".join(f"{v:6}" for v in row))
    print("Archive and simulated inventory checks passed. No camera tested.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", action="store_true",
                        help="count Panasonic service devices in the Mac registry only")
    args = parser.parse_args()
    if not args.inventory:
        offline()
        return
    raw = subprocess.check_output(["/usr/sbin/ioreg", "-a", "-r", "-c", "IOUSBHostDevice"],
                                  timeout=10)
    count = inventory(plistlib.loads(raw))
    if count != 1:
        raise SystemExit(f"Stop. Expected one Panasonic service device, found {count}.")
    print("One Panasonic service device listed. Body, firmware, plugin state and LIMAT remain unverified.")


if __name__ == "__main__":
    main()
