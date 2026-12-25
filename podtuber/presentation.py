"""
How a podcast and its lessons are presented to listeners, in podcast apps (and in the car) and on the index page:
short names that tell podcasts apart when cut short, clean lesson titles, descriptions, and artwork.
"""
import hashlib
import re
from functools import cache
from pathlib import Path

from podtuber.hebrew_dates import gematria, number_name

FONTS = Path(__file__).parent / 'fonts'
ART_DIR = 'art'  # where each podcast's artwork is written, next to the feeds
ART_SIZE = 1000

# a Hebrew year, as the sites write it: 'התשסה', 'תשע"ב', '[תשע"ב]', '(תשס"ד)', "תשפ'ג", 'תש"ע'
YEAR = re.compile(r'''\[\s*ה?(ת[שר][א-ת]?["'׳״]?[א-ת]?)\s*\]|\(\s*ה?(ת[שר][א-ת]?["'׳״]?[א-ת]?)\s*\)|'''
                  r'''(?<![א-ת])ה?(ת[שר][א-ת]?["'׳״]?[א-ת]?)(?![א-ת])''')
# a lesson's duration in its title: '[1:11:40]', '[48:10]'
DURATION = re.compile(r'\s*\[\d{1,2}:\d{2}(?::\d{2})?\]')
SEPARATORS = ' -–|·,:'
SOURCE_LABELS = {'אתר הרב': 'האתר של הרב', 'פודקאסט': 'הפודקאסט של הרב'}  # sources' names, as listeners read them
SEPARATOR = '[' + ''.join(map(re.escape, SEPARATORS)) + ']'
# podcasts of lessons that don't follow each other (a rav's general lessons, holidays over the years), which apps
# should list newest first; all others are courses, to be heard in order
EPISODIC = re.compile(r'^(כללי|שיעורים נוספים|ימי עיון|חגים|שו"ת|קצרים|ראש השנה|יום כיפור|סוכות|חנוכה|ט"ו בשבט|פורים|'
                      r'פסח|ל"ג בעומר|ספירת העומר|יום השואה|יום העצמאות|יום הזיכרון|יום ירושלים|שבועות|תשעה באב|'
                      r'עשרה בטבת|אלול|שובבים)(?![א-ת])')


def year_of(text):
    """the first Hebrew year written in the text, as 'תשע"ג' (None if there's none)"""
    for match in YEAR.finditer(text):
        if match.group(0) == 'תשעה' and text[match.end():].lstrip().startswith('באב'):
            continue  # the fast of Av, not the year תשע"ה
        letters = re.sub('[^א-ת]', '', next(group for group in match.groups() if group))
        if 700 <= gematria(letters) < 800:  # 5700-5799
            return match, number_name(gematria(letters))
    return None, None


def short_name(name, rav):
    """
    A podcast's name without its rav (podcast apps show him as its author, and its artwork shows him too), and with
    its year written one way, last: 'אגדות פרק חלק - התשסה - הרב אורי שרקי' -> 'אגדות פרק חלק · תשס"ה'
    """
    if rav:
        first_names, surname = rav.split()[1:-1], rav.split()[-1]
        # 'הרב יוסף קלנר', 'הרב קלנר', or the rav's first name alone, as Bnei David names some series: 'חגים - הרב אוהד'
        name = re.sub(rf'(?:^|\s*{SEPARATOR}*\s*)הרב\s+(?:{"|".join(map(re.escape, first_names + [surname]))})'
                      rf'(?:\s+{re.escape(surname)})?(?![א-ת])(?:\s+(?:שליט"א|זצ"ל))?', ' ', name)
    match, year = year_of(name)
    if match:
        name = name[:match.start()] + ' ' + name[match.end():]
    name = re.sub(r'\(\s*', '(', re.sub(r'\s*\)', ')', ' '.join(name.split())))  # '(בני דוד )' -> '(בני דוד)'
    name = re.sub(r'\(\)|\[\]', '', name)
    name = re.sub(r'\s*[-–]\s*(?=[(\[])', ' ', name)  # 'מאמר הדור - (בני דוד)' -> 'מאמר הדור (בני דוד)'
    name = re.sub(r'\s*[-–|]\s*(?=[-–|]|$)', '', ' '.join(name.split()))  # separators left with nothing between
    name = name.strip(SEPARATORS + ' ') or name
    return f'{name} · {year}' if year else name


def is_course(name):
    """whether a podcast's lessons are meant to be heard in order (by its name, as short_name gives it)"""
    return not EPISODIC.match(name)


def episode_title(title, series_name, rav, number=None):
    """
    A lesson's title, cleaned for a podcast app's one line: no duration (the app shows it), no rav, no repeated
    series name after a '|'; and in a course, its number first: '2. התמודדות עם מערכת שכלית ללא אקסיומות'
    """
    title = DURATION.sub('', title)
    if rav:
        surname = rav.split()[-1]
        title = re.sub(rf'\s*[-–|]?\s*הרב\s+(?:\S+\s+){{0,2}}{re.escape(surname)}(?![א-ת])', '', title)
    *before, last = [part.strip() for part in title.split('|')]
    plain = lambda text: re.sub(r'[^א-ת0-9 ]', '', text)
    series = plain(series_name.split(' · ')[0])
    # 'subject | the series [2]': the subject
    if before and (re.search(r'\[\d+\]$', last) or series and plain(last).startswith(series[:12])):
        title = ' | '.join(before)
    if number:
        title = re.sub(rf'\s*\[{number}\]', '', title)  # the number is put first
    title = ' '.join(title.split()).strip(SEPARATORS + ' ') or title
    return f'{number}. {title}' if number else title


def channel_description(name, rav, source, website, count, missing, years, base_url):
    lines = [f'{count} שיעורים של {rav}' + (f', {years}' if years else '') + f'. מתוך {source}: {website}']
    if missing:
        lines.append(f'חסרים {missing} שיעורים, שאין להם הקלטה באתר המקור.')
    lines.append(f'עוד סדרות של {rav} ושל רבנים אחרים: {base_url}')
    return '\n'.join(lines)


def episode_note(number, count, name, rav, source):
    lesson = f'שיעור {number} מתוך {count}' if number else 'שיעור'
    return f'{lesson} בסדרה "{name}", {rav}. פורסם ב{source}.'


def years_span(dates):
    """'תשס"ה' or 'תשס"ה–תשע"ג', of the teaching years of the dates"""
    from podtuber.hebrew_dates import year_name
    years = sorted({year_name(date) for date in dates}, key=gematria)
    if not years:
        return ''
    return years[0] if len(years) == 1 else f'{years[0]}–{years[-1]}'


# each rav's series are volumes in a cloth of his own (on the page, and in podcast apps), all of one family of quiet
# blues; a new rav's is by his name
CLOTHS = ['#3e6079', '#41597a', '#466873', '#456a8c', '#53687b', '#36506e', '#2f5f74', '#4a5f86', '#3a6a80', '#5a6470',
          '#3c4f63', '#4b6f82']
INK, PAPER = '#2f4a66', '#eef1f5'  # the site's own color (its icon's), and what's written on it
TITLE, TEXT = 'IBMPlexSansHebrew-Bold.ttf', 'IBMPlexSansHebrew-Medium.ttf'
RAV_CLOTHS = {rav: CLOTHS[number % len(CLOTHS)] for number, rav in enumerate((
    'הרב אורי שרקי', 'הרב יוסף קלנר', 'הרב אליעזר קשתיאל', 'הרב מוטי פרנקו', 'הרב אלישע וישליצקי', 'הרב שלמה אבינר',
    'הרב אלי סדן', 'הרב אשר וייס', 'הרב אוהד תירוש', 'הרב יהושע צוקרמן', 'הרב אברהם שילר', 'הרב בני אייזנר',
    'הרב יהודה סדן', 'הרב עקיבא קשתיאל', 'הרב גיורא רדלר', 'הרב יגאל לוינשטיין', 'הרב חיים וידאל'))}


def rav_color(rav):
    return RAV_CLOTHS.get(rav) or CLOTHS[int(hashlib.sha1(rav.encode()).hexdigest(), 16) % len(CLOTHS)]


# the square of each portrait that's shown (its left, top and side, of the photo's width), so that the ravs' faces are
# of about one size: the photos themselves are as they were taken
PORTRAITS = {
    'akiva-kashtiel.jpg': (0, 0, .95), 'eli-sadan.jpg': (.135, .1, .7), 'eliezer-kashtiel.jpg': (.12, .08, .76),
    'elisha-wishlitzky.jpg': (.04, .02, .92), 'mordechai-franco.jpg': (.16, .12, .6), 'ohad-tirosh.jpg': (.24, .04, .6),
    'sherki.jpg': (.04, 0, .95), 'shlomo-aviner.webp': (.36, .04, .42), 'yehoshua-zuckerman.jpg': (.06, .02, .85),
    'yehuda-sadan.jpg': (.1, .06, .76), 'yigal-levinstein.jpg': (.15, .03, .75), 'yosef-kalner.jpg': (.04, .03, .92),
}


def portrait_square(path):
    return PORTRAITS.get(Path(path).name, (0, 0, 1))


def _shade(color, factor):
    """the color, darker"""
    return '#' + ''.join(f'{round(int(color[i:i + 2], 16) * factor):02x}' for i in (1, 3, 5))


@cache
def _font(name, size):
    from PIL import ImageFont
    # the basic layout, everywhere: the text is given in visual order (_visual), which Pillow with libraqm (as on
    # GitHub's runners) would reverse again
    return ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.BASIC)


def _visual(text):
    """Hebrew in visual order, for Pillow without a text-layout library"""
    from bidi import get_display
    # brackets in right-to-left text face the other way, which get_display leaves to the text-layout library
    return get_display(text, base_dir='R').translate(str.maketrans('()[]', ')(]['))


def typeset(text):
    """with Hebrew's own marks, for typewritten ones: תשס״ה for תשס"ה, and פרק ג׳ for פרק ג'"""
    return re.sub("(?<=[א-ת])'(?![א-ת])", '׳', re.sub('(?<=[א-ת])"(?=[א-ת])', '״', text))


def _wrap(draw, text, font, width):
    lines, line = [], ''
    for word in text.split():
        candidate = f'{line} {word}'.strip()
        if draw.textlength(_visual(candidate), font=font) <= width or not line:
            line = candidate
        else:
            lines.append(line)
            line = word
    return lines + [line] if line else lines


def _title_lines(draw, title, width):
    """
    a cover's title: its lines, and the size of their letters. In one line, if it's large enough in it; or else in as
    few lines as it can be large in, of about one length (so a short name isn't broken for nothing)
    """
    def fitting(count, sizes):
        for size in sizes:
            font = _font(TITLE, size)
            if len(_wrap(draw, title, font, width)) <= count and \
                    all(draw.textlength(_visual(word), font=font) <= width for word in title.split()):
                narrowest = width  # as narrow as it can be, without another line: so the lines are of about one length
                lines = _wrap(draw, title, font, narrowest)
                while narrowest > width / 3 and len(_wrap(draw, title, font, narrowest - 20)) == len(lines) and \
                        all(draw.textlength(_visual(word), font=font) <= narrowest - 20 for word in title.split()):
                    narrowest -= 20
                    lines = _wrap(draw, title, font, narrowest)
                return lines, size
        return None
    sizes = (190, 172, 156, 142, 128, 116, 104, 94, 84, 74, 64)
    return (fitting(1, sizes[:6]) or fitting(2, sizes[:7]) or fitting(3, sizes[:8]) or fitting(4, sizes)
            or (_wrap(draw, title, _font(TITLE, 56), width)[:6], 56))


def make_artwork(path, name, rav, source, portrait=None):
    """
    A series' cover, a square: a volume in its rav's cloth, its spine at the right (as Hebrew books'), with the series'
    name, as large as fits in up to four lines, its year, and at the foot the rav's name, and his portrait if there's one
    """
    from PIL import Image, ImageDraw
    size, spine, margin = ART_SIZE, 60, 76
    color = rav_color(rav)
    image = Image.new('RGB', (size, size), color)
    draw = ImageDraw.Draw(image)
    draw.rectangle((size - spine, 0, size, size), fill=_shade(color, 0.72))
    right, foot = size - spine - 64, size - margin
    name = typeset(name)
    title, year = (name.rsplit(' · ', 1) + [''])[:2] if ' · ' in name else (name, '')
    lines, font_size = _title_lines(draw, title, right - margin)
    y = margin + font_size * .8  # by the lines' feet: by their tops, a line with a lamed would be lower
    for line in lines:
        draw.text((right, y), _visual(line), font=_font(TITLE, font_size), fill='#ffffff', anchor='rs')
        y += font_size * 1.1
    if year:
        draw.text((right, y - font_size * 1.1 + 100), _visual(year), font=_font(TEXT, 66), fill='#dbe4ee', anchor='rs')
    left = margin
    if portrait and Path(portrait).is_file():
        image.paste(_face(portrait, 230), (left, foot - 230))
        left += 230 + 40
    for font_size in (72, 64, 56, 48):
        font = _font(TEXT, font_size)
        lines = _wrap(draw, rav, font, right - left)
        if len(lines) == 1:
            break
    for number, line in enumerate(reversed(lines)):
        draw.text((right, foot - number * font_size * 1.15), _visual(line), font=font, fill='#ffffff', anchor='rs')
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, quality=86, optimize=True)


def _face(portrait, side):
    """the square of a portrait that's shown, of that side"""
    from PIL import Image
    face = Image.open(portrait).convert('RGB')
    x, top, width = (round(part * face.width) for part in portrait_square(portrait))
    width = min(width, face.width - x, face.height - top)
    return face.crop((x, top, x + width, top + width)).resize((side, side), Image.LANCZOS)


def make_face(path, rav, portrait=None, size=192):
    """a rav as a small image (the app's mini player): his portrait, or his surname, beside his cloth as a spine"""
    from PIL import Image, ImageDraw
    spine, color = 24, rav_color(rav)
    image = Image.new('RGB', (size, size), color)
    if portrait and Path(portrait).is_file():
        # of its middle, as the spine takes some of its width
        image.paste(_face(portrait, size).crop((spine // 2, 0, size - spine // 2, size)), (0, 0))
    else:
        draw, surname = ImageDraw.Draw(image), _visual(rav.split()[-1])
        draw.rectangle((size - spine, 0, size, size), fill=_shade(color, 0.72))
        for font_size in (56, 48, 40, 34, 28):
            if draw.textlength(surname, font=_font(TITLE, font_size)) <= size - spine - 16:
                break
        draw.text(((size - spine) / 2, size / 2), surname, font=_font(TITLE, font_size), fill='#ffffff', anchor='mm')
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, quality=88, optimize=True)


def make_avatar(path, rav, size=256):
    """a rav without a portrait, as the index page shows him: his surname's first letter, on his color"""
    from PIL import Image, ImageDraw
    image = Image.new('RGB', (size, size), rav_color(rav))
    ImageDraw.Draw(image).text((size / 2, size / 2), rav.split()[-1][0], font=_font(TITLE, size // 2),
                               fill='#ffffff', anchor='mm')
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)


def _curve(start, *points):
    """a Bezier curve (an SVG path's C or Q), as points along it"""
    points, steps = [start, *points], 40
    for step in range(steps + 1):
        left = points
        while len(left) > 1:
            left = [tuple(a + (b - a) * step / steps for a, b in zip(one, other)) for one, other in zip(left, left[1:])]
        yield left[0]


def make_icon(size):
    """the site's icon, and the app's: an open book, with sound waves over it (as index_page.FAVICON, which it's drawn by)"""
    from PIL import Image, ImageDraw
    big = size * 4  # drawn larger, for smooth edges
    k = big / 64
    image = Image.new('RGB', (big, big), INK)
    draw = ImageDraw.Draw(image)
    book = [*_curve((10, 27), (18, 23), (26, 24), (32, 29)), *_curve((32, 29), (38, 24), (46, 23), (54, 27)),
            *_curve((54, 52), (46, 48), (38, 49), (32, 54)), *_curve((32, 54), (26, 49), (18, 48), (10, 52))]
    draw.polygon([(x * k, y * k) for x, y in book], fill=PAPER)
    draw.line([(32 * k, 29 * k), (32 * k, 54 * k)], fill=INK, width=round(2.5 * k))
    for wave in (_curve((23, 17), (32, 9), (41, 17)), _curve((18, 12), (32, 0), (46, 12))):
        for x, y in _dense(list(wave)):
            draw.ellipse([(x - 1.75) * k, (y - 1.75) * k, (x + 1.75) * k, (y + 1.75) * k], fill=PAPER)
    return image.resize((size, size), Image.LANCZOS)


def _dense(points):
    """points close enough on a line for a round pen's marks to be one stroke"""
    for (x, y), (to_x, to_y) in zip(points, points[1:]):
        for part in range(12):
            yield x + (to_x - x) * part / 12, y + (to_y - y) * part / 12
    yield points[-1]


def make_site_images(directory, title, tagline, podcasts, ravs):
    """the site's icons (for adding it to a phone's home screen) and its link preview image (for WhatsApp and the like)"""
    from PIL import Image, ImageDraw
    for size in (180, 192, 512, 1024):  # 1024: the iPhone app's (ios/build.sh takes it from the site)
        make_icon(size).save(directory / f'icon-{size}.png', optimize=True)
    image = Image.new('RGB', (1200, 630), INK)
    draw = ImageDraw.Draw(image)
    draw.text((600, 200), _visual(title), font=_font(TITLE, 120), fill=PAPER, anchor='mm')
    for number, line in enumerate(_wrap(draw, tagline, _font(TEXT, 44), 1000)):
        draw.text((600, 330 + number * 62), _visual(line), font=_font(TEXT, 44), fill='#cddbe8', anchor='mm')
    draw.text((600, 530), _visual(f'{podcasts} סדרות · {ravs} רבנים'), font=_font(TEXT, 40), fill=PAPER,
              anchor='mm')
    image.save(directory / 'og.png', optimize=True)
