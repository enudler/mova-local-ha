"""Map coordinate transforms, rotation threshold, and zone move/clamp in card/mova-glass-card.js.
Runs the card's own methods in node so future upstream rebases cannot silently regress orientation or zone
coordinates. Skipped without node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SOURCE = (Path(__file__).resolve().parent.parent / "card" / "mova-glass-card.js").read_text(encoding="utf-8")


def _slice(start, end):
    i = SOURCE.index(start)
    return SOURCE[i:SOURCE.index(end, i)]


def run_js(tmp_path, body):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed: this test runs the card's own methods")
    sp_pw = _slice("  _SP(x, y) {", "\n  _bindPlan() {")
    zone_helpers = _slice("  _zoneHit(sx, sy) {", "\n  _drawZone() {")
    draw_plan = _slice("  _drawPlan(robotIn, stale) {", "\n  _P(poly) {")
    script = tmp_path / "run.js"
    script.write_text(
        "const houseCalls = [];\n"
        "function houseCanvas(cv, M, s, pad, rot) { houseCalls.push({ s, pad, rot }); }\n"
        "class Card {\n"
        "  constructor(M, W, H, cover = false) {\n"
        "    this._M = M; this._cover = cover; this._PS = 0.05; this._ROT = false; this._zone = null;\n"
        "    this._els = {\n"
        "      '.planwrap': { clientWidth: W, clientHeight: H },\n"
        "      '.plan': { style: {} },\n"
        "      '.house': { style: {} },\n"
        "      '.ov': { setAttribute() {} },\n"
        "      '.lbls': { innerHTML: '' },\n"
        "    };\n"
        "  }\n"
        "  _coLow() { return this._cover; }\n"
        "  $(sel) { return this._els[sel]; }\n"
        + sp_pw + "\n"
        + zone_helpers + "\n"
        + draw_plan + "\n"
        "}\n"
        + body,
        encoding="utf-8",
    )
    done = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_rotation_requires_clear_size_gain(tmp_path):
    """A near-square floor plan (~1.28 aspect ratio) stays upright; a long plan (1.8x) rotates on a wide pane."""
    out = run_js(tmp_path, """
const nearSquare = { minX: -2650, maxX: 11850, minY: -7500, maxY: 11000, HW: 14500, HH: 18500 };
const wide = new Card(nearSquare, 800, 600);
wide._drawPlan(true, false);
const veryWide = new Card(nearSquare, 1200, 420);
veryWide._drawPlan(true, false);
const longPlan = { minX: 0, maxX: 10000, minY: 0, maxY: 18000, HW: 10000, HH: 18000 };
const longWide = new Card(longPlan, 1200, 420);
longWide._drawPlan(true, false);
const longTall = new Card(longPlan, 390, 700);
longTall._drawPlan(true, false);
console.log(JSON.stringify({
  wide: wide._ROT, veryWide: veryWide._ROT, longWide: longWide._ROT, longTall: longTall._ROT,
}));
""")
    assert out == {"wide": False, "veryWide": False, "longWide": True, "longTall": False}


def test_sp_pw_roundtrip_and_canvas_transform_match(tmp_path):
    """_SP and _PW are exact inverses in both orientations and match houseCanvas's affine matrix."""
    out = run_js(tmp_path, """
const M = { minX: -2650, maxX: 11850, minY: -7500, maxY: 11000, HW: 14500, HH: 18500 };
const pts = [[-2650, 11000], [11850, -7500], [108, 432], [5925, 625]];
const results = [];
for (const rot of [false, true]) {
  const c = new Card(M, 800, 600);
  c._ROT = rot;
  c._PS = 0.04;
  for (const [x, y] of pts) {
    const [sx, sy] = c._SP(x, y);
    const [rx, ry] = c._PW(sx, sy);
    // houseCanvas maps X=(x-minX)*s, Y=(maxY-y)*s via T=[0,-1,1,0,0,HW*s] when rot, else identity
    const X = (x - M.minX) * c._PS, Y = (M.maxY - y) * c._PS;
    const [cx, cy] = rot ? [Y, M.HW * c._PS - X] : [X, Y];
    results.push({
      rot,
      invErr: Math.max(Math.abs(rx - x), Math.abs(ry - y)),
      canvasErr: Math.max(Math.abs(cx - sx), Math.abs(cy - sy)),
    });
  }
}
console.log(JSON.stringify(results));
""")
    for row in out:
        assert row["invErr"] < 1e-6, row
        assert row["canvasErr"] < 1e-6, row


def test_zone_hit_and_clamp_in_both_orientations(tmp_path):
    out = run_js(tmp_path, """
const M = { minX: -2000, maxX: 10000, minY: -5000, maxY: 8000, HW: 12000, HH: 13000 };
const res = [];
for (const rot of [false, true]) {
  const c = new Card(M, 800, 600);
  c._ROT = rot;
  c._PS = 0.05;
  c._zone = [1000, 1000, 3000, 3000];
  const mid = c._SP(2000, 2000);
  const far = c._SP(-1500, -4000);
  res.push({
    rot,
    hitInside: c._zoneHit(...mid),
    hitOutside: c._zoneHit(...far),
    clampedLow: c._clampZone([-3000, -6000, -1000, -4000]),
    clampedHigh: c._clampZone([9000, 7000, 12000, 9000]),
  });
}
console.log(JSON.stringify(res));
""")
    for row in out:
        assert row["hitInside"] is True
        assert row["hitOutside"] is False
        assert row["clampedLow"] == [-2000, -5000, 0, -3000]
        assert row["clampedHigh"] == [7000, 6000, 10000, 8000]
