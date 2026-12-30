# S5 Unlocker 3.5 Camera SDK

v3.5 extends the existing `S5P_ABI_VER = 1` plugin interface with versioned runtime services, dynamic init-time arena allocation, drop-in `.S5P` discovery, and an extensible colour-table port — while keeping all 3.1.1 plugins binary-compatible.

> **Hardware status:** `docs/downloads/S5-Plugin-Pack.zip` remains the verified **3.1.1** release byte-for-byte. The v3.5 `S5UCORE.BIN` (`source/build.py --v35`) compiles cleanly and passes offline host tests, ELF validation, and ARM replay; physical DC-S5/S5D hardware validation is still required before replacing 3.1.1 in the shipped pack.

## Build the v3.5 core and a v3.5 plugin

```sh
# Build Stage-1 S5U.BIN, v3.5 S5UCORE.BIN, and the 5 stock plugins -> source/.build/v3/v35/
python3 -B source/build.py --v35

# Build the reference v3.5 multi-slot LUT plugin (0 B static LUT BSS)
python3 -B sdk/pack_s5p.py labs/sdk/looks.c --name looks --flags 0x4000 --out .build/LOOKS.S5P
```

Pass `--toolchain gcc` or `--toolchain llvm` on Linux/Windows (same toolchains as [SDK_3_1.md](SDK_3_1.md)).

## Unified ABI v1 + `query_service`

Include `sdk/v35_services.h` (and `sdk/colour_port.h` if claiming the colour-table port) and pack with `--flags 0x4000` (`S5P_CAP_V35_EXT`, combinable with any v1 capability flags):

1. **Safe 3.1.1 rejection:** `s5p_host_api_t` layout and lifetime are unchanged. During `s5p_plugin_init(api, hooks)`, a v3.5 core sets `api->api_minor = 0x80` (`S5P_API_MINOR_V35`) and passes an extended `s5p_v35_init_t` guarded by magic `"S535"` and version `1` in `hooks`. On an unmodified 3.1.1 core (`api_minor = 7`), `s5p_v35_query()` returns `NULL` immediately without reading past `s5p_hooks_t` or `s5p_host_api_t`.
2. **Core service (`S5U_SVC_CORE`, v1):**
   - `arena_alloc(bytes, align)` — init-only dynamic allocation from the 64 KiB plugin arena (aligned to actual arena addresses). Plugins allocate only the RAM needed for assets present on the card.
   - `assets.name(folder, index, dst, cap)`, `assets.read(folder, index, exact_size)`, `assets.crc32(data, size)` — init-only read access to `S5PLUG/<folder>/*` on the active SD slot.
3. **Colour-table port (`COLOUR_TABLE`, v1):**
   - `register_handler(fn)` — exclusive owner registration for the camera's 3D LUT stage (`ISP_BACK` photo + view/video builders on DC-S5 FW 2.9). The camera hooks install only when a plugin claims this port, and automatically defer to AREA 14 when an active AREA 14 grade owns the selected Photo Style.
4. **Full v1 hook access:** v3.5 plugins can register standard `s5p_hooks_t` callbacks (`on_standby_tick`, `on_osd_paint`, recording hooks) alongside v3.5 services.
5. **Automatic rollback:** If `s5p_plugin_init()` returns non-zero, the host zeroes and reclaims both static payload and dynamic `arena_alloc` memory and releases any service port claimed during init.

## Drop-in `.S5P` discovery

When `S5PLUG\LIST.TXT` is absent on the card, v3.5 `S5UCORE.BIN` scans `S5PLUG\*.S5P` (up to 8 valid plugins, sorted case-insensitively) and loads them automatically. Adding an explicit `LIST.TXT` — including an empty 0-byte `LIST.TXT` to disable plugins — always overrides auto-discovery.

## Reference example & tests

- Reference plugin: [labs/sdk/looks.c](../labs/sdk/looks.c) (dynamic 1-slot or 9-slot LUT loader + passive OSD indicator, 0 B static LUT BSS).
- Portable C11 host test: `python3 -B labs/check.py` (tests legacy `api_minor` 0..15 rejection, dynamic allocation, duplicate handling, S5 eligibility hooks, AREA 14 veto, and OSD paint).
- Offline ARMv7-R replay: `python3 -B verify.py --arm` (macOS + Unicorn 2.1.4; replays both the shipped 3.1.1 core and the freshly built v3.5 core).
