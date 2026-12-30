"""Run offline with Python 3 and a C11 compiler named cc."""
from pathlib import Path
import os
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PUB = HERE.parent
SDK = HERE / 'sdk'


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        host = str(Path(tmp) / 'host.o')
        cc = [
            os.environ.get('CC', 'clang' if os.name == 'nt' else 'cc'),
            '-std=c11', '-Wall', '-Wextra', '-Werror',
            '-I', str(PUB / 'sdk'),
            '-I', str(PUB / 'source/v3/core'),
        ]
        subprocess.run(cc + ['-c', str(SDK / 'test_looks.c'), '-o', host], check=True)
        for label, flags in [('single', ['-DONE_LOOK']), ('multiple', [])]:
            print('LOOKS plugin, ' + label, flush=True)
            exe = str(Path(tmp) / ('test_looks.exe' if os.name == 'nt' else 'test_looks'))
            subprocess.run(cc + flags + [host, str(SDK / 'looks.c'), '-o', exe], check=True)
            subprocess.run([exe, label], check=True)
