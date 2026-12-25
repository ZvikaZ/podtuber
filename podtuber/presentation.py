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


# each rav's series are volumes in a cloth of his own (on the page, and in podcast apps); a new rav's is by his name
CLOTHS = ['#1f4e5f', '#5e3342', '#2f5746', '#4a4468', '#6b4a1e', '#3b4b5c', '#5a5130', '#6a3b2c', '#28506b', '#46552f',
          '#59405e', '#22574f']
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
    font = ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.BASIC)
    try:
        font.set_variation_by_name('Bold')
    except Exception:
        pass
    return font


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


def make_artwork(path, name, rav, source, portrait=None):
    """
    A series' cover, a square: a volume in its rav's cloth, its spine at the right (as Hebrew books'), with the series'
    name, as large as fits in up to four lines, its year, and at the foot the rav's name, and his portrait if there's one
    """
    from PIL import Image, ImageDraw
    size, spine, margin = ART_SIZE, 80, 76
    color = rav_color(rav)
    image = Image.new('RGB', (size, size), color)
    draw = ImageDraw.Draw(image)
    draw.rectangle((size - spine, 0, size, size), fill=_shade(color, 0.72))
    right, foot = size - spine - 64, size - margin
    name = typeset(name)
    title, year = (name.rsplit(' · ', 1) + [''])[:2] if ' · ' in name else (name, '')
    for font_size in (168, 148, 130, 112, 96, 84, 72, 62):
        font = _font('FrankRuhlLibre.ttf', font_size)
        lines = _wrap(draw, title, font, right - margin)
        fits = all(draw.textlength(_visual(line), font=font) <= right - margin for line in lines)
        if fits and len(lines) <= 4 and len(lines) * font_size * 1.12 <= 490:
            break
    y = margin
    for line in lines:
        draw.text((right, y), _visual(line), font=font, fill='#ffffff', anchor='rt')
        y += font_size * 1.12
    if year:
        draw.text((right, y + 26), _visual(year), font=_font('FrankRuhlLibre.ttf', 72), fill='#e4e8e7', anchor='rt')
    left = margin
    if portrait and Path(portrait).is_file():
        face = Image.open(portrait).convert('RGB')
        x, top, side = (round(part * face.width) for part in portrait_square(portrait))
        side = min(side, face.width - x, face.height - top)
        face = face.crop((x, top, x + side, top + side)).resize((230, 230), Image.LANCZOS)
        image.paste(face, (left, foot - 230))
        left += 230 + 40
    for font_size in (76, 68, 60, 52):
        font = _font('FrankRuhlLibre.ttf', font_size)
        lines = _wrap(draw, rav, font, right - left)
        if len(lines) == 1:
            break
    for number, line in enumerate(reversed(lines)):
        draw.text((right, foot - number * font_size * 1.15), _visual(line), font=font, fill='#ffffff', anchor='rs')
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, quality=86, optimize=True)


def make_avatar(path, rav, size=256):
    """a rav without a portrait, as the index page shows him: his surname's first letter, on his color"""
    from PIL import Image, ImageDraw
    image = Image.new('RGB', (size, size), rav_color(rav))
    ImageDraw.Draw(image).text((size / 2, size / 2), rav.split()[-1][0], font=_font('Heebo.ttf', size // 2),
                               fill='#ffffff', anchor='mm')
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)


def make_site_images(directory, title, tagline, podcasts, ravs):
    """the site's icons (for adding it to a phone's home screen) and its link preview image (for WhatsApp and the like)"""
    from PIL import Image, ImageDraw
    cloth, paper = '#0f5450', '#eef1f0'
    for size in (180, 192, 512, 1024):  # 1024: the iPhone app's (ios/build.sh takes it from the site)
        icon = Image.new('RGB', (size, size), cloth)
        draw = ImageDraw.Draw(icon)
        k = size / 64  # the favicon's book and sound waves, drawn at this size
        draw.polygon([(10 * k, 27 * k), (21 * k, 25 * k), (32 * k, 29 * k), (43 * k, 25 * k), (54 * k, 27 * k),
                      (54 * k, 52 * k), (43 * k, 50 * k), (32 * k, 54 * k), (21 * k, 50 * k), (10 * k, 52 * k)], fill=paper)
        draw.line([(32 * k, 29 * k), (32 * k, 54 * k)], fill=cloth, width=max(1, round(2.5 * k)))
        for radius, top in ((9, 13), (14, 7)):
            draw.arc([(32 - radius) * k, top * k, (32 + radius) * k, (top + 2 * radius) * k], 200, 340, fill=paper,
                     width=max(1, round(3.5 * k)))
        icon.save(directory / f'icon-{size}.png', optimize=True)
    image = Image.new('RGB', (1200, 630), cloth)
    draw = ImageDraw.Draw(image)
    draw.text((600, 200), _visual(title), font=_font('FrankRuhlLibre.ttf', 120), fill=paper, anchor='mm')
    for number, line in enumerate(_wrap(draw, tagline, _font('Heebo.ttf', 44), 1000)):
        draw.text((600, 330 + number * 62), _visual(line), font=_font('Heebo.ttf', 44), fill='#d5e2df', anchor='mm')
    draw.text((600, 530), _visual(f'{podcasts} סדרות · {ravs} רבנים'), font=_font('Heebo.ttf', 40), fill=paper,
              anchor='mm')
    image.save(directory / 'og.png', optimize=True)
