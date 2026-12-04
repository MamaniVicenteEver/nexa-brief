#!/usr/bin/env python3
"""TTF/OTF → typeface.json (formato de three.js FontLoader) para títulos 3D extruidos.
Uso: font2typeface.py <fuente.ttf> <salida.typeface.json> [--chars "..."]"""
import json, sys, argparse
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen

DEFAULT = ''.join(chr(c) for c in range(32, 127)) + 'ÁÉÍÓÚÜÑáéíóúüñ¿¡°ºª·–—’‘“”«»ÀÂÄÇÈÊËÎÏÔÖÙÛàâäçèêëîïôöùûÿßÆæØøÅåŁłŃńŚśŹźŻżĄąĘęČčŠšŽžŘřŤťĎďŇňĚěŮů€'

class TypefacePen(BasePen):
    def __init__(self, glyphset):
        super().__init__(glyphset); self.cmds = []
    def _moveTo(self, p): self.cmds += ['m', round(p[0]), round(p[1])]
    def _lineTo(self, p): self.cmds += ['l', round(p[0]), round(p[1])]
    def _qCurveToOne(self, c, p): self.cmds += ['q', round(p[0]), round(p[1]), round(c[0]), round(c[1])]
    def _curveToOne(self, c1, c2, p): self.cmds += ['b', round(p[0]), round(p[1]), round(c1[0]), round(c1[1]), round(c2[0]), round(c2[1])]
    def _closePath(self): pass

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('--chars', default=DEFAULT)
    a = ap.parse_args()
    f = TTFont(a.src); gs = f.getGlyphSet(); cmap = f.getBestCmap(); upem = f['head'].unitsPerEm
    glyphs = {}
    for ch in dict.fromkeys(a.chars):
        g = cmap.get(ord(ch))
        if not g: continue
        pen = TypefacePen(gs); gs[g].draw(pen)
        xs = pen.cmds[1::1]
        adv = f['hmtx'][g][0]
        nums = [v for v in pen.cmds if not isinstance(v, str)]
        glyphs[ch] = {'ha': adv, 'x_min': min(nums[0::2]) if nums else 0, 'x_max': max(nums[0::2]) if nums else adv, 'o': ' '.join(str(v) for v in pen.cmds)}
    hh = f['hhea']; head = f['head']; name = f['name'].getDebugName(1) or 'font'
    out = {'glyphs': glyphs, 'familyName': name, 'ascender': hh.ascent, 'descender': hh.descent,
           'underlinePosition': f['post'].underlinePosition, 'underlineThickness': f['post'].underlineThickness,
           'boundingBox': {'xMin': head.xMin, 'yMin': head.yMin, 'xMax': head.xMax, 'yMax': head.yMax},
           'resolution': upem, 'original_font_information': {'format': 0, 'fontFamily': name}, 'cssFontWeight': 'bold', 'cssFontStyle': 'normal'}
    json.dump(out, open(a.out, 'w'), separators=(',', ':'))
    print(f'{a.out}: {len(glyphs)} glifos, upem {upem}')

if __name__ == '__main__': main()
