"""Draws the app icon: swipe_switcher/assets/icon.png and packaging/icon.ico. Run: python packaging/make_icon.py"""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
S = 1024


def draw():
    # violet gradient tile
    grad = Image.new("RGBA", (S, S))
    px = grad.load()
    a, b = (0x6d, 0x6a, 0xfe), (0xa3, 0x5c, 0xff)
    for y in range(S):
        for x in range(S):
            t = (x + y) / (2 * S)
            px[x, y] = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((32, 32, S - 32, S - 32), radius=230, fill=255)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    w = (255, 255, 255, 255)
    # open hand: palm, four fingers, thumb
    d.rounded_rectangle((330, 470, 690, 800), radius=150, fill=w)
    for x, top in ((340, 300), (430, 230), (520, 250), (610, 320)):
        d.rounded_rectangle((x, top, x + 74, 600), radius=37, fill=w)
    thumb = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(thumb).rounded_rectangle((180, 520, 420, 600), radius=40, fill=w)
    thumb = thumb.rotate(-38, center=(380, 600))
    img.alpha_composite(thumb)
    # swipe arrows
    for sx in (1, -1):
        cx = 512 + sx * 330
        d.line((cx - sx * 40, 220, cx + sx * 40, 300), fill=(255, 255, 255, 200), width=34)
        d.line((cx + sx * 40, 300, cx - sx * 40, 380), fill=(255, 255, 255, 200), width=34)
    return img


if __name__ == "__main__":
    img = draw()
    img.resize((256, 256), Image.LANCZOS).save(os.path.join(HERE, "..", "swipe_switcher", "assets", "icon.png"))
    img.save(os.path.join(HERE, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icon written")
