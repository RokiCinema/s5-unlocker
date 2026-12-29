# v3.5 SDK preview

**Question** — Can a plugin author ship a feature update (like expanding from 1 LUT slot to 9) while everyone keeps the same `S5UCORE.BIN`, without breaking legacy plugins or losing OSD/lifecycle hooks?

[Issue #74](https://github.com/rileydeacon/s5-unlocker/issues/74) by Roki inspired the LUT example and file format. This directory contains our independent C implementation and generated test tables.

## Architecture (unified ABI v1 + `query_service`)

1. **Single ABI (`S5P_ABI_VER = 1`) with unambiguous handshake**: [v35_services.h](v35_services.h) keeps `s5p_host_api_t` layout and lifetime completely intact. Legacy 3.1.1 plugins continue receiving the persistent `&host->api` pointer at `api_minor = 7` (and `11` for `AREA14`). New v3.5 plugins set the non-exclusive `S5P_CAP_V35_EXT` flag (`1 << 14`); during `s5p_plugin_init(api, hooks)`, a v3.5 core raises `api_minor` to `0x80` and passes an extended `s5p_v35_init_t` (guarded by magic `"S535"` + version) in `hooks` while keeping `api` pointing to persistent host storage. On an unmodified 3.1.1 core (`api_minor = 7`), `s5p_v35_query()` returns `NULL` immediately without reading past `s5p_hooks_t` or `s5p_host_api_t`.
2. **Dynamic init-time `arena_alloc`**: `S5U_SVC_CORE` (v1) provides `arena_alloc(bytes, align)` (aligned against actual arena addresses) and init-only `S5uAssets` (`name`, `read`, `crc32`). [looks.c](looks.c) has 0 B static LUT BSS and allocates only the RAM needed for LUT files present on the card (~4.4 KiB per look instead of 39.4 KiB), leaving ~41 KiB free alongside the stock pack when one look is loaded. Failed init automatically rolls back static payload, dynamic `arena_alloc` bytes, and any claimed service ports.
3. **Camera hooks compiled into `S5UCORE.BIN` (no 3rd binary)**: [s5_camera_hooks.h](s5_camera_hooks.h) compiles the DC-S5 eligibility checks (including the AREA 14 veto) directly into the experimental `S5UCORE.BIN`, keeping two system files on the SD card (`S5U.BIN` + `S5UCORE.BIN`). Future camera models compile their own `S5UCORE.BIN` implementing the same service IDs so plugins stay binary-portable.
4. **Zero-config discovery policy**: [discovery.py](discovery.py) models dropping the default `LIST.TXT` in v3.5 so photographers can drop `.S5P` files directly into `S5PLUG/` (while keeping explicit `LIST.TXT`, including an empty file, as an override).

## Verification

- Run `python3 -B labs/check.py` (portable C11, runs on macOS, Linux, and Windows) to test [test_looks.c](test_looks.c) against [looks.c](looks.c) (legacy `api_minor` 0..15 rejection, dynamic allocation, duplicate style handling, S5 eligibility hooks, AREA 14 veto, and simultaneous v1 `on_osd_paint`).
- Run `python3 -B verify.py --arm` (macOS + Unicorn 2.1.4) to run [replay.py](replay.py) against a temporary experimental ARMv7-R `S5UCORE.BIN` — exercising real 3.1.1 rejection (`api_minor = 7`), post-init stock callbacks after stack clobbering, rollback after service claim + `arena_alloc`, [comparison.py](comparison.py) (132 synthetic inputs + AREA 14 veto), and [discovery.py](discovery.py).

## Simulation vs. camera integration status

The eligibility hooks in [s5_camera_hooks.h](s5_camera_hooks.h) and service registry in [runtime.h](runtime.h) compile into the experimental ARMv7-R core and are verified under offline replay (`replay.py` calls `s5u_v35_setup` and `s5u_v35_dispatch_*` explicitly). Live camera bootstrap wiring inside `s5u_entry.c`, real CFS directory iteration for `S5uAssets`, live firmware event hook integration, and DC-S5/S5D hardware endurance testing remain open before a v3.5 camera release. The 3.1.1 pack does not include v3.5 services, and service IDs/layouts may still change before v3.5 freezes.
