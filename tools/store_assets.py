"""Google Play store graphics for the Android app (android/), into store/:

    uv run python tools/store_assets.py                  # icon-512.png and feature-graphic.png
    uv run python tools/store_assets.py a.png b.png ...  # store/screenshots/1.png, 2.png ... of these

icon-512.png is the app's icon (as the site's, see presentation.make_icon), feature-graphic.png is 1024x500.
The phone screenshots are taken of the app on a phone or emulator (adb exec-out screencap -p > a.png); landscape
ones are Android Auto's, taken with its Desktop Head Unit ("screenshot a.png" in its console; tools/android_auto_dhu.py).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from podtuber.presentation import INK, PAPER, TEXT, TITLE, _font, _visual, make_icon  # noqa: E402

STORE = ROOT / 'store'
LIGHT = '#cddbe8'


def screenshot(raw, path):
    """a phone's screenshot (adb exec-out screencap -p) as Play takes it: without the status and navigation bars, and
    widened, with the page's background, to 9:16 (Play wants at most twice as long as wide)"""
    image = Image.open(raw).convert('RGB')
    if image.width > image.height:  # a car's screen (Android Auto's head unit, 800x480): whole, twice as large
        image.resize((image.width * 2, image.height * 2), Image.LANCZOS).save(path, optimize=True)
        return
    scale = image.width / 1080
    image = image.crop((0, round(120 * scale), image.width, image.height - round(64 * scale)))
    width = max(image.width, round(image.height * 9 / 16))
    framed = Image.new('RGB', (width, image.height), image.getpixel((2, 2)))
    framed.paste(image, ((width - image.width) // 2, 0))
    framed.save(path, optimize=True)


def main():
    if sys.argv[1:]:  # screenshots: store/screenshots/<n>.png of each, in order
        (STORE / 'screenshots').mkdir(parents=True, exist_ok=True)
        for number, raw in enumerate(sys.argv[1:], 1):
            screenshot(raw, STORE / 'screenshots' / f'{number}.png')
        print('wrote', len(sys.argv) - 1, 'screenshots')
        return
    STORE.mkdir(exist_ok=True)
    icon = make_icon(512)
    icon.save(STORE / 'icon-512.png', optimize=True)

    image = Image.new('RGB', (1024, 500), INK)
    image.paste(icon.resize((300, 300), Image.LANCZOS), (60, 100))
    draw = ImageDraw.Draw(image)
    right = 964  # Hebrew, aligned right
    draw.text((right, 150), _visual('שיעורים לדרך'), font=_font(TITLE, 96), fill=PAPER, anchor='rm')
    for number, line in enumerate(('שיעורי תורה של רבנים רבים', 'בטלפון וברכב, ב־Android Auto')):
        draw.text((right, 270 + number * 62), _visual(line), font=_font(TEXT, 42), fill=LIGHT, anchor='rm')
    draw.text((right, 410), _visual('ממשיכים מאיפה שעצרתם'), font=_font(TEXT, 36), fill=PAPER, anchor='rm')
    image.save(STORE / 'feature-graphic.png', optimize=True)
    print('wrote', STORE / 'icon-512.png', STORE / 'feature-graphic.png')


if __name__ == '__main__':
    main()
