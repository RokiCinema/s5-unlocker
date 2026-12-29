# S5 Labs

Experiments live here so contributors can test ideas, improve tools, or publish forks without destabilizing the [web installer](https://rileydeacon.github.io/s5-unlocker/) or 3.1.1 camera pack. Labs code may change or stop being maintained.

| Project | Start here | Evidence |
| --- | --- | --- |
| [v3.5 SDK preview](sdk/) | Dynamic `arena_alloc` + multi-slot LUT plugin on unified ABI v1 | Portable C11 host tests and ARM emulation |
| [Plugin examples](plugins/) | Temperature display and clip-name prefix prototypes | Offline builds |
| [LIMAT](limat/) | Explore the 12 colour-matrix coefficients and bench logs | Traced layout and recorded playback observation |

## Run the checks

From the repository root, run `python3 -B verify.py` with Python 3.9+, Node 24 (or macOS JavaScriptCore), and a C11 compiler (`cc` on macOS/Linux, `clang` on Windows; override via `CC`). This verifies release checksums, `.VLT` LUT generators, ARM installer stubs, Web installer + Diagnostics + Web AREA 14 engine and live-session tests (including 28 Rust-verified golden vectors and both 3.1.0 `.area14` regression fixtures), ELF32 parser tests, and portable `labs/sdk` and `labs/limat` checks.

| Extra option | Additional checks | Requirements |
| --- | --- | --- |
| `--mac` | Byte-identical rebuild of all 3.1.1 archives and camera binaries, plugin examples, and LIMAT C/ASan/UBSan tests | Reference Mac with Xcode 27.3 (27C47) and system Python 3.9.6 |
| `--arm` | Experimental v3.5 SDK ARM replay | macOS, Xcode CLT, and `unicorn==2.1.4` |

These checks use synthetic inputs or repository fixtures. No camera, mounted card, firmware dump, or network access is required.
