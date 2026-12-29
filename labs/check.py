"""Run offline with Python 3 and a C11 compiler named cc."""
from pathlib import Path
import os
import subprocess
import tempfile

from limat.limat import blend, pack

HERE = Path(__file__).resolve().parent
SDK = HERE / 'sdk'


def check_limat():
    if not __debug__:
        raise RuntimeError("Run without Python optimization to enable checks")
    slots = list(range(1, 13))
    assert pack(slots) == (0x20001, 0x40003, 0x60005, 0x80007, 0xa0009, 0xc000b)
    assert pack(slots, True) == (1, 0x40003, 0x60000, 0, 0xa0000, 11)
    assert pack([-1, -32768] + [0]*10)[0] == 0x8000ffff
    assert [blend(0, 1, w) for w in (0, 383, 384, 513)] == [0, 0, 1, 1]
    assert [blend(0, -1, w) for w in (0, 384, 385, 513)] == [0, 0, -1, -1]
    print("PASS LIMAT normal and reduced layouts, signed packing and rounding", flush=True)


if __name__ == '__main__':
    check_limat()
    with tempfile.TemporaryDirectory() as tmp:
        host = str(Path(tmp) / 'host.o')
        cc = [os.environ.get('CC', 'clang' if os.name == 'nt' else 'cc'), '-std=c11', '-Wall', '-Wextra', '-Werror', '-I', str(SDK), '-I', str(HERE.parent / 'sdk')]
        subprocess.run(cc + ['-c', str(SDK / 'test_looks.c'), '-o', host], check=True)
        for label, flags in [('single', ['-DONE_LOOK']), ('multiple', [])]:
            print('LOOKS plugin, ' + label, flush=True)
            exe = str(Path(tmp) / ('test_looks.exe' if os.name == 'nt' else 'test_looks'))
            subprocess.run(cc + flags + [host, str(SDK / 'looks.c'), '-o', exe], check=True)
            subprocess.run([exe, label], check=True)
