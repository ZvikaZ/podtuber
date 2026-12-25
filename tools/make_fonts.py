"""The page's and the app's font, cut down from podtuber/fonts (IBM Plex Sans Hebrew) to the letters they show (Hebrew,
with niqqud, Latin, digits and punctuation):

    uv run --with fonttools --with brotli python tools/make_fonts.py

static/fonts/*.woff2 are the page's, android/app/src/main/res/font/*.ttf the app's, and ios/fonts/*.ttf the iPhone
app's (named by its PostScript name, as iOS takes it). A font cut down is a changed one, and Plex's license keeps its
name for the original: so ours is named "Shiurim Sans".
"""
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
SOURCE, PAGE, APP = ROOT / 'podtuber/fonts', ROOT / 'static/fonts', ROOT / 'android/app/src/main/res/font'
IOS = ROOT / 'ios/fonts'
LETTERS = [*range(0x20, 0x7f), *range(0xa0, 0x100), *range(0x591, 0x5f5), *range(0x2010, 0x2028), 0x2030, 0x2039,
           0x203a, 0x20aa, 0x2212, 0xd7]
WEIGHTS = {400: 'Regular', 500: 'Medium', 600: 'SemiBold', 700: 'Bold'}


def cut(weight, path, flavor=None):
    font = TTFont(SOURCE / f'IBMPlexSansHebrew-{WEIGHTS[weight]}.ttf')
    options = subset.Options()
    options.flavor = flavor
    options.layout_features = ['*']
    options.notdef_outline = True
    options.name_IDs = ['*']
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=LETTERS)
    cutter.subset(font)
    for record in font['name'].names:
        if record.nameID in (1, 16):  # family
            record.string = 'Shiurim Sans'
        if record.nameID in (3, 4, 6):  # unique id, full name, PostScript name
            record.string = f'ShiurimSans-{weight}'
    path.parent.mkdir(parents=True, exist_ok=True)
    subset.save_font(font, str(path), options)
    print(path.relative_to(ROOT), path.stat().st_size // 1024, 'KB')


for weight in WEIGHTS:
    cut(weight, PAGE / f'sans-{weight}.woff2', 'woff2')
    cut(weight, APP / f'sans_{weight}.ttf')
    cut(weight, IOS / f'ShiurimSans-{weight}.ttf')
