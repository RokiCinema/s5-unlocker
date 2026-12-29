"""Compile v3.5 unified ABI v1 experimental core and LUT plugin variants into temp storage."""
import hashlib
import importlib
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile
import zlib

HERE = Path(__file__).resolve().parent
PUB = HERE.parents[1]
PACK = PUB / 'docs/downloads/S5-Plugin-Pack.zip'

S5P_CAP_V35_EXT = 1 << 14

# xcrun nm -n stage2.macho from the byte-identical 3.1.1 reference build.
# Never use another compiler's symbol addresses with the shipped image.
RELEASE_SYMBOLS = {
    's5u_register_bank': 0x07EE8A2A, 's5u_stage_look': 0x07EE99BA,
    's5u_finish_looks': 0x07EE9A2A, 's5p_host_init': 0x07EEC3D8,
    's5p_host_probe_sd': 0x07EEC87A, 's5p_dispatch_standby_tick': 0x07EECAF4,
    's5p_dispatch_rec_start': 0x07EECB22, 's5p_dispatch_rec_frame': 0x07EECB50,
    's5p_dispatch_rec_stop': 0x07EECB7E, 's5p_dispatch_osd_paint': 0x07EECBAC,
}


def synthetic_look():
    nodes = struct.pack('<1458I', *(0x10000 + j for j in range(1458)))
    body = bytes([7, 15]) + bytes(6) + nodes
    return struct.pack('<4sHBBII', b'LUT1', 1, 32, 1, len(body), zlib.crc32(body)) + body


def sha(data):
    return hashlib.sha256(data).hexdigest()


def edit(path, before, after):
    s = path.read_text()
    assert s.count(before) == 1, before
    path.write_text(s.replace(before, after))


def prototype(root):
    entry, host = root / 'core/s5u_entry.c', root / 'plugins/s5p_host.c'
    for f in ('v35_services.h', 'colour_port.h', 's5_camera_hooks.h', 'runtime.h'):
        shutil.copy(HERE / f, root / 'core')

    rt_src = (root / 'core/runtime.h').read_text()
    td_start = rt_src.index('typedef struct {')
    td_end = rt_src.index('} S5uV35Runtime;') + len('} S5uV35Runtime;')
    rt_typedef = rt_src[td_start:td_end]
    (root / 'core/runtime.h').write_text(rt_src[:td_start] + rt_src[td_end:])

    edit(entry, 'struct s5u_host_bundle {',
         '#include "v35_services.h"\n' + rt_typedef + '\nstruct s5u_host_bundle {')
    edit(entry, 'struct s5u_rt_state rt;', 'struct s5u_rt_state rt;\n    S5uV35Runtime v35;')

    with entry.open('a') as out:
        out.write('\n_Static_assert(offsetof(struct s5u_host_bundle, v35)==656, "v35 layout");\n')
        out.write('#include "runtime.h"\n')

    edit(host, '#include "colour.h"', '''#include "colour.h"
#include "../core/v35_services.h"
__attribute__((visibility("hidden"))) void s5u_v35_begin_init(s5p_host_t *, uint8_t *, uint32_t);
__attribute__((visibility("hidden"))) void s5u_v35_end_init(s5p_host_t *, int);
__attribute__((visibility("hidden"))) const void *s5u_v35_query_service(uint32_t, uint32_t);''')

    edit(host,
         '    colour_init_t init;\n    s5p_zero(&init, (uint32_t)sizeof(init));',
         '''    union {
        colour_init_t colour;
        s5p_v35_init_t v35;
    } init_u;
    s5p_zero(&init_u, (uint32_t)sizeof(init_u));
    #define init (init_u.colour)''')

    edit(host,
         '    if (hdr.flags == S5P_CAP_BAYER16 && original_minor == COLOUR_MINOR)\n'
         '        host->api.api_minor = COLOUR_MINOR + 4u;',
         '''    if (hdr.flags == S5P_CAP_BAYER16 && original_minor == COLOUR_MINOR)
        host->api.api_minor = COLOUR_MINOR + 4u;
    int is_v35 = (hdr.flags & S5P_CAP_V35_EXT) != 0u;
    if (is_v35) {
        host->api.api_minor = S5P_API_MINOR_V35;
        init_u.v35.ext_magic = S5P_V35_EXT_MAGIC;
        init_u.v35.ext_version = S5P_V35_EXT_VER;
        init_u.v35.query_service = s5u_v35_query_service;
    }''')

    edit(host,
         '    int init_rc = S5P_OK;\n    if (plat != NULL && plat->invoke_init != NULL) {',
         '''    host->arena_cursor = load_off + total_bytes;
    s5u_v35_begin_init(host, dst, hdr.payload_size);
    int init_rc = S5P_OK;
    if (plat != NULL && plat->invoke_init != NULL) {''')

    edit(host,
         '    if (init_rc != S5P_OK) {\n        /* Roll back arena bytes on failed plugin init. */\n'
         '        s5p_zero(dst, total_bytes);\n        host->rejected_count++;\n'
         '        host->last_error = S5P_ERR_INIT_FAIL;\n        return S5P_ERR_INIT_FAIL;\n    }',
         '''    s5u_v35_end_init(host, init_rc == S5P_OK);
    if (init_rc != S5P_OK) {
        /* Roll back static payload, dynamic arena_alloc bytes, and claimed port. */
        s5p_zero(dst, host->arena_cursor - load_off);
        host->arena_cursor = load_off;
        host->rejected_count++;
        host->last_error = init_rc;
        return init_rc;
    }''')

    edit(host,
         '    slot->total_bytes = total_bytes;\n    slot->hooks = init.hooks;\n\n'
         '    host->arena_cursor = load_off + total_bytes;',
         '    slot->total_bytes = host->arena_cursor - load_off;\n    slot->hooks = init.hooks;\n    #undef init')


FAIL_AFTER_CLAIM_C = r'''
#include "v35_services.h"
#include "colour_port.h"
static int dummy_colour(const void *in, void *out) { (void)in; (void)out; return 0; }
int s5p_plugin_init(const s5p_host_api_t *api, s5p_hooks_t *hooks) {
    const S5uCoreService *core = s5p_v35_query(api, hooks, S5U_SVC_CORE, S5U_SVC_CORE_VER);
    const S5uPortService *colour = s5p_v35_query(api, hooks, COLOUR_TABLE, COLOUR_VERSION);
    if (!core || !core->arena_alloc || !colour || !colour->register_handler) return S5P_ERR_BAD_ABI;
    uint8_t *buf = (uint8_t *)core->arena_alloc(1024u, 16u);
    if (!buf || (((uintptr_t)buf) & 15u) != 0u) return S5P_ERR_OOM;
    buf[0] = 0x5Au;
    buf[1023] = 0xA5u;
    int rc = colour->register_handler(dummy_colour);
    if (rc != S5P_OK) return rc;
    return S5P_ERR_INIT_FAIL;
}
'''


def compile_all(tmp):
    assert __debug__
    sample = synthetic_look()
    with ZipFile(PACK) as z:
        shipped = z.read('S5PLUG/S5UCORE.BIN')
        stock = {Path(f).name: z.read(f) for f in z.namelist() if f.endswith('.S5P')}
        listing = z.read('S5PLUG/LIST.TXT')
    root = tmp / 'v3'
    shutil.copytree(PUB / 'source/v3', root)
    sys.path[:0] = [str(root / 'core'), str(PUB / 'sdk')]
    builder = importlib.import_module('build_s5u_v11')
    builder.SDK_DIR = PUB / 'sdk'
    pack = importlib.import_module('pack_s5p')

    def link():
        data = builder.build_stage2(tmp)
        nm = subprocess.check_output(['xcrun', 'nm', '-n', tmp / 'stage2.macho'], text=True)
        symbols = {parts[2].lstrip('_'): int(parts[0], 16) for line in nm.splitlines()
                   if len(parts := line.split()) == 3 and parts[1] in ('t', 'T', 's', 'S')}
        return data, symbols

    assert sha(shipped) == '1446672d963d088c2190798597290e147bf964f4ad01ebe3b75690d520898fe5'
    original = shipped, RELEASE_SYMBOLS
    rebuilt, symbols = link()
    if rebuilt == shipped:
        assert all(symbols[k] == v for k, v in RELEASE_SYMBOLS.items())
        print('3.1.1 core reproduced byte-for-byte', sha(shipped))
    else:
        print('Local build differs. Replaying the pinned 3.1.1 release', sha(shipped))
    prototype(root)
    trial = link()
    print('v3.5 core', sha(trial[0]), 'payload', len(trial[0]) - 64,
          'delta', len(trial[0]) - len(shipped), 'remaining', 23552 - len(trial[0]))

    variants = []
    for tag in ('A', 'B'):
        src = tmp / (tag + '.c')
        src.write_text(('#define ONE_LOOK\n' if tag == 'A' else '') +
                       '#include "' + str(HERE / 'looks.c') + '"\n')
        out = tmp / (tag + '.s5p')
        pack.build_plugin(src, out, 'looks', S5P_CAP_V35_EXT, include_dirs=[HERE])
        data = out.read_bytes()
        assert len(data) <= 20992
        code, bss = struct.unpack_from('<II', data, 8)
        print(tag, 'file', len(data), 'payload', code, 'static-bss', bss, 'sha256', sha(data))
        variants.append(data)
    assert variants[0] != variants[1]

    fail_src = tmp / 'fail_claim.c'
    fail_src.write_text(FAIL_AFTER_CLAIM_C)
    fail_out = tmp / 'fail_claim.s5p'
    pack.build_plugin(fail_src, fail_out, 'failclaim', S5P_CAP_V35_EXT, include_dirs=[HERE])

    return original, trial, stock, listing, sample, variants, fail_out.read_bytes()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as t:
        compile_all(Path(t))
