# Security & Hardware Safety Policy

S5 Unlocker interacts directly with Panasonic Lumix DC-S5 and DC-S5D cameras over Service Mode USB (`04DA:2370`) and loads native ARMv7-R `.S5P` plugins into shared camera RAM.

## Safety model

- **Try Now (temporary)** writes only to volatile camera RAM and makes zero flash writes. Removing the battery restores stock behavior immediately.
- **Always On (persistent)** writes only to the `postboot2` area after firmware signature checks, followed by full readback verification. Always select a factory recording mode, wait for card activity to stop, switch off, unplug USB-C, empty both SD card slots, and pull the battery for 5 seconds before upgrading or removing Always On.
- **Native plugins** share camera RAM with `S5UCORE.BIN` without hardware memory protection. Only run `.S5P` binaries you built yourself or received from a source you trust.
- **Diagnostics reports** (`docs/diagnostics.html`) redact common home directory paths, serial patterns, and long hex IDs locally in your browser before export, and never send data over the network. Always review exported JSON before posting publicly.

## Reporting a vulnerability or brick-risk bug

If you discover a flash-safety bug, unguarded firmware write, recovery failure, or security vulnerability in the web installer, Web AREA 14, or `S5U.BIN`/`S5UCORE.BIN`:

1. **Do not** publish weaponized payloads or unverified flash-write workarounds in public issues.
2. Use GitHub's **Private Vulnerability Reporting** ("Report a vulnerability" under the Security tab) if enabled on the repository.
3. If Private Vulnerability Reporting is unavailable, open a minimal public issue noting that you have a safety/security finding without posting exploit details, and wait for maintainer contact.

Include the affected file or version, exact reproduction conditions, and whether the issue was observed in simulation or on hardware.
