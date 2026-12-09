#!/usr/bin/env python3
"""Put a Rackside screenshot inside an Apple product bezel for the website.

Apple's marketing guidelines require Apple-provided bezels (never drawn devices) and
real app screens (never a blank screen or a Home Screen). Download the bezels from
https://developer.apple.com/design/resources/#product-bezels after accepting the license.
They are not committed to this repo.

Usage
  python3 compose.py BEZEL.png SCREEN.png OUT.webp
      Screenshot inside the bezel. The screen opening is found automatically
      (the transparent area enclosed by the frame), and the screenshot is scaled to fill it.

  python3 compose.py BEZEL.png --launch iphone|tv OUT.webp
      The app's real launch screen (Rackside symbol centered on Charcoal), sized the way
      the app shows it: 170 of 402 points wide on iPhone, 420 of 1920 on Apple TV.

Needs Pillow:  pip install pillow
"""
import sys
from collections import deque
from pathlib import Path

from PIL import Image

CHARCOAL = (0x14, 0x14, 0x14, 255)
SYMBOL = Path(__file__).with_name("rackside-symbol-transparent.png")
LAUNCH_WIDTH = {"iphone": 170 / 402, "tv": 420 / 1920}
WEB_MAX = 1600  # longest side of the published image, in pixels


def screen_box(bezel: Image.Image) -> tuple[tuple[int, int, int, int], Image.Image]:
    """Bounding box of the transparent opening enclosed by the device frame, and a mask
    of everything outside the device (so the screenshot never shows past the frame)."""
    w, h = bezel.size
    alpha = bezel.getchannel("A").load()
    outside = bytearray(w * h)
    queue = deque((x, y) for x in (0, w - 1) for y in (0, h - 1))
    while queue:
        x, y = queue.popleft()
        i = y * w + x
        if outside[i] or alpha[x, y] > 0:
            continue
        outside[i] = 1
        if x > 0: queue.append((x - 1, y))
        if x < w - 1: queue.append((x + 1, y))
        if y > 0: queue.append((x, y - 1))
        if y < h - 1: queue.append((x, y + 1))
    xs, ys = [], []
    for y in range(h):
        row = y * w
        for x in range(w):
            if alpha[x, y] == 0 and not outside[row + x]:
                xs.append(x)
                ys.append(y)
    if not xs:
        sys.exit("No enclosed transparent screen found. Is this an Apple bezel PNG with a transparent screen?")
    mask = Image.frombytes("L", (w, h), bytes(outside)).point(lambda v: 0 if v else 255)
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1), mask


def launch_screen(size: tuple[int, int], device: str) -> Image.Image:
    screen = Image.new("RGBA", size, CHARCOAL)
    symbol = Image.open(SYMBOL).convert("RGBA")
    width = round(size[0] * LAUNCH_WIDTH[device])
    symbol = symbol.resize((width, round(symbol.height * width / symbol.width)), Image.LANCZOS)
    screen.alpha_composite(symbol, ((size[0] - symbol.width) // 2, (size[1] - symbol.height) // 2))
    return screen


def main(argv: list[str]) -> None:
    if len(argv) == 4 and argv[2] != "--launch":
        bezel_path, screen_arg, out = argv[1], argv[2], argv[3]
        device = None
    elif len(argv) == 5 and argv[2] == "--launch" and argv[3] in LAUNCH_WIDTH:
        bezel_path, device, out = argv[1], argv[3], argv[4]
    else:
        sys.exit(__doc__)

    bezel = Image.open(bezel_path).convert("RGBA")
    (left, top, right, bottom), inside = screen_box(bezel)
    size = (right - left, bottom - top)
    if device:
        screen = launch_screen(size, device)
    else:
        shot = Image.open(screen_arg).convert("RGBA")
        # Fill the opening without stretching: scale to cover, then trim the overflow evenly.
        scale = max(size[0] / shot.width, size[1] / shot.height)
        shot = shot.resize((round(shot.width * scale), round(shot.height * scale)), Image.LANCZOS)
        cx, cy = (shot.width - size[0]) // 2, (shot.height - size[1]) // 2
        screen = shot.crop((cx, cy, cx + size[0], cy + size[1]))

    canvas = Image.new("RGBA", bezel.size, (0, 0, 0, 0))
    canvas.paste(screen, (left, top))
    canvas.alpha_composite(bezel)
    canvas.putalpha(Image.composite(canvas.getchannel("A"), Image.new("L", canvas.size, 0), inside))
    canvas = canvas.crop(canvas.getbbox())
    canvas.thumbnail((WEB_MAX, WEB_MAX), Image.LANCZOS)
    canvas.save(out, quality=90) if out.endswith(".webp") else canvas.save(out)
    print(f"{out}: {canvas.size[0]}x{canvas.size[1]} (screen {size[0]}x{size[1]} at {left},{top})")


if __name__ == "__main__":
    main(sys.argv)
