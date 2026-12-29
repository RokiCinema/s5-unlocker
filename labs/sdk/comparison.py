"""Verify built-in S5 camera colour hooks inside S5UCORE against 132 synthetic inputs + AREA 14 veto."""
import struct


def camera_hook_cases(Replay, trial, stock, listing, b, many):
    """Test disabled vs enabled COLOUR_TABLE service directly inside S5UCORE."""
    from replay import HOST
    directory = {**stock, 'LOOKS.S5P': b}
    manifest = listing + b'LOOKS.S5P\n'
    buf = HOST + 3072
    stage = HOST + 4096

    r0 = Replay(trial, directory, manifest, many, enable_colour=0)
    assert r0.loaded == 5 and r0.bad == 1 and r0.error == -3
    assert r0.call(r0.syms['s5u_v35_dispatch_colour'], HOST, buf, stage) == 0
    print('PASS disabled colour service cleanly skips LOOKS.S5P')

    r = Replay(trial, directory, manifest, many, enable_colour=1)
    assert r.loaded == 6 and r.bad == 0 and r.names[5] == 'looks'
    print('PASS 9-slot LOOKS inside S5UCORE, arena used', r.used, 'free', 65536 - r.used)

    u = r.u
    before = r.io
    n = 0
    for style in range(30, 41):
        for path in (0, 1):
            for kind, base, filter_id, table in [
                (10, 10, 22, 0), (11, 10, 22, 2), (9, 10, 22, 0),
                (10, 9, 22, 0), (10, 10, 11, 0), (10, 10, 22, 3),
            ]:
                inp = bytearray(48)
                inp[0], inp[1], inp[10], inp[42], inp[43] = style, base, kind, filter_id, path
                old = bytearray(b'\x59' * 2932)
                struct.pack_into('<I', old, 12, table)
                u.mem_write(buf, bytes(inp))
                u.mem_write(stage, bytes(old))
                expected = bytearray(old)
                if (31 <= style <= 39 and base == 10 and kind in (10, 11)
                        and filter_id == 22 and table <= 2):
                    data = many[style - 31][1]
                    expected[8] = data[16 + path]
                    struct.pack_into('<I', expected, 12, 7)
                    start = 24 + path * 2916
                    expected[16:] = data[start:start + 2916]
                assert r.call(r.syms['s5u_v35_dispatch_colour'], HOST, buf, stage) == int(expected != old)
                assert u.mem_read(stage, 2932) == expected
                n += 1

    # Veto an otherwise eligible style while AREA 14 owns it, and confirm OSD badge clears (H2).
    inp[0], inp[1], inp[10], inp[42], inp[43], inp[44] = 32, 10, 10, 22, 1, 0
    struct.pack_into('<I', old, 12, 0)
    u.mem_write(buf, bytes(inp))
    u.mem_write(stage, bytes(old))
    assert r.call(r.syms['s5u_v35_dispatch_colour'], HOST, buf, stage) == 1
    assert r.verify_post_init_callbacks(photo_style=32)[4 * 32 + 4] == 2

    inp[44] = 1
    u.mem_write(buf, bytes(inp))
    u.mem_write(stage, bytes(old))
    assert r.call(r.syms['s5u_v35_dispatch_colour'], HOST, buf, stage) == 0
    assert u.mem_read(stage, 2932) == old
    assert r.verify_post_init_callbacks(photo_style=32)[4 * 32 + 4] == 0
    assert r.io == before
    assert u.mem_read(r.core, len(r.image)) == r.image
    print('PASS', n, 'ARM camera-hook comparisons inside S5UCORE plus simulated AREA 14 veto + OSD clear')
