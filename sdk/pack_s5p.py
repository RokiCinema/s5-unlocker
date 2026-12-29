#!/usr/bin/env python3
"""Compile an ARMv7-R Thumb-2 C plugin and pack it into a relocatable .S5P file.

Offline only. Zero camera I/O, zero flash writes, zero Panasonic firmware bytes.
Uses two-base static linking (0x10000000 vs 0x20000000) to extract exact 32-bit
word relocations cleanly with:
  - macOS Xcode CLT (`xcrun clang` + `xcrun ld`, Mach-O; byte-identical to 3.1.1)
  - GNU Arm Embedded (`arm-none-eabi-gcc` + `arm-none-eabi-ld`, ELF32)
  - LLVM (`clang --target=armv7r-none-eabi` + `ld.lld`, ELF32)
"""
from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = pathlib.Path(__file__).resolve().parent
BUILD_PLUGINS = HERE.parent / ".build" / "plugins"

S5P_MAGIC = 0x31503553  # "S5P1"
S5P_ABI_VER = 1
S5P_HDR_FMT = "<IHHIIIII16s"
S5P_HDR_SIZE = struct.calcsize(S5P_HDR_FMT)
assert S5P_HDR_SIZE == 44

BASE_A = 0x10000000
BASE_B = 0x20000000
BASE_DELTA = BASE_B - BASE_A

ARM_FLAGS = (
    "-target", "armv7-apple-ios10.0",
    "-march=armv7-r",
    "-mthumb",
    "-mfloat-abi=soft",
    "-mabi=aapcs",
    "-mstack-alignment=8",
    "-ffixed-r9",
    "-mno-unaligned-access",
    "-Wno-incompatible-sysroot",
    "-mno-movt",
)
C_FLAGS = ("-std=c11", "-Wall", "-Wextra", "-Werror", "-Wframe-larger-than=384", "-Os")
BARE_FLAGS = (
    "-ffreestanding",
    "-fno-builtin",
    "-mdynamic-no-pic",
    "-fno-stack-protector",
    "-fno-unwind-tables",
    "-fno-asynchronous-unwind-tables",
    "-fno-jump-tables",
    "-fno-zero-initialized-in-bss",
    "-fno-common",
)

ELF_COMMON_FLAGS = (
    "-march=armv7-r",
    "-mthumb",
    "-mfloat-abi=soft",
    "-mabi=aapcs",
    "-ffixed-r9",
    "-mno-unaligned-access",
    "-ffreestanding",
    "-fno-builtin",
    "-fno-pic",
    "-fno-pie",
    "-fno-stack-protector",
    "-fno-unwind-tables",
    "-fno-asynchronous-unwind-tables",
    "-fno-jump-tables",
    "-fno-zero-initialized-in-bss",
    "-fno-common",
)
ELF_GCC_EXTRA = ("-mword-relocations", "-fno-tree-loop-distribute-patterns")
ELF_LLVM_EXTRA = ("--target=armv7r-none-eabi", "-mstack-alignment=8", "-mno-movt")

_ELF_RT_C = """#include <stddef.h>
#include <stdint.h>
void *memcpy(void *dst, const void *src, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    while (n--) *d++ = *s++;
    return dst;
}
void *memset(void *dst, int c, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    while (n--) *d++ = (uint8_t)c;
    return dst;
}
void *memmove(void *dst, const void *src, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    if (d < s) { while (n--) *d++ = *s++; }
    else if (d > s) { d += n; s += n; while (n--) *--d = *--s; }
    return dst;
}
"""


def detect_toolchain(requested: str = "auto") -> str:
    if requested != "auto":
        return requested
    if sys.platform == "darwin" and shutil.which("xcrun"):
        return "macos"
    if shutil.which("arm-none-eabi-gcc") and shutil.which("arm-none-eabi-ld"):
        return "gcc"
    if shutil.which("clang") and shutil.which("ld.lld"):
        return "llvm"
    raise RuntimeError(
        "No ARMv7-R toolchain found. Install Xcode CLT (macOS), "
        "arm-none-eabi-gcc (GNU Arm Embedded), or clang + ld.lld (LLVM)."
    )


def _flatten_sections(
    file_sections: list[tuple[int, bytes]],
    base: int,
    bss_start: int | None,
    bss_end: int,
) -> tuple[int, bytes, int]:
    if not file_sections:
        raise ValueError("no allocatable file-backed sections found")
    file_sections.sort(key=lambda x: x[0])
    origin = file_sections[0][0]
    if origin < base or (origin & 3) != 0:
        raise ValueError(f"invalid first section address 0x{origin:08X} for base 0x{base:08X}")
    max_end = max(addr + len(data) for addr, data in file_sections)
    if max_end - origin > 1024 * 1024:
        raise ValueError(f"section layout span {max_end - origin} B exceeds 1 MiB ceiling")

    image = bytearray()
    end = origin
    for addr, data in file_sections:
        if addr < end:
            raise ValueError("overlapping sections")
        image.extend(bytes(addr - end))
        image.extend(data)
        end = addr + len(data)

    while len(image) % 4:
        image.append(0)
    end = origin + len(image)

    bss_size = 0
    if bss_start is not None:
        if bss_start < end:
            raise ValueError("BSS overlaps file-backed payload")
        if bss_end - origin > 1024 * 1024:
            raise ValueError(f"total memory span including BSS ({bss_end - origin} B) exceeds 1 MiB ceiling")
        bss_size = ((bss_end - end) + 3) & ~3
    return origin, bytes(image), bss_size


def extract_macho_flat(blob: bytes, base: int) -> tuple[int, bytes, int]:
    """Flatten __TEXT/__DATA file-backed sections and measure __bss."""
    magic, cpu, _, filetype, ncmds, _, flags = struct.unpack_from("<7I", blob)
    if (magic, cpu, filetype) != (0xFEEDFACE, 12, 2) or (flags & 0x200000):
        raise ValueError("expected static non-PIE ARM32 Mach-O")

    file_sections: list[tuple[int, bytes]] = []
    bss_start: int | None = None
    bss_end: int = base
    cur = 28
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<2I", blob, cur)
        if cmd == 0x01:
            nsects = struct.unpack_from("<I", blob, cur + 48)[0]
            soff = cur + 56
            for _ in range(nsects):
                name, seg, addr, size, off, _, _, relocs, kind, _, _ = struct.unpack_from(
                    "<16s16s9I", blob, soff
                )
                soff += 68
                if size == 0:
                    continue
                name = name.rstrip(b"\0")
                seg = seg.rstrip(b"\0")
                if seg not in (b"__TEXT", b"__DATA"):
                    raise ValueError(f"unexpected segment {seg!r}/{name!r}")
                sec_type = kind & 0xFF
                if relocs:
                    raise ValueError(f"unresolved Mach-O relocs in {name!r}")
                if sec_type == 0x01:  # S_ZEROFILL (__bss / __common)
                    if bss_start is None or addr < bss_start:
                        bss_start = addr
                    bss_end = max(bss_end, addr + size)
                else:
                    if off + size > len(blob):
                        raise ValueError(f"section {name!r} not file-backed")
                    file_sections.append((addr, blob[off : off + size]))
        cur += cmdsize

    return _flatten_sections(file_sections, base, bss_start, bss_end)


def _parse_elf32_sections(blob: bytes) -> tuple[int, list[tuple[int, int, int, int, int, int, int, int, int, int]]]:
    if len(blob) < 52 or blob[:4] != b"\x7fELF":
        raise ValueError("expected 32-bit little-endian ARM ELF")
    ident, e_type, e_machine, _, e_entry, _, e_shoff, _, _, _, _, e_shentsize, e_shnum, _ = (
        struct.unpack_from("<16sHHIIIIIHHHHHH", blob, 0)
    )
    if ident[4] != 1 or ident[5] != 1 or e_type != 2 or e_machine != 40:
        raise ValueError("expected static little-endian ARM32 ELF executable")
    if e_shentsize != 40 or e_shoff == 0 or e_shoff + e_shnum * 40 > len(blob):
        raise ValueError("invalid ELF section header table")
    sections = [
        struct.unpack_from("<10I", blob, e_shoff + i * 40)
        for i in range(e_shnum)
    ]
    return e_entry, sections


def extract_elf_flat(blob: bytes, base: int) -> tuple[int, bytes, int]:
    """Flatten allocatable PROGBITS sections and measure NOBITS (.bss) from an ARM32 ELF."""
    _, sections = _parse_elf32_sections(blob)
    file_sections: list[tuple[int, bytes]] = []
    bss_start: int | None = None
    bss_end: int = base

    for _, sh_type, sh_flags, sh_addr, sh_off, sh_size, _, _, _, _ in sections:
        if (sh_flags & 0x2) == 0 or sh_size == 0:  # SHF_ALLOC
            continue
        if sh_type == 8:  # SHT_NOBITS (.bss)
            if bss_start is None or sh_addr < bss_start:
                bss_start = sh_addr
            bss_end = max(bss_end, sh_addr + sh_size)
        elif sh_type == 1:  # SHT_PROGBITS (.text / .rodata / .data)
            if sh_off + sh_size > len(blob):
                raise ValueError(f"ELF section at 0x{sh_addr:08X} extends past EOF")
            file_sections.append((sh_addr, blob[sh_off : sh_off + sh_size]))
        else:
            raise ValueError(f"unexpected allocatable ELF section type {sh_type} at 0x{sh_addr:08X}")

    return _flatten_sections(file_sections, base, bss_start, bss_end)


def find_elf_entry_offset(
    blob: bytes, origin: int, payload_len: int | None = None, symbol: str = "s5p_plugin_init"
) -> int:
    """Locate Thumb function `s5p_plugin_init` in an ARM32 ELF .symtab (pure Python)."""
    _, sections = _parse_elf32_sections(blob)
    matches: list[int] = []
    want = {symbol.encode("ascii"), ("_" + symbol).encode("ascii")}

    for _, sh_type, _, _, sh_off, sh_size, sh_link, _, _, sh_entsize in sections:
        if sh_type != 2 or sh_entsize < 16:  # SHT_SYMTAB
            continue
        if sh_off + sh_size > len(blob):
            raise ValueError("ELF symtab extends past EOF")
        if sh_link >= len(sections):
            raise ValueError("ELF symtab has invalid strtab link")
        _, _, _, _, str_off, str_size, _, _, _, _ = sections[sh_link]
        if str_off + str_size > len(blob):
            raise ValueError("ELF strtab extends past EOF")
        strtab = blob[str_off : str_off + str_size]
        for off in range(sh_off, sh_off + sh_size - sh_entsize + 1, sh_entsize):
            st_name, st_value, _, st_info, _, st_shndx = struct.unpack_from("<IIIBBH", blob, off)
            if st_shndx == 0 or st_shndx >= len(sections) or st_name >= len(strtab):
                continue
            end = strtab.find(b"\0", st_name)
            name = strtab[st_name:end] if end >= 0 else strtab[st_name:]
            if name in want:
                if (st_info & 0xF) != 2:  # STT_FUNC
                    raise ValueError(f"{symbol} must be STT_FUNC (got type {st_info & 0xF})")
                if (st_value & 1) == 0:
                    raise ValueError(f"{symbol} (0x{st_value:08X}) must be a Thumb function (odd address)")
                _, sec_type, sec_flags, sec_addr, _, sec_size, _, _, _, _ = sections[st_shndx]
                if sec_type != 1 or (sec_flags & 0x6) != 0x6:  # SHT_PROGBITS + SHF_ALLOC|SHF_EXECINSTR
                    raise ValueError(f"{symbol} must reside in an allocatable executable section")
                sym_addr = st_value & ~1
                if sym_addr < sec_addr or sym_addr >= sec_addr + sec_size:
                    raise ValueError(
                        f"{symbol} (0x{sym_addr:08X}) outside its declared section "
                        f"0x{sec_addr:08X}..0x{sec_addr + sec_size:08X}"
                    )
                matches.append(sym_addr)

    if len(matches) != 1:
        raise ValueError(f"expected exactly one {symbol} symbol in ELF, found {len(matches)}")
    addr = matches[0]
    if addr < origin:
        raise ValueError(f"{symbol} (0x{addr:08X}) below origin 0x{origin:08X}")
    rel = addr - origin
    if payload_len is not None and rel >= payload_len:
        raise ValueError(f"{symbol} (+0x{rel:X}) outside payload ({payload_len} B)")
    return rel


def find_entry_offset(macho: pathlib.Path, origin: int) -> int:
    nm = subprocess.check_output(["xcrun", "nm", "-n", str(macho)], text=True)
    matches = re.findall(r"^([0-9a-fA-F]+) [TtSs] _s5p_plugin_init$", nm, re.M)
    if len(matches) != 1:
        raise ValueError(f"expected exactly one _s5p_plugin_init symbol, found {len(matches)}")
    addr = int(matches[0], 16) & ~1
    if addr < origin:
        raise ValueError(f"_s5p_plugin_init (0x{addr:08X}) below origin 0x{origin:08X}")
    return addr - origin


def diff_relocations(origin_a: int, buf_a: bytes, buf_b: bytes) -> tuple[bytes, list[int]]:
    """Extract exact 32-bit word relocations by comparing BASE_A and BASE_B links."""
    if len(buf_a) != len(buf_b) or (len(buf_a) % 4) != 0:
        raise ValueError("two-base link sizes diverged or unaligned")
    payload = bytearray(buf_a)
    relocs: list[int] = []
    for word_idx in range(len(buf_a) // 4):
        off = word_idx * 4
        wa = struct.unpack_from("<I", buf_a, off)[0]
        wb = struct.unpack_from("<I", buf_b, off)[0]
        if wa == wb:
            continue
        if ((wb - wa) & 0xFFFFFFFF) == BASE_DELTA:
            if word_idx > 0xFFFF:
                raise ValueError(f"reloc word index {word_idx} exceeds uint16_t")
            struct.pack_into("<I", payload, off, (wa - origin_a) & 0xFFFFFFFF)
            relocs.append(word_idx)
        else:
            raise ValueError(
                f"non-word relocation at +0x{off:X}: A=0x{wa:08X}, B=0x{wb:08X} "
                "(check for split MOVW/MOVT or PC-out-of-range)"
            )
    return bytes(payload), relocs


def _elf_linker_script(base: int) -> str:
    return (
        "ENTRY(s5p_plugin_init)\n"
        "SECTIONS {\n"
        f"  . = 0x{base:08X};\n"
        "  .text : { *(.text .text.*) }\n"
        "  .rodata : ALIGN(4) { *(.rodata .rodata.*) }\n"
        "  .data : ALIGN(4) { *(.data .data.*) }\n"
        "  .bss (NOLOAD) : ALIGN(4) { *(.bss .bss.* COMMON) }\n"
        "  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .ARM.attributes .comment .note*) }\n"
        "}\n"
    )


def build_plugin(
    src_c: pathlib.Path,
    out_s5p: pathlib.Path,
    name: str,
    flags: int,
    toolchain: str = "auto",
    include_dirs: list[pathlib.Path] | None = None,
) -> dict:
    if not (1 <= len(name) < 16):
        raise ValueError("plugin name must be 1..15 ASCII chars")
    tc = detect_toolchain(toolchain)
    out_s5p.parent.mkdir(parents=True, exist_ok=True)
    inc_flags = [f"-I{HERE}"] + [f"-I{p}" for p in (include_dirs or ())]

    with tempfile.TemporaryDirectory(prefix="s5p-build-") as td:
        work = pathlib.Path(td)
        obj = work / "plugin.o"

        if tc == "macos":
            subprocess.run(
                [
                    "xcrun", "clang",
                    *ARM_FLAGS, *C_FLAGS, *BARE_FLAGS,
                    "-DS5U_CAMERA",
                    *inc_flags,
                    "-c", str(src_c),
                    "-o", str(obj),
                ],
                check=True,
            )

            def link_at(base: int, out_name: str) -> pathlib.Path:
                macho = work / out_name
                subprocess.run(
                    [
                        "xcrun", "ld", "-arch", "armv7", "-static", "-no_pie", "-no_uuid",
                        "-pagezero_size", "0",
                        "-segalign", "0x10",
                        "-segaddr", "__TEXT", hex(base),
                        "-e", "_s5p_plugin_init",
                        "-o", str(macho), str(obj),
                    ],
                    check=True,
                )
                return macho

            macho_a = link_at(BASE_A, "a.macho")
            macho_b = link_at(BASE_B, "b.macho")

            origin_a, buf_a, bss_a = extract_macho_flat(macho_a.read_bytes(), BASE_A)
            origin_b, buf_b, bss_b = extract_macho_flat(macho_b.read_bytes(), BASE_B)
            if bss_a != bss_b or ((origin_b - origin_a) & 0xFFFFFFFF) != BASE_DELTA:
                raise ValueError(f"two-base layout diverged: bss={bss_a}/{bss_b}, origin=0x{origin_a:X}/0x{origin_b:X}")
            entry_off = find_entry_offset(macho_a, origin_a)
        elif tc in ("gcc", "llvm"):
            cc = ["arm-none-eabi-gcc", *ELF_GCC_EXTRA] if tc == "gcc" else ["clang", *ELF_LLVM_EXTRA]
            ld = "arm-none-eabi-ld" if tc == "gcc" else "ld.lld"
            subprocess.run(
                [
                    *cc, *ELF_COMMON_FLAGS, *C_FLAGS,
                    "-DS5U_CAMERA",
                    *inc_flags,
                    "-c", str(src_c),
                    "-o", str(obj),
                ],
                check=True,
            )

            rt_c = work / "elf_rt.c"
            rt_o = work / "elf_rt.o"
            rt_c.write_text(_ELF_RT_C, encoding="ascii")
            subprocess.run(
                [
                    *cc, *ELF_COMMON_FLAGS, *C_FLAGS, "-ffunction-sections",
                    "-c", str(rt_c), "-o", str(rt_o),
                ],
                check=True,
            )

            def link_elf(base: int, stem: str) -> bytes:
                lds = work / f"{stem}.ld"
                elf = work / f"{stem}.elf"
                lds.write_text(_elf_linker_script(base), encoding="ascii")
                subprocess.run(
                    [ld, "-T", str(lds), "-nostdlib", "--gc-sections", "-o", str(elf), str(obj), str(rt_o)],
                    check=True,
                )
                return elf.read_bytes()

            elf_a = link_elf(BASE_A, "a")
            elf_b = link_elf(BASE_B, "b")
            origin_a, buf_a, bss_a = extract_elf_flat(elf_a, BASE_A)
            origin_b, buf_b, bss_b = extract_elf_flat(elf_b, BASE_B)
            if bss_a != bss_b or ((origin_b - origin_a) & 0xFFFFFFFF) != BASE_DELTA:
                raise ValueError(f"two-base layout diverged: bss={bss_a}/{bss_b}, origin=0x{origin_a:X}/0x{origin_b:X}")
            entry_off = find_elf_entry_offset(elf_a, origin_a, payload_len=len(buf_a))
        else:
            raise ValueError(f"unknown toolchain {tc!r}")

        payload, relocs = diff_relocations(origin_a, buf_a, buf_b)

    reloc_bytes = b"".join(struct.pack("<H", r) for r in relocs)
    body = reloc_bytes + payload
    crc = zlib.crc32(body) & 0xFFFFFFFF
    name_bytes = name.encode("ascii").ljust(16, b"\0")
    hdr = struct.pack(
        S5P_HDR_FMT,
        S5P_MAGIC,
        S5P_ABI_VER,
        flags,
        len(payload),
        bss_a,
        entry_off,
        len(relocs),
        crc,
        name_bytes,
    )
    blob = hdr + body
    if len(blob) > 20992:
        print(
            f"WARNING: {out_s5p.name} ({len(blob)} B) exceeds Stage-2 LIST.TXT limit (20992 B)",
            file=sys.stderr,
        )
    if len(payload) + bss_a > 65536:
        print(
            f"WARNING: {out_s5p.name} RAM footprint ({len(payload) + bss_a} B) exceeds 64 KiB Stage-2 arena",
            file=sys.stderr,
        )
    out_s5p.write_bytes(blob)
    return {
        "out": str(out_s5p),
        "total_bytes": len(blob),
        "payload_size": len(payload),
        "bss_size": bss_a,
        "entry_off": entry_off,
        "reloc_count": len(relocs),
        "crc32": crc,
        "flags": flags,
        "name": name,
        "toolchain": tc,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Compile and pack an ARMv7-R .S5P plugin")
    ap.add_argument("source", type=pathlib.Path)
    ap.add_argument("--name", required=True, help="Short plugin ID (1..15 ASCII chars)")
    ap.add_argument("--flags", type=lambda s: int(s, 0), default=0, help="S5P_CAP_* bitmask")
    ap.add_argument("--out", type=pathlib.Path, default=None)
    ap.add_argument("--toolchain", choices=("auto", "macos", "gcc", "llvm"), default="auto")
    ap.add_argument("-I", "--include", action="append", type=pathlib.Path, default=[], help="Extra include directory")
    args = ap.parse_args()
    out = args.out or (BUILD_PLUGINS / f"{args.name.upper()}.S5P")
    info = build_plugin(args.source, out, args.name, args.flags, toolchain=args.toolchain, include_dirs=args.include)
    print(
        f"Packed {out.name} ({info['toolchain']}): {info['total_bytes']} B "
        f"(payload={info['payload_size']} B, bss={info['bss_size']} B, "
        f"relocs={info['reloc_count']}, entry=+0x{info['entry_off']:X}, "
        f"crc32=0x{info['crc32']:08X})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
