import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from podtuber.index_page import PAGE, PRIVACY, TEXTS, about, new_lessons, photo_credits, rav_cards, \
    rav_summary, script_json, search_entry, split_year, write_index


class RabbiSummaryTest(unittest.TestCase):
    def test_counts_series_and_lessons(self):
        podcasts = [
            {'rav': 'הרב א', 'rav_image': 'https://example.com/a.jpg',
             'podcast': SimpleNamespace(episodes=[1, 2])},
            {'rav': 'הרב א', 'rav_image': 'https://example.com/a.jpg',
             'podcast': SimpleNamespace(episodes=[3])},
            {'rav': 'הרב ב', 'podcast': SimpleNamespace(episodes=[1, 2, 3, 4])},
        ]

        summary = rav_summary(podcasts, 'https://example.com/')

        self.assertEqual([('הרב א', 2, 3, 'a.jpg'), ('הרב ב', 1, 4, None)], summary)

    def test_cards_expose_sort_values(self):
        cards = rav_cards([('הרב א', 2, 3, 'a.jpg')], TEXTS['he'])

        self.assertIn('data-name="הרב א"', cards)
        self.assertIn('data-series="2"', cards)
        self.assertIn('data-lessons="3"', cards)
        self.assertIn('2 סדרות, 3 שיעורים', cards)
        self.assertIn('סדרה אחת', rav_cards([('הרב א', 1, 3, None)], TEXTS['he']))


class PhotoCreditTest(unittest.TestCase):
    def test_a_photo_whose_license_asks_for_credit_is_credited_once(self):
        credit = {'rav': 'הרב אלישע וישליצקי', 'image_credit': 'צביקרי, CC BY-SA 4.0',
                  'image_credit_url': 'https://commons.wikimedia.org/wiki/File:HARAV_ELISHA.jpg'}
        podcasts = [credit, dict(credit), {'rav': 'הרב א'}]  # two series of his, and a rav of no credit
        self.assertEqual(['תמונת הרב אלישע וישליצקי: <a href="https://commons.wikimedia.org/wiki/File:HARAV_ELISHA.jpg">'
                          'צביקרי, CC BY-SA 4.0</a>.'], photo_credits(podcasts, TEXTS['he']))


class PrivacyPolicyTest(unittest.TestCase):
    def test_the_footer_links_to_the_privacy_policy_which_is_published(self):
        # Google Play asks the app (which shows the site) to link to it
        footer = TEXTS['he']['footer'].format(sources='', issues='', privacy=PRIVACY)
        self.assertIn(f'<a href="{PRIVACY}">', footer)
        self.assertTrue((Path(__file__).parent.parent / 'static' / PRIVACY).is_file())


class LessonOriginTest(unittest.TestCase):
    def test_a_lessons_line_names_its_rav_and_series(self):
        self.assertEqual('הרב א, הלכות שבת', about('הלכות שבת', 'הרב א'))
        self.assertEqual('הלכות שבת', about('הלכות שבת', ''))

    def test_the_newest_lessons_name_their_rav_and_series(self):
        episode = SimpleNamespace(publication_date=datetime(2026, 10, 1, tzinfo=timezone.utc), original_title='שיעור',
                                  title='', media=SimpleNamespace(url='https://x/1.mp3', duration=None))
        line, = new_lessons([(episode, 7, 'f', about('הלכות שבת', 'הרב א'))], TEXTS['he'])
        self.assertEqual(['f/7', 'שיעור', 'הרב א, הלכות שבת'], line[:3])
        self.assertEqual('https://x/1.mp3', line[-1])


class WrittenPageTest(unittest.TestCase):
    def write(self, **series):
        media = SimpleNamespace(url='https://x/1.mp3', duration=timedelta(minutes=40))
        episode = SimpleNamespace(publication_date=datetime(2020, 1, 1, tzinfo=timezone.utc), original_title='א',
                                  title='1. א', original_summary='', media=media)
        entry = {'podcast': SimpleNamespace(episodes=[episode], image='', feed_url='https://example.com/f.rss', years='',
                                            missing=2), 'name': 'תשעה באב', 'feed_id': 'f', 'source': 'בני דוד',
                 'rav': 'הרב א', **series}
        with tempfile.TemporaryDirectory() as directory:
            write_index([entry], Path(directory) / 'index.html', 'שיעורים לדרך', base_url='https://example.com/')
            page = (Path(directory) / 'index.html').read_text(encoding='utf8')
            manifest = json.loads((Path(directory) / 'manifest.webmanifest').read_text(encoding='utf8'))
        return page, manifest

    def series(self, page):
        line = page[page.index('const SERIES = ') + len('const SERIES = '):]
        return json.loads(line[:line.index(';\nconst NEWEST')])

    def test_the_site_is_named_by_its_own_name(self):
        # it was named by its last series, when the series' names were split
        page, manifest = self.write()
        self.assertIn('<title>שיעורים לדרך</title>', page)
        self.assertIn('<h1 tabindex="-1">שיעורים לדרך</h1>', page)
        self.assertEqual('שיעורים לדרך', manifest['name'])

    def test_nothing_of_the_template_is_left(self):
        page, _ = self.write()
        self.assertNotRegex(page, r'%[A-Z_]{3,}%')

    def test_the_app_is_installed_from_google_play_and_the_sites_old_app_is_sent_there(self):
        page, _ = self.write()
        play = 'https://play.google.com/store/apps/details?id=io.github.zvikaz.shiurim'
        self.assertIn(f'<a class="btn filled" href="{play}">התקנה מ־Google Play</a>', page)
        self.assertIn(f'<a class="btn text" href="{play}">להתקנה מ־Google Play</a>', page)  # the home page's line
        self.assertNotIn('shiurim.apk', page)
        self.assertIn(f'<div class="moved" id="moved" hidden><p>האפליקציה עברה ל־Google Play', page)
        self.assertIn(f'href="{play}">מעבר ל־Google Play</a>', page)

    def test_a_series_has_all_thats_shown_of_it(self):
        series, = self.series(self.write(name='אורות · תשס"ה')[0])
        self.assertEqual(('אורות', 'תשס"ה', 'שיעור אחד', '40 דקות', 'חסרים 2 שיעורים'),
                         tuple(series[key] for key in ('title', 'year', 'count', 'length', 'missing')))
        self.assertEqual('pcast://example.com/f.rss', series['open'])

    def test_a_name_cant_end_the_pages_script(self):
        self.assertEqual({'a': '</script>'}, json.loads(script_json({'a': '</script>'})))
        self.assertNotIn('</script', script_json({'a': '</script>'}))

    def test_only_a_year_is_split_from_a_name(self):
        self.assertEqual(('אגדות', 'תשס"ה'), split_year('אגדות · תשס"ה'))
        self.assertEqual(('אגדות · חלק ב', ''), split_year('אגדות · חלק ב'))

    def test_every_portrait_framed_is_there_and_its_frame_is_in_it(self):
        from PIL import Image
        from podtuber.presentation import PORTRAITS
        for name, (x, y, side) in PORTRAITS.items():
            with Image.open(Path(__file__).parent.parent / 'static' / name) as image:
                self.assertLessEqual(x + side, 1.001, name)
                self.assertLessEqual((y + side) * image.width, image.height + 1, name)


class LessonDescriptionTest(unittest.TestCase):
    def episode(self, summary):
        return SimpleNamespace(publication_date=datetime(2026, 10, 1, tzinfo=timezone.utc), original_title='שו"ת',
                               title='', original_summary=summary, media=None)

    def test_all_of_a_description_is_searched(self):
        # a Kalner lesson's keywords, "תנועת נעם" last in them, past what the search index used to keep
        keywords = 'טז חשוון התשפז ' + 'תפילה על חברו והיענות, ' * 12 + 'תנועת נעם והבחירות'
        self.assertIn('תנועת נעם', search_entry(0, self.episode(keywords), 1, TEXTS['he'])[2])

    def test_a_lesson_whose_date_is_only_of_its_upload_shows_none(self):
        # Nach Yomi's lessons: the files were uploaded all at once, years after they were taught
        undated = self.episode('')
        undated.undated = True
        self.assertEqual('', search_entry(0, undated, 1, TEXTS['he'])[3])
        self.assertNotEqual('', search_entry(0, self.episode(''), 1, TEXTS['he'])[3])

    def test_addresses_in_a_description_arent_searched(self):
        summary = ("💻 לצפייה ביוטיוב: https://youtu.be/UgrL1phe9tE ראש מילין, אות ט': https://he.wikisource.org/wiki/x "
                   'לפניות: shiuryomi@beityehouda.co.il')
        self.assertEqual("💻 לצפייה ביוטיוב: ראש מילין, אות ט': לפניות:",
                         search_entry(0, self.episode(summary), 1, TEXTS['he'])[2])

    def test_long_addresses_in_a_description_wrap(self):
        # on a phone, a description's long addresses widened the page past the screen
        rule = PAGE[PAGE.index('\n.description {'):PAGE.index('}', PAGE.index('\n.description {'))]
        self.assertIn('overflow-wrap: anywhere', rule)
        self.assertIn('width: 100%', rule)


if __name__ == '__main__':
    unittest.main()
