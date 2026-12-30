# v3.5 SDK reference plugin & replay

Reference plugin ([looks.c](looks.c)) and offline verification suite for the [v3.5 Camera SDK](../../sdk/SDK_3_5.md).

[Issue #74](https://github.com/rileydeacon/s5-unlocker/issues/74) by Roki inspired the LUT example and file format. This directory contains our independent C implementation and generated test tables.

## What lives where

- **Canonical SDK headers:** [sdk/v35_services.h](../../sdk/v35_services.h) and [sdk/colour_port.h](../../sdk/colour_port.h).
- **Camera runtime (built with `python3 -B source/build.py --v35`):** [source/v3/core/v35_runtime.h](../../source/v3/core/v35_runtime.h), [source/v3/core/s5_camera_hooks.h](../../source/v3/core/s5_camera_hooks.h), [source/v3/core/stage2_v35.s](../../source/v3/core/stage2_v35.s), and `#ifdef S5U_V35` wiring in `s5u_entry.c` / `s5p_host.c`.
- **Reference plugin & tests (here):** [looks.c](looks.c) (0 B static LUT BSS, dynamic `arena_alloc`, passive v1 OSD badge), [test_looks.c](test_looks.c), [build.py](build.py), [replay.py](replay.py), [comparison.py](comparison.py), and [discovery.py](discovery.py).

## Verification

- `python3 -B labs/check.py` (portable C11, runs on macOS, Linux, and Windows): tests [test_looks.c](test_looks.c) against [looks.c](looks.c) — legacy `api_minor` 0..15 rejection, dynamic allocation, duplicate style handling, S5 eligibility hooks, AREA 14 veto, and live `get_photo_style` OSD paint.
- `python3 -B labs/sdk/build.py` (macOS): reproduces the shipped 3.1.1 core byte-for-byte, compiles the native v3.5 core (`v35=True`), and packs both `looks.c` variants plus the rollback test plugin.
- `python3 -B verify.py --arm` (macOS + Unicorn 2.1.4): replays the shipped 3.1.1 core (`api_minor = 7`) and the compiled v3.5 core — exercising clean 3.1.1 rejection, post-init stock callbacks after stack clobbering, rollback after service claim + `arena_alloc`, [comparison.py](comparison.py) (132 synthetic inputs + AREA 14 veto), and [discovery.py](discovery.py).

## Hardware status

The v3.5 core wires real FW 2.9 SD asset enumeration, drop-in `.S5P` discovery, and `ISP_BACK` 3D LUT post-hooks (installed only when a `COLOUR_TABLE` owner registers), but has only been verified in offline compilation, C11 tests, and ARM emulation so far. The shipped 3.1.1 `S5-Plugin-Pack.zip` stays untouched until physical DC-S5/S5D hardware validation is complete.
