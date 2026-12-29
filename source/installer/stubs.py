#!/usr/bin/env python3
"""Auditable ARM Thumb-2 source for the WebUSB installer's RAM and flash stubs.

Generates the exact 16-bit halfword arrays embedded in docs/index.html under
PB2_DATA.flash_stub_16k and PB2_DATA.ram_stub_hws.

Run with --verify to confirm byte-for-byte identity against docs/index.html.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]

RAM_STUB_BASE = 0x070DD000
RAM_STUB_MAX_BYTES = 0x180   # 384 B @ 0x870DD000..0x870DD17F (STATUS_ADDR @ 0x870DD180)
RAM_MAGIC = 0x52414D32       # "RAM2"
FLASH_DONE_MAGIC = 0x464C444E  # "FLDN"
RAM_RC_BAD_MAGIC = 0xBAD52101
RAM_CMD_U32_OFF = 0x0010
RAM_CMD_U16_OFF = 0x0800
RAM_CMD_COPY_OFF = 0x1100

IMG_SIZE_HYBRID = 0x4000
COPY_DST_UNCACHED = 0x870DD200
M7_CLONE_STRUCT_LEN = 0x2CC
M7_CLONE_TBL_UNCACHED = 0x870DE9E0
DIR1_STOCK_LEN = 0x30C
DIR1_STOCK_SRC = 0x86FAFCBC
DIR1_UNCACHED = 0x870DE13C


def enc_ldr_pc(pc: int, target: int, rt: int) -> int:
    base = (pc + 4) & ~3
    off = target - base
    assert 0 <= off <= 1020 and (off & 3) == 0, f"ldr_pc range {off}"
    return 0x4800 | (rt << 8) | (off >> 2)


def enc_bcond(pc: int, target: int, cond: int) -> int:
    off = target - (pc + 4)
    assert -256 <= off <= 254 and (off & 1) == 0, f"bcond range {off}"
    return 0xD000 | (cond << 8) | ((off >> 1) & 0xFF)


def enc_b(pc: int, target: int) -> int:
    off = target - (pc + 4)
    assert -2048 <= off <= 2046 and (off & 1) == 0, f"b range {off}"
    return 0xE000 | ((off >> 1) & 0x7FF)


def encode_bl(pc_addr: int, target_addr: int) -> tuple[int, int]:
    """Encode 32-bit Thumb-2 BL (T1 encoding)."""
    imm = target_addr - (pc_addr + 4)
    assert -16777216 <= imm <= 16777214 and (imm & 1) == 0, f"BL out of range: {imm}"
    s = (imm >> 24) & 1
    i1 = (imm >> 23) & 1
    i2 = (imm >> 22) & 1
    j1 = (~(i1 ^ s)) & 1
    j2 = (~(i2 ^ s)) & 1
    imm10 = (imm >> 12) & 0x3FF
    imm11 = (imm >> 1) & 0x7FF
    hw0 = 0xF000 | (s << 10) | imm10
    hw1 = 0xD000 | (j1 << 13) | (1 << 12) | (j2 << 11) | imm11
    return hw0, hw1


def encode_bw(pc_addr: int, target_addr: int) -> tuple[int, int]:
    """Encode 32-bit Thumb-2 unconditional branch B.W (T4 encoding)."""
    imm = target_addr - (pc_addr + 4)
    assert -16777216 <= imm <= 16777214 and (imm & 1) == 0, f"B.W out of range: {imm}"
    s = (imm >> 24) & 1
    i1 = (imm >> 23) & 1
    i2 = (imm >> 22) & 1
    j1 = (~(i1 ^ s)) & 1
    j2 = (~(i2 ^ s)) & 1
    imm10 = (imm >> 12) & 0x3FF
    imm11 = (imm >> 1) & 0x7FF
    hw0 = 0xF000 | (s << 10) | imm10
    hw1 = 0x9000 | (j1 << 13) | (1 << 12) | (j2 << 11) | imm11
    return hw0, hw1


def encode_movw(rd: int, imm16: int) -> tuple[int, int]:
    imm4 = (imm16 >> 12) & 0xF
    i = (imm16 >> 11) & 1
    imm3 = (imm16 >> 8) & 0x7
    imm8 = imm16 & 0xFF
    return (0xF240 | (i << 10) | imm4), ((imm3 << 12) | (rd << 8) | imm8)


def build_flash_stub_16k() -> list[int]:
    """Assemble self-disarming 32-sector (0x4000 B) flash write+readback stub @ 0x070DD000.

    Cleans D-cache (0x0640FE02), writes 16 KiB postboot2 image (0x06809784), reads back
    into 0x070F4000 (0x06809992), self-restores HOOK_ADDR (0x866930EA <- 0xFBF6F021),
    syncs D-cache + I-cache (0x06410026), samples readback header into STATUS_ADDR,
    publishes FLASH_DONE_MAGIC, and tail-calls 0x066B48DA.
    """
    base = RAM_STUB_BASE
    labels: dict[str, int] = {}

    for _ in range(2):
        hws: list[int] = []

        def cur() -> int:
            return base + len(hws) * 2

        def mark(name: str) -> None:
            labels[name] = cur()

        def lbl(name: str) -> int:
            return labels.get(name, (cur() + 8) & ~3)

        def e16(v: int) -> None:
            hws.append(v & 0xFFFF)

        def e32(hw0: int, hw1: int) -> None:
            hws.extend([hw0 & 0xFFFF, hw1 & 0xFFFF])

        def eu32(v: int) -> None:
            hws.extend([v & 0xFFFF, (v >> 16) & 0xFFFF])

        e16(0xB57F)                                  # push {r0-r6, lr}
        e16(enc_ldr_pc(cur(), lbl("c_stat"), 4))     # ldr r4, =0x870DD180
        e16(0x6820)                                  # ldr r0, [r4, #0] (ran)
        e16(0x2800)                                  # cmp r0, #0
        e16(enc_bcond(cur(), lbl("done_pop"), 1))    # bne done_pop
        e16(0x2001)                                  # movs r0, #1
        e16(0x6020)                                  # str r0, [r4, #0]

        e32(*encode_bl(cur(), 0x0640FE02))           # bl DCCISW

        # flash_write(src=0x070F0000, dst=0x40480000, len=0x4000)
        e16(enc_ldr_pc(cur(), lbl("c_src"), 0))
        e16(enc_ldr_pc(cur(), lbl("c_dst"), 1))
        e16(enc_ldr_pc(cur(), lbl("c_len"), 2))
        e32(*encode_bl(cur(), 0x06809784))
        e16(0x6060)                                  # str r0, [r4, #4] (wrc)

        # flash_read(src=0x40480000, dst=0x070F4000, len=0x4000)
        e16(enc_ldr_pc(cur(), lbl("c_dst"), 0))
        e16(enc_ldr_pc(cur(), lbl("c_rbc"), 1))
        e16(enc_ldr_pc(cur(), lbl("c_len"), 2))
        e32(*encode_bl(cur(), 0x06809992))
        e16(0x60A0)                                  # str r0, [r4, #8] (rrc)

        # Self-restore HOOK_ADDR (0x866930EA) to stock [0xF021, 0xFBF6]
        e16(enc_ldr_pc(cur(), lbl("c_hook"), 0))
        e16(enc_ldr_pc(cur(), lbl("c_hstk"), 1))
        e16(0x8001)                                  # strh r1, [r0, #0]
        e16(0x0C09)                                  # lsrs r1, r1, #16
        e16(0x8041)                                  # strh r1, [r0, #2]

        e32(*encode_bl(cur(), 0x0640FE02))           # bl DCCISW
        e32(*encode_bl(cur(), 0x06410026))           # bl icache_inval

        # Sample readback hdr0 & dst from uncached RB_RAM (0x870F4000)
        e16(enc_ldr_pc(cur(), lbl("c_rbu"), 5))
        e16(0x6828)                                  # ldr r0, [r5, #0]
        e16(0x60E0)                                  # str r0, [r4, #12] (hdr0)
        e16(0x68E8)                                  # ldr r0, [r5, #12]
        e16(0x6120)                                  # str r0, [r4, #16] (dst)

        e16(enc_ldr_pc(cur(), lbl("c_done"), 0))
        e16(0x6160)                                  # str r0, [r4, #20] (done = FLDN)

        mark("done_pop")
        e32(0xE8BD, 0x407F)                          # pop.w {r0-r6, lr}
        e32(*encode_bw(cur(), 0x066B48DA))           # b.w 0x066B48DA

        if cur() & 3:
            e16(0xBF00)

        mark("c_stat"); eu32(0x870DD180)
        mark("c_src");  eu32(0x070F0000)
        mark("c_dst");  eu32(0x40480000)
        mark("c_len");  eu32(IMG_SIZE_HYBRID)
        mark("c_rbc");  eu32(0x070F4000)
        mark("c_rbu");  eu32(0x870F4000)
        mark("c_hook"); eu32(0x866930EA)
        mark("c_hstk"); eu32(0xFBF6F021)
        mark("c_done"); eu32(FLASH_DONE_MAGIC)

    assert len(hws) * 2 <= RAM_STUB_MAX_BYTES
    return hws


def build_ram_stub() -> list[int]:
    """Assemble volatile IRQ-masked Try Now / restore RAM_STUB @ 0x070DD000 (<= 384 B).

    Restores HOOK_ADDR immediately, validates RAM_MAGIC ("RAM2"), then applies or
    reverses COPY_BLOB, Mode 7 clones, dir[1] clone, u32 patches, and u16 patches
    atomically with IRQs masked before syncing D-cache and I-cache.
    """
    base = RAM_STUB_BASE
    labels: dict[str, int] = {}

    for _ in range(2):
        hws: list[int] = []

        def cur() -> int:
            return base + len(hws) * 2

        def mark(name: str) -> None:
            labels[name] = cur()

        def lbl(name: str) -> int:
            return labels.get(name, (cur() + 4) & ~3)

        def e16(w: int) -> None:
            hws.append(w & 0xFFFF)

        def e32(hw0: int, hw1: int) -> None:
            hws.extend([hw0 & 0xFFFF, hw1 & 0xFFFF])

        def eu32(val: int) -> None:
            hws.extend([val & 0xFFFF, (val >> 16) & 0xFFFF])

        e16(0xB5FF)                                  # push {r0-r7, lr}
        e32(0xF3EF, 0x8700)                          # mrs r7, cpsr
        e32(0xF047, 0x0680)                          # orr.w r6, r7, #0x80 (mask IRQs)
        e32(0xF386, 0x8100)                          # msr cpsr_c, r6

        # Restore stock BL at 0x866930EA immediately
        e16(enc_ldr_pc(cur(), lbl("c_hook"), 0))
        e16(enc_ldr_pc(cur(), lbl("c_hstk"), 1))
        e16(0x8001)                                  # strh r1, [r0, #0]
        e16(0x0C09)                                  # lsrs r1, r1, #16
        e16(0x8041)                                  # strh r1, [r0, #2]

        e16(enc_ldr_pc(cur(), lbl("c_src"), 4))
        e16(0x6820)                                  # ldr r0, [r4, #0] (magic)
        e16(enc_ldr_pc(cur(), lbl("c_mag"), 1))
        e16(0x4288)                                  # cmp r0, r1
        e16(enc_bcond(cur(), lbl("bad_mag"), 1))

        e16(0x6865)                                  # ldr r5, [r4, #4] (0=apply, 1=restore)
        e16(0x2D00)                                  # cmp r5, #0
        e16(enc_bcond(cur(), lbl("do_restore"), 1))

        e32(*encode_bl(cur(), lbl("sub_copy")))
        e32(*encode_bl(cur(), lbl("sub_m7clone")))
        e32(*encode_bl(cur(), lbl("sub_dir1clone")))
        e32(*encode_bl(cur(), lbl("sub_u32")))
        e32(*encode_bl(cur(), lbl("sub_u16")))
        e16(enc_b(cur(), lbl("done_ok")))

        mark("do_restore")
        e32(*encode_bl(cur(), lbl("sub_u16")))
        e32(*encode_bl(cur(), lbl("sub_u32")))
        e32(*encode_bl(cur(), lbl("sub_copy")))

        mark("done_ok")
        e16(0x2500)                                  # movs r5, #0 (rc = OK)
        e16(enc_b(cur(), lbl("finish")))

        mark("bad_mag")
        e16(enc_ldr_pc(cur(), lbl("c_bad"), 5))

        mark("finish")
        e16(enc_ldr_pc(cur(), lbl("c_dc"), 3))
        e16(0x4798)                                  # blx r3 (DCCISW)
        e16(enc_ldr_pc(cur(), lbl("c_ic"), 3))
        e16(0x4798)                                  # blx r3 (icache_inval)
        e16(enc_ldr_pc(cur(), lbl("c_stat"), 4))
        e16(0x6065)                                  # str r5, [r4, #4] (rc)
        e16(enc_ldr_pc(cur(), lbl("c_mag"), 1))
        e16(0x60A1)                                  # str r1, [r4, #8] (done = RAM2)
        e16(0x2001)                                  # movs r0, #1
        e16(0x6020)                                  # str r0, [r4, #0] (ran = 1)
        e32(0xF387, 0x8100)                          # msr cpsr_c, r7 (restore IRQs)
        e16(0xBCFF)                                  # pop {r0-r7}
        e32(0xF85D, 0xEB04)                          # ldr lr, [sp], #4
        e32(*encode_bw(cur(), 0x066B48DA))           # tail-call original function

        mark("sub_copy")
        e16(enc_ldr_pc(cur(), lbl("c_src"), 3))
        e16(0x689A)                                  # ldr r2, [r3, #8] (copy_len)
        e16(0x2A00)                                  # cmp r2, #0
        e16(enc_bcond(cur(), lbl("cp_ret"), 0))
        e16(enc_ldr_pc(cur(), lbl("c_csrc"), 0))
        e16(enc_ldr_pc(cur(), lbl("c_cdst"), 1))
        mark("cp_loop")
        e16(0x6803)                                  # ldr r3, [r0]
        e16(0x600B)                                  # str r3, [r1]
        e16(0x3004)                                  # adds r0, #4
        e16(0x3104)                                  # adds r1, #4
        e16(0x3A04)                                  # subs r2, #4
        e16(enc_bcond(cur(), lbl("cp_loop"), 1))
        mark("cp_ret")
        e16(0x4770)                                  # bx lr

        mark("sub_m7clone")
        e16(0xB430)                                  # push {r4, r5}
        e16(enc_ldr_pc(cur(), lbl("c_m7tbl"), 4))
        mark("m7_outer")
        e16(0x6825)                                  # ldr r5, [r4, #0]
        e16(0x2D00)                                  # cmp r5, #0
        e16(enc_bcond(cur(), lbl("m7_done"), 0))
        e16(enc_ldr_pc(cur(), lbl("c_m7src"), 0))
        e16(0x4629)                                  # mov r1, r5
        e32(*encode_movw(2, M7_CLONE_STRUCT_LEN))
        mark("m7_lp")
        e16(0x6803)
        e16(0x600B)
        e16(0x3004)
        e16(0x3104)
        e16(0x3A04)
        e16(enc_bcond(cur(), lbl("m7_lp"), 1))
        e16(0x6860); e32(0xF8C5, 0x0150)
        e16(0x68A0); e32(0xF8C5, 0x0174)
        e16(0x68E0); e32(0xF8C5, 0x0298)
        e16(0x6920); e32(0xF8C5, 0x029C)
        e16(0x0068); e16(0x0840); e32(0xF8C5, 0x02B0)
        e16(0x3414)                                  # adds r4, #20
        e16(enc_b(cur(), lbl("m7_outer")))
        mark("m7_done")
        e16(0xBC30)
        e16(0x4770)

        mark("sub_dir1clone")
        e16(enc_ldr_pc(cur(), lbl("c_d1src"), 0))
        e16(enc_ldr_pc(cur(), lbl("c_d1dst"), 1))
        e32(*encode_movw(2, DIR1_STOCK_LEN))
        mark("d1_lp")
        e16(0x6803)
        e16(0x600B)
        e16(0x3004)
        e16(0x3104)
        e16(0x3A04)
        e16(enc_bcond(cur(), lbl("d1_lp"), 1))
        e16(0x4770)

        mark("sub_u32")
        e16(enc_ldr_pc(cur(), lbl("c_u32"), 0))
        mark("u32_lp")
        e16(0x6801)
        e16(0x2900)
        e16(enc_bcond(cur(), lbl("u32_rt"), 0))
        e16(0x6842)
        e16(0x600A)
        e16(0x3008)
        e16(enc_b(cur(), lbl("u32_lp")))
        mark("u32_rt")
        e16(0x4770)

        mark("sub_u16")
        e16(enc_ldr_pc(cur(), lbl("c_u16"), 0))
        mark("u16_lp")
        e16(0x6801)
        e16(0x2900)
        e16(enc_bcond(cur(), lbl("u16_rt"), 0))
        e16(0x8882)
        e16(0x800A)
        e16(0x3008)
        e16(enc_b(cur(), lbl("u16_lp")))
        mark("u16_rt")
        e16(0x4770)

        if cur() & 3:
            e16(0xBF00)

        mark("c_stat");  eu32(0x870DD180)
        mark("c_src");   eu32(0x870F0000)
        mark("c_mag");   eu32(RAM_MAGIC)
        mark("c_bad");   eu32(RAM_RC_BAD_MAGIC)
        mark("c_hook");  eu32(0x866930EA)
        mark("c_hstk");  eu32(0xFBF6F021)
        mark("c_dc");    eu32(0x0640FE03)
        mark("c_ic");    eu32(0x06410027)
        mark("c_csrc");  eu32(0x870F0000 + RAM_CMD_COPY_OFF)
        mark("c_cdst");  eu32(COPY_DST_UNCACHED)
        mark("c_u32");   eu32(0x870F0000 + RAM_CMD_U32_OFF)
        mark("c_u16");   eu32(0x870F0000 + RAM_CMD_U16_OFF)
        mark("c_m7src"); eu32(0x86FBA21C)
        mark("c_m7tbl"); eu32(M7_CLONE_TBL_UNCACHED)
        mark("c_d1src"); eu32(DIR1_STOCK_SRC)
        mark("c_d1dst"); eu32(DIR1_UNCACHED)

    assert len(hws) * 2 <= RAM_STUB_MAX_BYTES
    return hws


def verify_against_installer(html_path: Path) -> None:
    text = html_path.read_text(encoding="utf-8")
    m = re.search(r"const PB2_DATA = (\{.*?\});", text)
    if not m:
        raise SystemExit(f"PB2_DATA not found in {html_path}")
    data = json.loads(m.group(1))
    flash_hws = build_flash_stub_16k()
    ram_hws = build_ram_stub()
    if data["flash_stub_16k"] != flash_hws:
        raise SystemExit("FAIL flash_stub_16k does not match docs/index.html")
    if data["ram_stub_hws"] != ram_hws:
        raise SystemExit("FAIL ram_stub_hws does not match docs/index.html")
    print(
        f"PASS installer stubs match {html_path.name} "
        f"(flash_stub_16k={len(flash_hws) * 2} B, ram_stub_hws={len(ram_hws) * 2} B)"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Assemble or verify WebUSB installer ARM stubs")
    ap.add_argument("--verify", action="store_true", help="Verify against docs/index.html")
    ap.add_argument("--html", type=Path, default=ROOT / "docs" / "index.html")
    args = ap.parse_args()
    if args.verify:
        verify_against_installer(args.html)
    else:
        print(json.dumps({"flash_stub_16k": build_flash_stub_16k(), "ram_stub_hws": build_ram_stub()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
