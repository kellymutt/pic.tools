"""Draws icon.ico (based on photo_library from Material Icons, Apache 2.0)."""
from PIL import Image, ImageDraw

img = Image.new("RGBA", (960, 960), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
white = "#e3e3e3"
d.rounded_rectangle((0, 0, 959, 959), 200, fill="#000000")
d.rounded_rectangle((280, 160, 800, 680), 50, outline=white, width=56)
d.line([(160, 280), (160, 800), (680, 800)], fill=white, width=56, joint="curve")
d.polygon([(370, 590), (470, 460), (540, 545), (620, 440), (730, 590)], fill=white)
img.resize((256, 256), Image.Resampling.LANCZOS).save(
    "icon.ico", sizes=[(s, s) for s in (16, 32, 48, 64, 128, 256)])
