"""Re-create assets/icon.png and assets/icon.ico  (run: python tools_make_icon.py).  Needs Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "assets"
OUT.mkdir(exist_ok=True)
S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# vertical gradient inside a rounded square
grad = Image.new("RGBA", (S, S))
for y in range(S):
    t = y / S
    c = (int(31 + (47 - 31) * t), int(58 + (111 - 58) * t), int(77 + (237 - 77) * t), 255)
    ImageDraw.Draw(grad).line([(0, y), (S, y)], fill=c)
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=110, fill=255)
img.paste(grad, (0, 0), mask)
# a coin with a plus sign
d.ellipse([96, 96, 416, 416], fill=(127, 224, 176, 255))
d.rounded_rectangle([236, 150, 276, 362], radius=14, fill=(31, 58, 77, 255))
d.rounded_rectangle([150, 236, 362, 276], radius=14, fill=(31, 58, 77, 255))
img.save(OUT / "icon.png")
img.save(OUT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icons written to", OUT)
