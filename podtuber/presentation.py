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


def _balanced(words, font, count):
    """the words in that many lines, the longest of them as short as can be: (its width, the lines)"""
    from itertools import combinations
    best = None
    for cuts in combinations(range(1, len(words)), count - 1):
        lines = [' '.join(words[start:end]) for start, end in zip((0,) + cuts, cuts + (len(words),))]
        widest = max(font.getlength(_visual(line)) for line in lines)
        if best is None or widest < best[0]:
            best = (widest, lines)
    return best


def _title_lines(title, width, height, sizes=range(156, 87, -4), leading=1.05):
    """
    a cover's title: its lines, of about one length, and the size of their letters: the largest that fits the box, in
    as few lines as it needs; but rather two lines, large, than one line in small letters
    """
    words = title.split()

    def fitting(counts, sizes):
        for size in sizes:
            for count in counts:
                if count <= len(words):
                    widest, lines = _balanced(words, _font(TITLE, size), count)
                    if widest <= width and size * leading * count <= height:
                        return lines, size
        return None

    found = fitting((1, 2, 3, 4), sizes)
    if found and len(found[0]) == 1 and found[1] < 110 and len(words) > 1:
        found = fitting((2,), range(156, 103, -4)) or found
    if found:
        return found
    from PIL import Image, ImageDraw  # too long even at the smallest size: as many lines as it takes (six at most)
    return _wrap(ImageDraw.Draw(Image.new('L', (1, 1))), title, _font(TITLE, sizes[-1]), width)[:6], sizes[-1]


def cover_parts(name):
    """a series' name as its cover shows it: the title, what's in brackets at its end (a subtitle), and its year"""
    name = typeset(name)
    title, year = name.rsplit(' · ', 1) if ' · ' in name else (name, '')
    bracketed = re.search(r'\s*(\([^()]*\))$', title)
    if bracketed and bracketed.start() > 0:
        return title[:bracketed.start()].strip(), bracketed.group(1), year
    return title.strip(), '', year


def _cloth(rav):
    """a cover's cloth: the rav's color with a faint weave (the same for all his covers), and its spine, with depth"""
    import random
    from PIL import Image, ImageChops, ImageDraw
    color = rav_color(rav)
    rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    tile = Image.frombytes('L', (250, 250), random.Random(rav).randbytes(250 * 250))
    tile = tile.point(lambda v: 128 + (v - 128) // 24)  # faint: ±5
    weave = Image.new('L', (ART_SIZE, ART_SIZE))
    for x in range(0, ART_SIZE, 250):
        for y in range(0, ART_SIZE, 250):
            weave.paste(tile, (x, y))
    image = ImageChops.add(Image.new('RGB', (ART_SIZE, ART_SIZE), rgb), Image.merge('RGB', [weave] * 3), offset=-128)
    draw = ImageDraw.Draw(image)
    spine = tuple(int(c * .72) for c in rgb)
    left = ART_SIZE - COVER_SPINE
    draw.rectangle((left, 0, ART_SIZE, ART_SIZE), fill=spine)
    for i in range(20):  # darker where it meets the cover
        draw.line((left + i, 0, left + i, ART_SIZE), fill=tuple(int(c * (.82 + .18 * i / 20)) for c in spine))
    draw.line((left - 2, 0, left - 2, ART_SIZE), fill=tuple(min(255, int(c * 1.12)) for c in rgb), width=2)
    return image, rgb


COVER_SPINE, COVER_MARGIN = 60, 64


def make_artwork(path, name, rav, source, portrait=None):
    """
    A series' cover, a square: a volume in its rav's cloth, its spine at the right (as Hebrew books'). Its title as
    large as fits, with what's in brackets under it and its year; at the foot, the rav's portrait, large, and his name
    beside it ('הרב' small, over his name, as large as fits in one line). A rav without a portrait: his name, under a
    short rule
    """
    from PIL import Image, ImageChops, ImageDraw, ImageEnhance
    margin = COVER_MARGIN
    right, foot = ART_SIZE - COVER_SPINE - margin, ART_SIZE - margin
    image, rgb = _cloth(rav)
    title, subtitle, year = cover_parts(name)
    honorific, called = rav.split(' ', 1) if rav.startswith('הרב ') else ('', rav)
    portrait = portrait if portrait and Path(portrait).is_file() else None
    called_width = lambda size: _font(TITLE, size).getlength(_visual(called))
    # the portrait: 470 square, or a little smaller (380 at least), so a long name still fits beside it in one line
    side = int(max(380, min(470, right - margin - 36 - called_width(56))))
    if portrait:
        face = ImageEnhance.Color(_face(portrait, side)).enhance(.87)  # toned a little towards the cloth
        face = Image.blend(face, ImageChops.multiply(face, Image.new('RGB', face.size, rgb)), .1)
        mask = Image.new('L', (side * 3, side * 3), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, side * 3 - 1, side * 3 - 1), 84, fill=255)
        image.paste(face, (margin, foot - side), mask.resize((side, side), Image.LANCZOS))
    draw = ImageDraw.Draw(image, 'RGBA')
    if portrait:
        draw.rounded_rectangle((margin + 1, foot - side + 1, margin + side - 2, foot - 2), 27,
                               outline=(255, 255, 255, 56), width=2)
    # the rav's name in one line, as large as fits it (a short name larger), or else in two lines
    name_left = margin + side + 36 if portrait else margin
    size = 92
    while size > 56 and called_width(size) > right - name_left:
        size -= 4
    lines = [called]
    if called_width(size) > right - name_left and ' ' in called:
        lines = _balanced(called.split(), _font(TITLE, size), 2)[1]
    y = foot
    for line in reversed(lines):
        draw.text((right, y), _visual(line), font=_font(TITLE, size), fill='#ffffff', anchor='rs')
        y -= size * 1.12
    if honorific:
        draw.text((right, y - 2), _visual(honorific), font=_font(TEXT, 50), fill=(255, 255, 255, 178), anchor='rs')
        y -= 50
    if portrait:
        bottom = foot - side - 40
    else:
        draw.rectangle((right - 120, y - 40, right, y - 37), fill=(255, 255, 255, 89))
        bottom = y - 80
    # the title, its subtitle and year: centred in the height above
    years = 90 if year else 0
    lines, size = _title_lines(title, right - margin, bottom - margin - years - (80 if subtitle else 0))
    sub_size = 0
    if subtitle:
        sub_size = max(40, min(64, int(size * .55)))
        while _font(TEXT, sub_size).getlength(_visual(subtitle)) > right - margin and sub_size > 36:
            sub_size -= 2
    block = size * 1.05 * len(lines) + sub_size * 1.25 + years
    y = margin + max(0, (bottom - margin - block) / 2) + size * .8
    for line in lines:
        draw.text((right, y), _visual(line), font=_font(TITLE, size), fill='#ffffff', anchor='rs')
        y += size * 1.05
    y -= size * 1.05
    if subtitle:
        y += sub_size * 1.25
        draw.text((right, y), _visual(subtitle), font=_font(TEXT, sub_size), fill=(255, 255, 255, 217), anchor='rs')
    if year:  # under the letters' tails
        y += (sub_size or size) * .28 + 56
        draw.text((right, y), _visual(year), font=_font(TEXT, 46), fill=(255, 255, 255, 191), anchor='rs')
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


def make_icon(size):
    """the site's icon, and the app's: an open book, with sound waves over it (as index_page.FAVICON)"""
    from PIL import Image, ImageDraw
    icon = Image.new('RGB', (size, size), INK)
    draw = ImageDraw.Draw(icon)
    k = size / 64  # the favicon's book and sound waves, drawn at this size
    draw.polygon([(10 * k, 27 * k), (21 * k, 25 * k), (32 * k, 29 * k), (43 * k, 25 * k), (54 * k, 27 * k),
                  (54 * k, 52 * k), (43 * k, 50 * k), (32 * k, 54 * k), (21 * k, 50 * k), (10 * k, 52 * k)], fill=PAPER)
    draw.line([(32 * k, 29 * k), (32 * k, 54 * k)], fill=INK, width=max(1, round(2.5 * k)))
    for radius, top in ((9, 13), (14, 7)):
        draw.arc([(32 - radius) * k, top * k, (32 + radius) * k, (top + 2 * radius) * k], 200, 340, fill=PAPER,
                 width=max(1, round(3.5 * k)))
    return icon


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
