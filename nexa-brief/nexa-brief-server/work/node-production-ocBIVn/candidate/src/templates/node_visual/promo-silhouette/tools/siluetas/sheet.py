import sys, math
from pathlib import Path
from PIL import Image, ImageDraw
src = Path(sys.argv[1]); out = sys.argv[2]
files = sorted(p for p in src.glob("*.png") if not p.name.startswith("_"))
if len(sys.argv) > 3: files = [f for f in files if f.stem in sys.argv[3].split(",")]
cols = 5; cw, ch = 360, 300
rows = math.ceil(len(files) / cols)
sheet = Image.new("RGB", (cols * cw, rows * ch), (235, 232, 222))
d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    im = Image.open(f).convert("RGBA")
    bg = Image.new("RGBA", im.size, (235, 232, 222, 255)); bg.alpha_composite(im); im = bg.convert("RGB")
    im.thumbnail((cw - 16, ch - 34))
    x, y = (i % cols) * cw, (i // cols) * ch
    sheet.paste(im, (x + (cw - im.width) // 2, y + 6))
    d.text((x + 8, y + ch - 22), f.stem, fill=(150, 0, 0))
sheet.save(out, quality=88)
print(len(files), out)
