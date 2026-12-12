"""Opt-in caption fitting keeps native mobile text inside the canvas."""
from pathlib import Path
import shutil
import subprocess

import pytest


NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="Node is required for the shared canvas renderer test")
def test_opt_in_caption_fit_respects_safe_width_and_preserves_default():
    proto = Path(__file__).resolve().parents[2] / "src/templates/sandbox/_proto/proto.js"
    script = r'''
const fs = require('fs'), assert = require('assert');
const input = fs.readFileSync(process.argv[1], 'utf8');
const start = input.indexOf('  function drawCaption(');
const end = input.indexOf('  /* ---------- INTRO', start);
assert(start !== -1 && end !== -1, 'shared caption function missing');
const clamp = (x,a=0,b=1) => Math.min(b, Math.max(a,x));
const lerp = (a,b,k) => a+(b-a)*k;
const back = () => 1.1;
eval(input.slice(start, end));
function render(text, options) {
  const g = {
    font: '', stroke: false, result: null, scaleX: 1,
    save() {}, restore() {}, translate() {}, scale(x) { this.scaleX=x; },
    measureText(s) { return {width: s.length * Number(this.font.match(/([\d.]+)px/)[1]) * 0.7}; },
    fillText(s) { this.result={font:this.font,width:this.measureText(s).width,scale:this.scaleX}; },
    strokeText() {},
  };
  drawCaption(g,{W:1080,H:1920,U:1},[{text,t0:0,t1:2}],1,{size:72,stroke:false,...options});
  return g.result;
}
const phrase='NORMALMENTE PROPORCIONA UNA';
const original=render(phrase,{}), fitted=render(phrase,{fitWidth:0.9});
assert(original.width > 1080, 'fixture must reproduce overflow');
assert(fitted.width * fitted.scale <= 1080 * 0.9, 'opt-in must include animation overshoot');
assert(parseFloat(fitted.font.split(' ')[1]) < 72, 'long captions must reduce font size');
const short=render('DOS RECURSOS',{fitWidth:0.9});
assert.strictEqual(parseFloat(short.font.split(' ')[1]),72, 'short captions keep original size');
'''
    subprocess.run([NODE, "-e", script, str(proto)], check=True, capture_output=True, text=True)
