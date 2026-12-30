"""
The index page: what the site is and how to listen, the rabbis, each one's series grouped, a series' lessons, and a
search of all series and lessons. A static page; the lessons of a series, and the search index, load when needed.
"""
import collections
import hashlib
import html
import json
import re
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlparse

from pyluach.dates import HebrewDate

from podtuber import presentation

LESSONS_PREFIX = 'lessons'  # the search index, lessons.<version>.json, versioned so browsers may keep it
EPISODES_DIR = 'lessons'  # a file per podcast, of its episodes, for listing them on the page
CATALOG_FILENAME = 'catalog.json'  # the app's (android/), see write_catalog
CATALOG_VERSION = 1  # raised when the catalog changes in a way an installed app can't read
NEWEST_IN_CATALOG = 50
APK = 'shiurim.apk'  # the app (android/), as built, published from static_dir
PLAY_STORE = 'https://play.google.com/store/apps/details?id='
PLAY_APP = PLAY_STORE + 'io.github.zvikaz.shiurim'  # the app on Google Play, where it's installed from
POCKET_CASTS = PLAY_STORE + 'au.com.shiftyjelly.pocketcasts'
ISSUES_URL = 'https://github.com/ZvikaZ/podtuber/issues'
PRIVACY = 'privacy.html'  # the privacy policy (static/), which Google Play asks the app to link to
NEW_LESSONS = 12  # how many of the newest lessons the home screen shows
ONGOING = timedelta(days=90)  # a series with a lesson this recent is still being added to
# an open book, with sound waves over it, in the page's colors
FAVICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#2f4a66"/><path d="M10 27c8-4 16-3 22 2 6-5 14-6 22-2v25c-8-4-16-3-22 2-6-5-14-6-22-2z" fill="#eef1f5"/><path d="M32 29v25" stroke="#2f4a66" stroke-width="2.5"/><path d="M23 17q9-8 18 0M18 12q14-12 28 0" fill="none" stroke="#eef1f5" stroke-width="3.5" stroke-linecap="round"/></svg>'
# holidays in the order of the year (from Elul), for listing a rav's holiday podcasts
HOLIDAYS = ['אלול', 'ראש השנה', 'יום כיפור', 'סוכות', 'חנוכה', 'עשרה בטבת', 'ט"ו בשבט', 'שובבים', 'פורים', 'פסח',
            'ספירת העומר', 'יום השואה', 'יום הזיכרון', 'יום העצמאות', 'ל"ג בעומר', 'יום ירושלים', 'שבועות', 'תשעה באב']
GENERAL = re.compile(r'^(כללי|שיעורים נוספים|ימי עיון|חגים|שו"ת|שאלות ותשובות)(?![א-ת])')

TEXTS = {
    'he': {
        'dir': 'rtl',
        'date': lambda date: HebrewDate.from_pydate(date).hebrew_date_string(),  # 'ל׳ שבט תשפ״ג'
        'tagline': 'שיעורי תורה להאזנה, בבית ובדרך.',
        'summary': '{count} סדרות של {ravs} רבנים. עודכן {updated}.',
        'stale': 'שיעורי {sites} מעודכנים עד {date}.',
        'howto': 'איך מאזינים?',
        'howto_body': (
            '<h3>כאן</h3><p>נוגעים בשיעור, והוא מתנגן. שיתוף ופעולות נוספות נמצאים בכפתור שלוש הנקודות שלצידו.</p>'
            # how to install the app, and let Android Auto show it (one that isn't from Google Play); in the app (where
            # this page is its screen), without the download
            '<div class="android"><h3>באנדרואיד וברכב</h3>'
            '<p>האפליקציה שומרת היכן עצרתם ומה כבר שמעתם, ופועלת גם ברכב, ב־Android Auto.</p>'
            '<div class="download"><a class="btn filled" href="{play}">התקנה מ־Google Play</a></div>'
            '<details><summary>הפעלה ברכב</summary><ol>'
            '<li class="sideload">פותחים את ההגדרות של Android Auto (בהגדרות הטלפון, חיפוש: Android Auto), גוללים לסוף, '
            'ולוחצים 10 פעמים על <b>גרסה</b>, עד שמופיעה הודעה על מצב מפתחים.</li>'
            '<li class="sideload">באותו מסך: בתפריט <b>⋮</b> למעלה, <b>הגדרות מפתחים</b>, ומסמנים <b>מקורות לא ידועים</b>.</li>'
            '<li>ברכב, האפליקציה <b>שיעורים לדרך</b> מופיעה עם שאר האפליקציות. לא מופיעה? בהגדרות Android Auto, '
            '<b>התאמה אישית של מרכז האפליקציות</b>, ומסמנים אותה.</li></ol></details></div>'
            '<h3>באפליקציית פודקאסטים</h3>'
            '<p>בעמוד של כל סדרה: <b>הוספה לאפליקציית פודקאסטים</b>, ושיעורים חדשים יגיעו אליה מעצמם. אנחנו ממליצים על '
            '<a href="{pocketcasts}">Pocket Casts</a>. האפליקציה לא נפתחה? בכפתור שלוש הנקודות: <b>העתקת כתובת '
            'הפודקאסט</b>, ובאפליקציה: הוספה לפי כתובת.</p>'),
        'promo': 'באנדרואיד, האפליקציה שלנו זוכרת היכן עצרתם, ופועלת גם ברכב.',
        'promo_open': 'להתקנה מ־Google Play',
        # in the app installed from the site's file (before Google Play), which can't be updated over: Play offers
        # only to uninstall it, and then to install
        'moved': ('האפליקציה עברה ל־Google Play, ושם היא מתעדכנת. הגרסה הזו לא תקבל עוד עדכונים. בחנות לוחצים '
                  '"הסרה" ואחר כך "התקנה". רשימת השיעורים ששמעתם לא תעבור לאפליקציה החדשה.'),
        'moved_open': 'מעבר ל־Google Play',
        'back': 'חזרה', 'clear': 'ניקוי החיפוש', 'close': 'סגירה', 'to_top': 'לראש העמוד', 'show_all': 'הצגת הכול',
        'results': 'תוצאות החיפוש',
        'ravs_title': 'הרבנים',
        'rav_sort': 'מיון:',
        'rav_sort_name': 'לפי שם משפחה',
        'rav_sort_series': 'לפי מספר סדרות',
        'rav_sort_lessons': 'לפי מספר שיעורים',
        'series_count': lambda count: 'סדרה אחת' if count == 1 else f'{count:,} סדרות',
        'new_title': 'שיעורים חדשים',
        'continue_title': 'המשך האזנה',
        'filter_rav': 'חיפוש אצל {rav}',
        'all_ravs': 'כל הרבנים',
        'rav_filter_label': 'חיפוש אצל רב',
        'filter': 'חיפוש שיעור או סדרה',
        'filter_label': 'חיפוש סדרות ושיעורים',
        'whole_words': 'מילים שלמות',
        'skip': 'דילוג לרשימה',
        'sort': 'מיון:',
        'sort_name': 'לפי שם',
        'sort_updated': 'לפי עדכון',
        'sort_size': 'לפי מספר שיעורים',
        'groups': {'course': 'סדרות', 'holiday': 'חגים ומועדים', 'general': 'שיעורים כלליים'},
        'lessons_count': lambda count: 'שיעור אחד' if count == 1 else f'{count:,} שיעורים',
        'hours': '{count} שעות',
        'minutes_total': '{count} דקות',
        'missing': lambda count: 'חסר שיעור' if count == 1 else f'חסרים {count} שיעורים',
        'source': {'אתר הרב': 'האתר של הרב', 'פודקאסט': 'פודקאסט רשמי'},
        'footer': ('אתר ואפליקציה לא רשמיים, שפותחו ומתוחזקים על־ידי צביקה הרמתי. '
                   'השיעורים מגיעים מ{sources}, וכל הזכויות שמורות לבעלי התוכן. '
                   'הצעות ודיווח על בעיות: <a href="{issues}">כאן</a>. '
                   '<a href="{privacy}">מדיניות פרטיות</a>.'),
        'photo_credit': 'תמונת {rav}: <a href="{url}">{credit}</a>.',
        'script': {
            'listen': 'האזנה',
            'heard': 'נשמע',
            'started': 'באמצע',
            'remaining': 'נותרו {count} דק׳',
            'in_car': 'ברכב',
            'playing': 'מתנגן עכשיו',
            'paused': 'מושהה',
            'go_on': 'המשך · שיעור {number}',
            'begin': 'התחלה · שיעור {number}',
            'mark_heard': 'סימון כנשמע',
            'mark_unheard': 'סימון כלא נשמע',
            'mark_series_heard': 'סימון הכול כנשמע',
            'mark_series_unheard': 'סימון הכול כלא נשמע',
            'series_heard': 'כל שיעורי הסדרה סומנו כנשמעו',
            'series_unheard': 'כל שיעורי הסדרה סומנו כלא נשמעו',
            'undo': 'ביטול',
            'remove_continue': 'הסרה מהרשימה',
            'share': 'שיתוף',
            'to_series': 'מעבר לסדרה',
            'open': 'הוספה לאפליקציית פודקאסטים',
            'copy': 'העתקת כתובת הפודקאסט',
            'more_actions': 'פעולות נוספות',
            'minutes': "{count} דק׳",
            'no_audio': 'ההקלטה חסרה',
            'ongoing': 'מתווספים שיעורים',
            'missing_title': 'אין להם הקלטה באתר המקור',
            'from': 'מתוך {origin}',
            'lessons': 'שיעורים',
            'from_first': 'מהראשון לאחרון',
            'from_last': 'מהאחרון לראשון',
            'found_series': 'סדרות',
            'all_series': 'כל הסדרות שנמצאו ({count})',
            'found': 'נמצאו {series} סדרות, {lessons} שיעורים',
            'more': 'ועוד {count} שיעורים. חיפוש מדויק יותר יצמצם אותם.',
            'nothing': 'לא נמצא דבר עבור ״{query}״',
            'nothing_try': 'נסו מילה אחרת.',
            'nothing_whole': 'נסו מילה אחרת, או בטלו את הסימון ״מילים שלמות״.',
            'nothing_rav': 'אפשר גם לחפש אצל כל הרבנים.',
            'clear': 'ניקוי החיפוש',
            'loading': 'טוען שיעורים…',
            'load_failed': 'לא הצלחנו לטעון את השיעורים. בדקו את החיבור לאינטרנט.',
            'retry': 'ניסיון נוסף',
            'copied': 'הכתובת הועתקה',
            'link_copied': 'הקישור הועתק',
            'no_app': 'לא נפתחה אפליקציה? אפשר להעתיק את כתובת הפודקאסט ולהוסיף אותה באפליקציה.',
            'paste_feed': 'כתובת הסדרה הועתקה: הדביקו אותה (⌘V) בחלון שנפתח באפליקציית הפודקאסטים, ואשרו.',
            'share_text': '"{name}" – {rav}, {count} שיעורים. להאזנה ולהוספה לאפליקציה:',
        },
    },
}
TEXTS['en'] = TEXTS['he']  # the page is Hebrew only (the sites are)

# the page: its HTML, its style, and its script (a plain file, not a template: the page's texts reach it as TEXTS)
FILES = Path(__file__).parent / 'page'
SCRIPT = (FILES / 'script.js').read_text(encoding='utf8')
PAGE = (FILES / 'page.html').read_text(encoding='utf8').replace('%STYLE%', (FILES / 'style.css').read_text(encoding='utf8'))


def write_index(podcasts, path, title, lang='he', base_url='', stale=None):
    """
    A page listing the podcasts, for subscribing to them from a phone, and searching them and their episodes. Each
    podcast is a dict of its podgen 'podcast' (with the 'missing', 'course' and 'years' create_rss sets), and its
    'name', 'feed_id', 'source', 'rav' and 'rav_image' (the image config.toml gives his podcasts, if any), and
    'image_credit' and 'image_credit_url', if its license asks for credit.
    """
    texts = TEXTS.get(lang.split('-')[0], TEXTS['he'])
    base_url = base_url.rstrip('/') + '/'
    now = datetime.now(timezone.utc)
    listed, series, lessons, newest, catalog = [], [], [], [], []
    for entry in sorted(podcasts, key=lambda entry: (entry['name'], entry['source'])):
        podcast, name, source, feed_id, rav = (entry[key] for key in ('podcast', 'name', 'source', 'feed_id', 'rav'))
        episodes = sorted(podcast.episodes, key=lambda episode: episode.publication_date)
        latest = episodes[-1].publication_date
        seconds = sum(episode.media.duration.total_seconds() for episode in episodes
                      if episode.media and episode.media.duration)
        plain_name, year = split_year(name)
        years = getattr(podcast, 'years', '')
        length = '' if not seconds else texts['hours'].format(count=round(seconds / 3600)) if seconds >= 5400 \
            else texts['minutes_total'].format(count=round(seconds / 60))
        missing = getattr(podcast, 'missing', 0)
        group, order = group_of(name)
        order = entry.get('order') or order  # a series' own place, as a book's in the Bible
        origin = texts['source'].get(source, source)  # the site its lessons are from, as the page names it
        listed.append({
            'id': feed_id, 'name': name, 'title': plain_name, 'year': year, 'rav': rav, 'group': group, 'order': order,
            'updated': latest.isoformat(), 'size': len(episodes), 'count': texts['lessons_count'](len(episodes)),
            'years': years, 'length': length, 'ongoing': now - latest < ONGOING, 'missing': texts['missing'](missing) if missing else '',
            'origin': origin, 'search': f'{name} {rav} {source}', 'url': podcast.feed_url,
            'open': podcast_app_url(podcast.feed_url)})
        series.append([feed_id, name, rav, origin])
        catalog.append({'id': feed_id, 'name': name, 'rav': rav, 'group': group, 'order': order,
                        'lessons': len(episodes), 'updated': latest.isoformat(), 'years': getattr(podcast, 'years', ''),
                        'course': bool(getattr(podcast, 'course', False)), 'source': source, 'origin': origin,
                        'feed': podcast.feed_url,
                        'art': (podcast.image or '').removeprefix(base_url)})
        lessons += [search_entry(len(series) - 1, episode, position, texts)
                    for position, episode in enumerate(episodes, 1)]
        newest += [(episode, position, feed_id, about(name, rav))
                   for position, episode in enumerate(episodes, 1) if not getattr(episode, 'undated', False)][-3:]
        write_episodes(path.parent / EPISODES_DIR / f'{feed_id}.json', episodes, texts)

    index = json.dumps({'series': series, 'lessons': lessons}, ensure_ascii=False, separators=(',', ':'))
    lessons_file = f'{LESSONS_PREFIX}.{hashlib.sha1(index.encode()).hexdigest()[:10]}.json'
    for old in path.parent.glob(f'{LESSONS_PREFIX}*.json'):
        old.unlink()
    (path.parent / lessons_file).write_text(index, encoding='utf8')

    ravs = rav_summary(podcasts, base_url)
    write_catalog(path.parent / CATALOG_FILENAME, now, ravs, catalog, newest, texts, lessons_file)
    sources = sorted({entry['source'] for entry in podcasts if entry['source']})
    script_texts = {**texts['script'], 'groups': texts['groups'], 'site': title, 'filter': texts['filter'],
                    'filter_rav': texts['filter_rav']}
    replacements = {
        'LANG': escape(lang), 'DIR': texts['dir'], 'TITLE': escape(title), 'BASE': escape(base_url),
        'FAVICON': FAVICON.replace('#', '%23').replace('"', "'"),
        'HOWTO_BODY': texts['howto_body'].format(pocketcasts=POCKET_CASTS, play=PLAY_APP), 'PLAY': PLAY_APP,
        **{key.upper(): escape(texts[key]) for key in (
            'tagline', 'skip', 'howto', 'promo', 'promo_open', 'moved', 'moved_open','back', 'clear', 'close', 'to_top', 'show_all', 'results', 'filter',
            'filter_label', 'whole_words', 'continue_title', 'ravs_title', 'all_ravs', 'rav_filter_label', 'rav_sort',
            'rav_sort_name', 'rav_sort_series', 'rav_sort_lessons', 'new_title', 'sort', 'sort_name', 'sort_updated',
            'sort_size')},
        'RAV_CARDS': rav_cards(ravs, texts), 'RAV_OPTIONS': rav_options(ravs),
        'FOOTER': '<p>' + texts['summary'].format(count=len(listed), ravs=len(ravs), updated=texts['date'](now.date()))
                  + stale_note(stale, texts) + '</p><p>'
                  + ' '.join([texts['footer'].format(sources=presentation.typeset(', '.join(sources)), issues=ISSUES_URL, privacy=PRIVACY),
                              *photo_credits(podcasts, texts)]) + '</p>',
        'TEXTS': script_json(script_texts), 'LESSONS_URL': json.dumps(lessons_file),
        'SERIES': script_json(listed), 'NEWEST': script_json(new_lessons(newest, texts)),
        'SCRIPT': SCRIPT,
    }
    page = PAGE
    for key, value in replacements.items():
        page = page.replace(f'%{key}%', value)
    path.write_text(page, encoding='utf8')
    presentation.make_site_images(path.parent, title, texts['tagline'], len(listed), len(ravs))
    (path.parent / 'manifest.webmanifest').write_text(json.dumps({
        'name': title, 'short_name': title, 'lang': lang, 'dir': texts['dir'], 'start_url': '.', 'display': 'standalone',
        'background_color': '#eef1f5', 'theme_color': '#eef1f5',
        'icons': [{'src': f'icon-{size}.png', 'sizes': f'{size}x{size}', 'type': 'image/png'} for size in (192, 512)],
    }, ensure_ascii=False), encoding='utf8')


def write_catalog(path, now, ravs, series, newest, texts, search):
    """
    What the app (android/) browses, at a name that doesn't change: the ravs (by number of series), their series, and
    the newest lessons; a series' lessons are in its own file (lessons/<id>.json), as the page's are, and every lesson
    is in the page's search index (search). Paths of images are relative to the site.
    """
    images, faces = {}, {}
    for rav, series_count, lessons_count, portrait in ravs:  # without a portrait, the page shows a letter
        images[rav] = portrait or f'{presentation.ART_DIR}/rav-{hashlib.sha1(rav.encode()).hexdigest()[:8]}.png'
        if not portrait:
            presentation.make_avatar(path.parent / images[rav], rav)
        # his small image, for the app's mini player
        faces[rav] = f'{presentation.ART_DIR}/face-{hashlib.sha1(rav.encode()).hexdigest()[:8]}.jpg'
        presentation.make_face(path.parent / faces[rav], rav, path.parent / portrait if portrait else None)
    path.write_text(json.dumps({
        'version': CATALOG_VERSION,
        'updated': now.isoformat(timespec='seconds'),
        'groups': texts['groups'],
        'search': search,  # the page's search index, of every lesson
        'ravs': [{'name': rav, 'series': series_count, 'lessons': lessons_count, 'image': images[rav],
                  'face': faces[rav]}
                 for rav, series_count, lessons_count, portrait in ravs],
        'series': series,
        'newest': [{'series': feed_id, 'position': position, 'title': episode.original_title or episode.title or '',
                    'date': episode.publication_date.isoformat(), 'minutes': minutes(episode),
                    'url': audio_url(episode)}
                   for episode, position, feed_id, _ in sorted(newest, key=lambda item: item[0].publication_date,
                                                                       reverse=True)[:NEWEST_IN_CATALOG]],
    }, ensure_ascii=False, separators=(',', ':')), encoding='utf8')


def group_of(name):
    """a podcast's group on its rav's page ('course', 'holiday' or 'general'), and its order among holidays"""
    plain = name.split(' · ')[0]
    if plain in HOLIDAYS:
        return 'holiday', HOLIDAYS.index(plain)
    return ('general' if GENERAL.match(plain) else 'course'), 0


def rav_summary(podcasts, base_url):
    """each rav, with his podcast and lesson counts and portrait (only one of this site's own: the others are logos)"""
    counts = collections.Counter(entry['rav'] for entry in podcasts)
    lessons = collections.Counter()
    portraits = {}
    for entry in podcasts:
        lessons[entry['rav']] += len(entry['podcast'].episodes)
        image = entry.get('rav_image') or ''
        if image.startswith(base_url) and not image.endswith('bneidavid.png'):
            portraits.setdefault(entry['rav'], image.removeprefix(base_url))
    return [(rav, count, lessons[rav], portraits.get(rav)) for rav, count in counts.most_common()]


def script_json(value):
    """as JSON for the page's script (in which '</script>' would end it)"""
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')


def split_year(name):
    """a series' name, and the year it was taught in, if it's named by it: 'אגדות · תשס"ה' -> ('אגדות', 'תשס"ה')"""
    title, separator, year = name.rpartition(' · ')
    return (title, year) if separator and presentation.YEAR.fullmatch(year) else (name, '')


def portrait_image(path, name):
    """a rav's portrait, framed: enlarged and moved so that only its square (presentation.PORTRAITS) is seen"""
    x, y, side = presentation.portrait_square(name)
    return (f'<img src="{escape(path)}" alt="" loading="lazy" style="width:{100 / side:.1f}%;'
            f'left:{-100 * x / side:.1f}%;top:{-100 * y / side:.1f}%">')


def rav_cards(ravs, texts):
    cards = []
    for rav, series_count, lessons_count, portrait in ravs:
        cloth = presentation.rav_color(rav)
        picture = portrait_image(portrait, portrait) if portrait else \
            f'<span class="surname">{escape(rav.split()[-1])}</span>'
        series, lessons = texts['series_count'](series_count), texts['lessons_count'](lessons_count)
        cards.append(f'<li data-name="{escape(rav)}" data-key="rav {escape(rav)}" data-series="{series_count}" '
                     f'data-lessons="{lessons_count}" data-cloth="{cloth}" data-counts="{series}, {lessons}">'
                     f'<button type="button" style="--cloth:{cloth}"><span class="portrait">{picture}</span>'
                     f'<span class="who">{escape(rav)}</span><span class="count"><span data-count="series">{series}</span>'
                     f'<span data-count="lessons">{lessons}</span></span></button></li>')
    return ''.join(cards)


def rav_options(ravs):
    """the search's choice of rav: each rav, by surname"""
    names = sorted((rav for rav, *_ in ravs), key=lambda name: (name.split()[-1], name))
    return ''.join(f'<option value="{escape(name)}">{escape(name)}</option>' for name in names)


def photo_credits(podcasts, texts):
    """the credits the ravs' photos' licenses ask for (each rav's once), for the footer"""
    credits = {(entry['rav'], entry['image_credit'], entry.get('image_credit_url') or '')
               for entry in podcasts if entry.get('image_credit')}
    return [texts['photo_credit'].format(rav=escape(rav), credit=escape(credit), url=escape(url))
            for rav, credit, url in sorted(credits)]


def about(name, rav):
    """what a lesson's line says of where it's from: its rav and series"""
    return ', '.join(part for part in (rav, name) if part)


def new_lessons(newest, texts):
    """
    The home screen's newest lessons: ["<series id>/<number>", title, about it, date, minutes, audio url] each; newest is
    of (episode, its number, its series' feed id, about it)
    """
    return [[f'{feed_id}/{position}', episode.original_title or episode.title or '', series, lesson_date(episode, texts),
             minutes(episode), audio_url(episode)]
            for episode, position, feed_id, series in sorted(newest, key=lambda item: item[0].publication_date,
                                                             reverse=True)[:NEW_LESSONS]]


def stale_note(stale, texts):
    """a sentence, when some site's newest lessons couldn't be read"""
    if not stale:
        return ''
    names = {'meirtv.com': 'ערוץ מאיר', 'bneidavid.org': 'בני דוד', 'www.hakotel.org.il': 'ישיבת הכותל',
             'shaveihevron.org': 'שבי חברון'}
    dates = [re.search(r'of (\d{4}-\d{2}-\d{2})', reason) for reason in stale.values()]
    sites = ', '.join(names.get(urlparse(site).netloc, urlparse(site).netloc) for site in stale)
    date = min((datetime.fromisoformat(match.group(1)).date() for match in dates if match), default=None)
    return ' ' + texts['stale'].format(sites=sites, date=texts['date'](date)) if date else ''


def write_episodes(path, episodes, texts):
    """a podcast's episodes: [title, date, minutes, audio url, description] each"""
    path.parent.mkdir(parents=True, exist_ok=True)
    # (numbered by the page itself)
    path.write_text(json.dumps([[re.sub(r'^\d+\.\s+', '', episode.title or ''), lesson_date(episode, texts),
                                 minutes(episode), audio_url(episode), description(episode, texts)]
                                for episode in episodes], ensure_ascii=False, separators=(',', ':')),
                    encoding='utf8')


def lesson_date(episode, texts):
    """the lesson's date as shown, or none, when its date is only of its file's upload"""
    return '' if getattr(episode, 'undated', False) else texts['date'](episode.publication_date.date())


def audio_url(episode):
    return episode.media.url if episode.media else ''


ADDRESS = re.compile(r'\S*https?://\S+|\S+@\S+\.\S+')  # a web or email address, in a description


def description(episode, texts, limit=None):
    """the episode's own description as plain text, unless it's only its date, as many are"""
    summary = getattr(episode, 'original_summary', None)
    text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(summary or ''))).split())
    if text == texts['date'](episode.publication_date.date()):
        return ''
    return text[:limit] + '…' if limit and len(text) > limit else text


def minutes(episode):
    duration = episode.media.duration if episode.media else None
    return round(duration.total_seconds() / 60) if duration else None


def search_entry(series, episode, position, texts):
    """
    [series index, title, description (searched too), date, minutes, position in its series, audio url]. All of the
    description is searched (what a lesson is about may come last in it), but not its addresses, of no use to search
    """
    return [series, getattr(episode, 'original_title', None) or episode.title or '',
            ' '.join(ADDRESS.sub(' ', description(episode, texts)).split()),
            lesson_date(episode, texts), minutes(episode), position, audio_url(episode)]


def podcast_app_url(feed_url):
    """Pocket Casts (and some other apps) open feeds by the pcast:// scheme; the page makes it podcast:// on Apple's devices"""
    return 'pcast://' + feed_url.removeprefix(f'{urlparse(feed_url).scheme}://')
