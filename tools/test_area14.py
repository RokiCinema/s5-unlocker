#!/usr/bin/env python3
"""Offline unit tests for Web AREA 14 (docs/area14/): golden vectors, 3.1.0 fixtures, and codec."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
AREA14 = ROOT / "docs" / "area14"
FIXTURES = ROOT / "tools" / "fixtures" / "area14"


def find_js_engine() -> tuple[str, list[str]] | None:
    node = shutil.which("node")
    if node:
        try:
            r = subprocess.run([node, "--version"], capture_output=True, text=True, check=False)
            if r.returncode == 0:
                return ("node", [node])
        except OSError:
            pass
    jsc = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc")
    if jsc.exists():
        return ("jsc", [str(jsc)])
    return None


def test_static_integrity() -> None:
    html = (AREA14 / "index.html").read_text(encoding="utf-8")
    css = (AREA14 / "theme.css").read_text(encoding="utf-8")
    engine = (AREA14 / "engine.js").read_text(encoding="utf-8")
    app = (AREA14 / "app.js").read_text(encoding="utf-8")

    assert 'src="engine.js"' in html and 'src="app.js"' in html and 'href="theme.css"' in html
    assert "SIL Open Font License" in css or "VT323" in css
    for label, text in (("index.html", html), ("engine.js", engine), ("app.js", app)):
        assert "__TAURI_INTERNALS__" not in text, f"{label} still references Tauri internals"
        assert "license_info" not in text, f"{label} still references legacy license check"
    assert "navigator.usb" in app and "0x0109" in app
    assert "BULK_IN_PKT=512" in app and "addEventListener?.('disconnect'" in app
    assert "body.desktop-app" not in css and "overflow: hidden" not in css
    assert "@media (max-width: 960px)" in css and "@media (pointer: coarse)" in css
    print("PASS Web AREA 14 static HTML/CSS/JS integrity")


def test_engine_golden_and_fixtures() -> None:
    engine = find_js_engine()
    if engine is None:
        if os.environ.get("CI"):
            raise SystemExit("FAIL: no JavaScript engine (node or jsc) available in CI")
        print("SKIP Web AREA 14 JS tests (neither node nor jsc available)")
        return
    kind, cmd = engine

    vectors = json.loads((FIXTURES / "golden_vectors.json").read_text(encoding="utf-8"))
    fix0 = list((FIXTURES / "03-RGB-white-50.area14").read_bytes())
    fix1 = list((FIXTURES / "04-RGB-mid-25.area14").read_bytes())
    engine_src = (AREA14 / "engine.js").read_text(encoding="utf-8")

    js_test = f"""
globalThis.structuredClone ??= x => JSON.parse(JSON.stringify(x));
{engine_src}

const vectors = {json.dumps(vectors)};
const hexList = [];
for (let i = 0; i < vectors.length; i++) {{
  const v = vectors[i];
  const base = fresh(v.style);
  const res = compileRender(base, v.params);
  const bin = encode(res.grade);
  if (bin.length !== 512) throw Error('Expected 512 B BIN at vector ' + i);
  if (!identical(encode(decode(bin)), bin)) throw Error('decode/encode roundtrip mismatch at ' + i);
  hexList.push(Array.from(bin, b => b.toString(16).padStart(2, '0')).join(''));
}}

// Editable BSV2 round-trip across all 19 styles (curves + density + split-tone)
const roundTrips = Object.keys(styles).map(async key => {{
  const id = Number(key);
  const base = fresh(id);
  const p = {{
    gain: 0.15, contrast: 14, pivot: 48, low: [0.18, -0.22], high: [-0.14, 0.19], protect: 30,
    sat: 9, h4: -5, s4: 18, d2: -24, nrOff: true,
    curves: [[[1400, 1200], [2800, 2950], [4096, 4096]], [[4096, 4000]], [[4096, 4096]], [[1024, 900], [4096, 3850]]],
  }};
  if (isVlogSlot(id)) p.print709 = 1;
  const g = compileRender(base, p).grade;
  const bin = encode(g);
  const recipe = packEdits(base, p, bin, 2, 4);
  const unpacked = await unpackEdits(recipe, bin);
  if (unpacked.channel !== 2 || unpacked.sector !== 4) throw Error('channel/sector mismatch on style ' + id);
  const rebin = encode(compileRender(unpacked.base, unpacked.p).grade);
  if (!identical(rebin, bin)) throw Error('BSV2 roundtrip mismatch on style ' + id);
}});

// Legacy 3.1.0 .area14 curve regression fixtures
const f0 = Uint8Array.from({json.dumps(fix0)});
const f1 = Uint8Array.from({json.dumps(fix1)});
const legacyChecks = [f0, f1].map(async bytes => {{
  const view = new DataView(bytes.buffer);
  if (view.getUint32(0, true) !== 0x32565342) throw Error('Bad BSV2 magic');
  const grade = bytes.subarray(8, 520);
  const edits = await unpackEdits(bytes.subarray(520, 1544), grade);
  if (!edits.p.legacyCurve) throw Error('Expected legacyCurve flag on 3.1.0 fixture');
  const rebin = encode(compileRender(edits.base, edits.p).grade);
  if (!identical(rebin, grade)) throw Error('3.1.0 fixture grade mismatch');
}});

let done = null, fail = null;
Promise.all([...roundTrips, ...legacyChecks]).then(() => {{
  done = hexList;
}}).catch(err => {{ fail = String(err); }});
"""

    with tempfile.TemporaryDirectory(prefix="s5u-area14-test-") as td:
        if kind == "node":
            script = Path(td) / "test.cjs"
            script.write_text(
                js_test
                + "\nPromise.all([...roundTrips, ...legacyChecks]).then(() => console.log(JSON.stringify(hexList))).catch(e => { console.error(e); process.exit(1); });\n",
                encoding="utf-8",
            )
            r = subprocess.run([*cmd, str(script)], capture_output=True, text=True, check=False)
        else:
            script = Path(td) / "test.js"
            script.write_text(
                js_test
                + "\ndrainMicrotasks();\nif (fail) throw Error(fail);\nif (!done) throw Error('Promise did not settle');\nprint(JSON.stringify(done));\n",
                encoding="utf-8",
            )
            r = subprocess.run([*cmd, str(script)], capture_output=True, text=True, check=False)
        if r.returncode != 0:
            raise SystemExit(f"Web AREA 14 JS tests failed ({kind}):\n{r.stdout}\n{r.stderr}")

    actual_hexes = json.loads(r.stdout.strip())
    assert len(actual_hexes) == len(vectors)
    for i, (v, hx) in enumerate(zip(vectors, actual_hexes)):
        digest = hashlib.sha256(bytes.fromhex(hx)).hexdigest()
        assert digest == v["sha256"], f"Golden vector #{i} (style {v['style']}) SHA-256 mismatch!"
    print(
        f"PASS Web AREA 14 engine ({kind}): {len(vectors)} Rust-verified golden vectors, "
        f"19-style BSV2 round-trips, and 2x 3.1.0 .area14 fixtures"
    )


def test_app_live_session() -> None:
    """Application-level regression test for Web AREA 14 live preview, compare, reset, and file validation."""
    engine = find_js_engine()
    if engine is None:
        if os.environ.get("CI"):
            raise SystemExit("FAIL: no JavaScript engine (node or jsc) available in CI")
        print("SKIP Web AREA 14 app session test (neither node nor jsc available)")
        return
    kind, cmd = engine

    engine_src = (AREA14 / "engine.js").read_text(encoding="utf-8")
    app_src = (AREA14 / "app.js").read_text(encoding="utf-8")

    js_harness = f"""
globalThis.structuredClone ??= x => JSON.parse(JSON.stringify(x));
globalThis.setTimeout ??= (fn) => {{ fn(); return 1; }};
globalThis.clearTimeout ??= () => {{}};
globalThis.setInterval ??= () => 1;
globalThis.clearInterval ??= () => {{}};
globalThis.Option = function(text, value) {{ this.text = text; this.value = String(value ?? ''); }};
globalThis.ResizeObserver = function() {{ this.observe = () => {{}}; this.disconnect = () => {{}}; }};
globalThis.URL = {{ createObjectURL: () => 'blob:test', revokeObjectURL: () => {{}} }};
globalThis.Blob = function(parts) {{ this.parts = parts; }};

const _els = new Map();
function makeEl(tag, id = '') {{
  const el = {{
    tagName: tag.toUpperCase(),
    id,
    value: '',
    textContent: '',
    innerHTML: '',
    className: '',
    title: '',
    disabled: false,
    hidden: false,
    checked: false,
    inert: false,
    open: false,
    options: [],
    dataset: {{}},
    style: {{ setProperty() {{}}, removeProperty() {{}} }},
    classList: {{ add() {{}}, remove() {{}}, toggle() {{}}, contains() {{ return false; }} }},
    parentNode: null,
    previousElementSibling: {{ textContent: '' }},
    nextElementSibling: {{ textContent: '' }},
    children: [],
    add(opt) {{ this.options.push(opt); }},
    append(...nodes) {{ for (const n of nodes) {{ if (n && typeof n === 'object') {{ n.parentNode = this; this.children.push(n); }} }} }},
    prepend(...nodes) {{ this.append(...nodes); }},
    before() {{}},
    after() {{}},
    remove() {{}},
    click() {{ if (this.onclick) return this.onclick({{ target: this, preventDefault() {{}} }}); }},
    blur() {{}},
    focus() {{}},
    setAttribute() {{}},
    getAttribute() {{ return null; }},
    addEventListener() {{}},
    closest() {{ return makeEl('div'); }},
    matches() {{ return false; }},
    querySelector() {{ return makeEl('div'); }},
    querySelectorAll() {{ return []; }},
    width: 200,
    height: 200,
    getBoundingClientRect() {{ return {{ left: 0, top: 0, width: 200, height: 200 }}; }},
    getContext() {{ return {{ canvas: el, clearRect() {{}}, fillRect() {{}}, beginPath() {{}}, moveTo() {{}}, lineTo() {{}}, stroke() {{}}, fill() {{}}, arc() {{}}, fillText() {{}}, save() {{}}, restore() {{}}, scale() {{}}, translate() {{}}, createImageData: (w, h) => ({{ data: new Uint8ClampedArray(w * h * 4) }}), putImageData() {{}}, measureText: () => ({{ width: 8 }}) }}; }},
    setPointerCapture() {{}},
    releasePointerCapture() {{}},
  }};
  el.parentNode = {{ append() {{}}, insertBefore() {{}} }};
  return el;
}}
const getEl = id => {{
  if (!_els.has(id)) _els.set(id, makeEl('div', id));
  return _els.get(id);
}};
globalThis.document = {{
  documentElement: makeEl('html'),
  body: makeEl('body'),
  fonts: {{ ready: Promise.resolve() }},
  getElementById: getEl,
  createElement: tag => makeEl(tag),
  querySelector: () => makeEl('nav'),
  querySelectorAll: () => [],
  addEventListener() {{}},
}};
globalThis.window = {{
  confirm: () => true,
  addEventListener() {{}},
}};
globalThis.getComputedStyle = () => ({{ getPropertyValue: () => '#888' }});
const navigator = {{
  usb: {{ requestDevice: async () => ({{ fake: true }}) }},
}};

{engine_src}
{app_src}

const assert = (cond, msg) => {{ if (!cond) throw Error('APP ASSERT FAIL: ' + msg); }};

// Mock B16Camera with deterministic tracking of live preview ops.
const ops = [];
let failNextApply = false;
B16Camera.prototype.open = async function() {{
  this.style = 9; // Like709
  this.epoch = 1;
  this.mode = 0;
  this.initial = null;
  this.last = null;
  this.edits = null;
  this.tick = 10;
  ops.push('open');
}};
B16Camera.prototype.guard = async function() {{}};
B16Camera.prototype.get = async function(off) {{
  if (off === 4) return ++this.tick;
  if (off === 24) return this.mode;
  return 0;
}};
B16Camera.prototype.apply = async function(b, restore = false) {{
  if (failNextApply) {{ failNextApply = false; throw Error('USB disconnected'); }}
  ops.push({{ op: 'apply', hasGrade: Boolean(b), len: b ? b.length : 0, restore }});
  this.last = b ? b.slice() : null;
  this.mode = b ? 1 : 0;
}};
B16Camera.prototype.fetch = async function() {{
  ops.push('fetch');
  return this.last ? this.last.slice() : null;
}};
B16Camera.prototype.close = async function() {{ ops.push('close'); }};

let testDone = false, testErr = null;
(async () => {{
  // 1. Connect to simulated Like709 camera
  await getEl('connect').onclick();
  assert(camera !== null, 'camera should be connected');
  assert(getEl('status').textContent.startsWith('Live'), 'status should be Live after connect');
  assert(getEl('save').disabled === true, 'Save to SD should be disabled before edits');

  // 2. Single control edit (Contrast = 17) must submit immediately without any further interaction (B1)
  const rc = getEl('rcontrast');
  rc.value = '17';
  rc.oninput();
  rc.onchange();
  await Promise.resolve();
  await Promise.resolve();
  await Promise.resolve();
  const applyOps = ops.filter(x => x && x.op === 'apply');
  assert(applyOps.length === 1 && applyOps[0].hasGrade && applyOps[0].len === 512,
    'Single edit must immediately submit 512-byte grade: ops=' + JSON.stringify(ops) + ' msg=' + getEl('msg').textContent + ' rendered=' + Boolean(rendered));
  assert(getEl('status').textContent.startsWith('Live'), 'status should return to Live after ack');
  assert(getEl('save').disabled === false, 'Save to SD should enable after ack');

  // 3. Toggle Original comparison and back
  getEl('original').onclick();
  await Promise.resolve();
  await Promise.resolve();
  assert(ops.filter(x => x && x.op === 'apply').length === 2, 'Original toggle must submit immediately');
  assert(getEl('save').disabled === true, 'Save to SD must be disabled during Original compare');
  getEl('original').onclick();
  await Promise.resolve();
  await Promise.resolve();
  assert(ops.filter(x => x && x.op === 'apply').length === 3, 'Exiting Original must resubmit edited look');

  // 4. Reset stage 1 must submit and verify via fetch
  const fetchesBeforeReset = ops.filter(x => x === 'fetch').length;
  getEl('reset1').onclick();
  await Promise.resolve();
  await Promise.resolve();
  await Promise.resolve();
  assert(ops.filter(x => x === 'fetch').length > fetchesBeforeReset, 'Reset must verify via fetch()');

  // 5. Clear to Stock must submit and verify via fetch
  const fetchesBeforeStock = ops.filter(x => x === 'fetch').length;
  getEl('clearStock').onclick();
  await Promise.resolve();
  await Promise.resolve();
  await Promise.resolve();
  assert(ops.filter(x => x === 'fetch').length > fetchesBeforeStock, 'Stock reset must verify via fetch()');

  // 6. Oversized file must be rejected BEFORE calling arrayBuffer() (M2)
  let readCalled = false;
  await getEl('file').onchange({{
    target: {{ files: [{{ name: 'huge.mov', size: 10000000, arrayBuffer: async () => {{ readCalled = true; return new ArrayBuffer(0); }} }}] }}
  }});
  assert(!readCalled, 'Oversized file must be rejected before arrayBuffer()');
  assert(getEl('msg').textContent.includes('1,548'), 'Error message should state valid file sizes');

  // 7. Disconnect on preview failure clears camera and pending state
  failNextApply = true;
  rc.value = '12';
  rc.oninput();
  rc.onchange();
  await Promise.resolve();
  await Promise.resolve();
  await Promise.resolve();
  assert(camera === null && pending === undefined, 'Disconnect must clear camera and pending state');

  // A legacy v3 recipe with low +2 and high +4 in the first sector.
  const grade = encode(compileRender(fresh(9), {{d0: 2, u0: 4}}).grade, true);
  const recipe = packEdits(fresh(9), {{}}, grade, 0, 0);
  recipe[512] = 3;
  recipe[840] = 0xca;
  new DataView(recipe.buffer).setUint32(1020, crc(recipe, 1020), true);
  const look = new Uint8Array(1548), view = new DataView(look.buffer);
  view.setUint32(0, 0x32565342, true);
  view.setUint32(4, 1, true);
  look.set(grade, 8);
  look.set(recipe, 520);
  view.setUint32(1544, crc(look, 516) ^ view.getUint32(1540, true), true);
  const original = data();
  window.bayerConfirm = async msg => !msg.includes('high-density');
  await openEditable(look, 'legacy.area14');
  assert(data() === original, 'Declining legacy conversion must keep current edits');
  window.bayerConfirm = async () => true;
  await openEditable(look, 'legacy.area14');
  assert(same(rendered.density[0], [2, 0]), 'Confirmed conversion keeps low density');

  testDone = true;
}})().catch(e => {{ testErr = String(e) + '\\n' + String(e?.stack || ''); }});
"""

    with tempfile.TemporaryDirectory(prefix="s5u-area14-app-") as td:
        if kind == "node":
            script = Path(td) / "app_test.cjs"
            script.write_text(
                js_harness
                + "\nsetTimeout(() => { if (testErr) { console.error(testErr); process.exit(1); } if (!testDone) { console.error('Timed out'); process.exit(1); } console.log('PASS Web AREA 14 app live-preview session (node)'); }, 50);\n",
                encoding="utf-8",
            )
            r = subprocess.run([*cmd, str(script)], capture_output=True, text=True, check=False)
        else:
            script = Path(td) / "app_test.js"
            script.write_text(
                js_harness
                + "\ndrainMicrotasks();\nif (testErr) throw Error(testErr);\nif (!testDone) throw Error('Session test did not settle');\nprint('PASS Web AREA 14 app live-preview session (jsc)');\n",
                encoding="utf-8",
            )
            r = subprocess.run([*cmd, str(script)], capture_output=True, text=True, check=False)
        if r.returncode != 0:
            raise SystemExit(f"Web AREA 14 app session test failed ({kind}):\n{r.stdout}\n{r.stderr}")
        print(r.stdout.strip())


def main() -> int:
    test_static_integrity()
    test_engine_golden_and_fixtures()
    test_app_live_session()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
