"""Read only local MC801 archives. Capstone 5, no device or network access."""
from itertools import accumulate
from math import log10, sqrt
from pathlib import Path
from struct import unpack_from

import os
if not os.getenv("LIMAT_EVIDENCE"):
    raise SystemExit("Optional capture analysis requires LIMAT_EVIDENCE. See README.md for the offline tests.")
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

ARCHIVE = Path(os.environ["LIMAT_EVIDENCE"])
DUMPS = ARCHIVE / "dumps"
CODE = (DUMPS / "mc801-2.9-20261122Ttextcomplete/rtos_low_0x86380000_4m5.bin").read_bytes()
CPU = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
CPU.detail = True


def block(first, end):
    ins = list(CPU.disasm(CODE[first-0x86380000:end-0x86380000], first))
    assert ins[-1].address + ins[-1].size == end
    return ins


def tables():
    # Check the literal pointers used by the two calibration builders.
    for addr, expected in [(0x8652edd0, 0x06ece224), (0x8652edd4, 0x0630c000),
                           (0x867ca224, 0x06ece224), (0x867ca22c, 0x0630c1da)]:
        assert unpack_from("<I", CODE, addr-0x86380000)[0] == expected
    for first, end in [(0x8652ea56, 0x8652ea7c), (0x867ca17c, 0x867ca1a0)]:
        loop = block(first, end)
        assert sum(i.mnemonic.startswith("ldrsh") for i in loop) == 2
        assert any(i.mnemonic == "bl" and (i.operands[0].imm & 0xffffffff) == 0x866658b4 for i in loop)
        assert any(i.mnemonic == "cmp" and i.operands[1].imm == 12 for i in loop)
    banks = sorted(DUMPS.glob("mc801*/rtos_0x86E00000_1m.bin"))
    assert len(banks) >= 2
    for path in banks:
        data = path.read_bytes()
        for n in range(20):
            base = 0xce224 + n*374
            assert any(data[base:base+224])
            assert data[base+224:base+330] == bytes(106)
    print(len(banks), "profile bank captures, all 20 Movie and stills slices zero")
    batches = sorted(DUMPS.glob("*/batch6*_08A00000_8m.bin"))
    assert len(batches) == 2
    for path in batches:
        data = path.read_bytes()
        assert unpack_from("<II", data, 0xb40d0) == (2, 0)
        a, b, c = unpack_from("<3H", data, 0x1443b8)
        assert unpack_from("<16H", data, 0xb3350) == (b,c,a,b)*4
        print(path.name, "mode 2, secondary flag 0, WB order B C A B")


def slot_trace(reduced):
    # Follow only the coefficient-copy instructions. At 6518 the wrapper's
    # boolean becomes the Z flag. No following arithmetic changes it here.
    ins = {i.address: i for i in block(0x86596518, 0x8659657c)}
    regs, words = {}, {}
    pc = min(ins)
    while pc < 0x8659657c:
        i = ins[pc]
        pc += i.size
        op, args = i.mnemonic, i.operands
        if i.address == 0x86596518:
            assert op == "cmp" and i.op_str == "r1, #0"
        elif op in ("beq", "bne", "b"):
            if op == "b" or reduced == (op == "bne"):
                pc = args[0].imm & 0xffffffff
        elif op == "ldrh":
            assert i.reg_name(args[1].mem.base) == "r0"
            regs[args[0].reg] = (args[1].mem.disp-4)//2 + 1
        elif op == "add.w":
            assert args[2].shift.value == 16
            regs[args[0].reg] = regs[args[1].reg] + (regs[args[2].reg] << 16)
        elif op == "lsl.w":
            assert args[2].imm == 16
            regs[args[0].reg] = regs[args[1].reg] << 16
        elif op == "mov.w":
            regs[args[0].reg] = args[1].imm
        elif op == "str":
            assert i.reg_name(args[1].mem.base) == "r7"
            words[args[1].mem.disp] = regs[args[0].reg]
        else:
            raise ValueError(i)
    return [(words[4*(k//2)] >> (16*(k%2)) & 65535)-1 for k in range(12)]


def slots():
    normal, reduced = slot_trace(False), slot_trace(True)
    assert normal == list(range(12))
    retained = [i for i in reduced if i >= 0]
    assert retained == [0, 2, 3, 5, 9, 10]
    print("Movie", normal, "reduced", reduced, "(-1 is cleared)")
    edges = [(a,b) for a in range(4) for b in range(4) if a != b]
    for pairs in (edges, [(b,a) for a,b in edges]):
        removed = [x for x in range(4) if [i for i,p in enumerate(pairs) if x not in p] == retained]
        assert removed == [2]
    print("Both row-first and column-first off-diagonal layouts match the same deletion")
    # Can a plain, contiguous 3x4 or 4x3 layout explain the zeros by
    # dropping exactly one 3-element row AND one 4-element column?
    for n,m in ((3,4),(4,3)):
        assert not any([i for i in range(12) if i//m != row and i%m != col] == retained
                       for row in range(n) for col in range(m))
    print("No single row plus column deletion fits contiguous 3x4 or 4x3")
    stills = block(0x865174d2, 0x86517546)
    assert [i.operands[1].mem.disp for i in stills if i.mnemonic == "ldrh"] == list(range(12,36,2))
    assert sum(i.mnemonic == "ubfx" and i.operands[-1].imm == 9 for i in stills) == 6
    assert sum(i.mnemonic == "and.w" and i.operands[2].shift.value == 16 for i in stills) == 6
    assert any(i.mnemonic == "mvn" and (i.operands[1].imm & 0xffffffff)==0xfe000000 for i in stills)


def phase():
    # Trace the four WB gain permutations before the separate mode-3 packing.
    code = {i.address:i for i in block(0x8652fad4,0x8652fb10)}
    for selector,pc in enumerate((0x8652fad4,0x8652fae4,0x8652faf0,0x8652fb00)):
        outputs = {}
        while pc < 0x8652fb10:
            i = code[pc]
            pc += i.size
            if i.mnemonic == "ldrh":
                tag = "ABC"[i.operands[1].mem.disp//2]
                reg = i.operands[0].reg
            elif i.mnemonic == "strh":
                assert reg == i.operands[0].reg
                outputs[i.operands[1].mem.disp] = tag
            elif i.mnemonic == "b":
                pc = i.operands[0].imm & 0xffffffff
            else:
                raise ValueError(i)
        order = "".join(outputs[j] for j in range(0,8,2))
        assert order == ("CBBA","BCAB","BACB","ABBC")[selector]
        print("WB phase", selector, order)



def curve(data, offset):
    widths = [1 << ((data[offset+k//2] >> (4*(k%2))) & 15) for k in range(48)]
    rises = unpack_from("<48h", data, offset+24)
    return list(zip(accumulate([0]+widths), accumulate((0,)+rises)))


def gamma():
    base = ARCHIVE / "s5-unlocker-exp/.build"
    curves = []
    for name in ("vlog_isp4", "vlog_isp5", "like709_isp4"):
        data = (base / ("lv_"+name+"_7B198000.bin")).read_bytes()
        assert unpack_from("<I", data, 0x3ac)[0] == 0x11100
        assert unpack_from("<H",data,0x10)[0]*8 == 4096
        secondary = curve(data, 0xd0)
        assert all(y*16 == x for x,y in secondary[:-1]) and secondary[-1] == (131072,8191)
        curves.append(curve(data, 0x170))
    vlog, repeat, like = curves
    assert vlog == repeat and dict(vlog)[4096] == 512 and dict(like)[4096] == 128
    # Fix black from WB1. Infer one scale from one central knot. No vertical fit.
    # V-Log constants from the original V-Log conversion experiment.
    anchor = 6912
    scale = (anchor-4096)/(10**((dict(vlog)[anchor]/4096-.598206)/.241514)-.00873)
    def residuals(table):
        return [y-4096*(.241514*log10((x-4096)/scale+.00873)+.598206)
                for x,y in table if 4096 < x < 131072 and x != anchor]
    for label, table in (("V-Log", vlog), ("Like709 control", like)):
        errors = residuals(table)
        print(label, "scale %.3f   %d knots   RMSE %.3f   max abs %.3f (12-bit codes)" %
              (scale,len(errors),sqrt(sum(e*e for e in errors)/len(errors)),max(map(abs,errors))))
    assert max(map(abs,residuals(vlog))) < 5
    def value(x):
        for (a,b),(c,d) in zip(vlog,vlog[1:]):
            if a <= x <= c:
                return b+(d-b)*(x-a)/(c-a)
        raise ValueError(x)
    ys = [value(4096+2**n) for n in range(12,17)]
    print("V-Log high-range codes per doubling", [round(b-a,2) for a,b in zip(ys,ys[1:])])
    print("V-Log asymptote %.2f" % (4096*.241514*log10(2)))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    tables()
    slots()
    phase()
    gamma()
