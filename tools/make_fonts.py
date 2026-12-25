"""The page's and the app's fonts, cut down from podtuber/fonts to the letters they show (Hebrew, with niqqud, Latin,
digits and punctuation), so a phone gets about 80KB of them rather than 300KB:

    uv run --with fonttools --with brotli python tools/make_fonts.py

static/fonts/*.woff2 are the page's (every weight in one file), and android/app/src/main/res/font/*.ttf the app's (a
file per weight, as its text views take them). ios/fonts/*.ttf are the iPhone app's, the same files with a name of
their own each ("Heebo-600"): iOS takes a font by its PostScript name, which the weights cut from one variable font
share ("Heebo-Regular"), so it would load only one of them.
"""
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
SOURCE, PAGE, APP = ROOT / 'podtuber/fonts', ROOT / 'static/fonts', ROOT / 'android/app/src/main/res/font'
IOS = ROOT / 'ios/fonts'
LETTERS = [*range(0x20, 0x7f), *range(0xa0, 0x100), *range(0x591, 0x5f5), *range(0x2010, 0x2028), 0x2030, 0x2039,
           0x203a, 0x20aa, 0x2212, 0xd7]
WEIGHTS = {'FrankRuhlLibre': (600,), 'Heebo': (400, 500, 600)}
NAMES = {'FrankRuhlLibre': 'frank_ruhl', 'Heebo': 'heebo'}


def cut(font, path, flavor=None):
    options = subset.Options()
    options.flavor = flavor
    options.layout_features = ['*']
    options.notdef_outline = True
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=LETTERS)
    cutter.subset(font)
    path.parent.mkdir(parents=True, exist_ok=True)
    subset.save_font(font, str(path), options)
    print(path.relative_to(ROOT), path.stat().st_size // 1024, 'KB')


def renamed(path, name):
    """the font at path, named name (its PostScript and full names) and saved as ios/fonts/<name>.ttf"""
    font = TTFont(path)
    for record in font['name'].names:
        if record.nameID in (3, 4, 6):  # unique id, full name, PostScript name
            record.string = name
    target = IOS / f'{name}.ttf'
    target.parent.mkdir(parents=True, exist_ok=True)
    font.save(target)
    print(target.relative_to(ROOT), target.stat().st_size // 1024, 'KB')


for name, weights in WEIGHTS.items():
    cut(TTFont(SOURCE / f'{name}.ttf'), PAGE / f'{NAMES[name]}.woff2', 'woff2')
    for weight in weights:
        cut(instantiateVariableFont(TTFont(SOURCE / f'{name}.ttf'), {'wght': weight}),
            APP / f'{NAMES[name]}_{weight}.ttf')
        renamed(APP / f'{NAMES[name]}_{weight}.ttf', f'{name}-{weight}')
