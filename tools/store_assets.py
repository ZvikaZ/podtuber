"""Google Play store graphics for the Android app (android/), into store/:

    uv run python tools/store_assets.py                  # icon-512.png and feature-graphic.png
    uv run python tools/store_assets.py a.png b.png ...  # store/screenshots/1.png, 2.png ... of these

icon-512.png is the app's icon (as the site's, see presentation.make_site_images), feature-graphic.png is 1024x500.
The phone screenshots are taken of the app on a phone or emulator (adb exec-out screencap -p > a.png).
"""
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from podtuber.presentation import _font, _visual, make_site_images  # noqa: E402

STORE = ROOT / 'store'
CLOTH, PAPER, LIGHT = '#0f5450', '#eef1f0', '#d5e2df'


def screenshot(raw, path):
    """a phone's screenshot (adb exec-out screencap -p) as Play takes it: without the status and navigation bars, and
    widened, with the page's background, to 9:16 (Play wants at most twice as long as wide)"""
    image = Image.open(raw).convert('RGB')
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
    with tempfile.TemporaryDirectory() as tmp:
        make_site_images(Path(tmp), 'שיעורים לדרך', '', 0, 0)
        icon = Image.open(Path(tmp) / 'icon-512.png').convert('RGB')
    icon.save(STORE / 'icon-512.png', optimize=True)

    image = Image.new('RGB', (1024, 500), CLOTH)
    image.paste(icon.resize((300, 300), Image.LANCZOS), (60, 100))
    draw = ImageDraw.Draw(image)
    right = 964  # Hebrew, aligned right
    draw.text((right, 150), _visual('שיעורים לדרך'), font=_font('FrankRuhlLibre.ttf', 104), fill=PAPER, anchor='rm')
    for number, line in enumerate(('שיעורי תורה של רבנים רבים', 'בטלפון וברכב, ב־Android Auto')):
        draw.text((right, 270 + number * 62), _visual(line), font=_font('Heebo.ttf', 44), fill=LIGHT, anchor='rm')
    draw.text((right, 410), _visual('ממשיכים מאיפה שעצרתם'), font=_font('Heebo.ttf', 36), fill=PAPER, anchor='rm')
    image.save(STORE / 'feature-graphic.png', optimize=True)
    print('wrote', STORE / 'icon-512.png', STORE / 'feature-graphic.png')


if __name__ == '__main__':
    main()
