import contextlib
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

from podtuber import cache as cache_module, main, wordpress
from podtuber.cache import Cache


def answer(data, status=200):
    response = MagicMock(status_code=status, headers={'X-WP-TotalPages': '1'})
    response.json.return_value = data
    if status != 200:
        response.raise_for_status.side_effect = OSError(f'HTTP Error {status}')
    return response


class LastAnswersTest(unittest.TestCase):
    """On December 2026 a refused run's few answers were kept as the site's last ones, and 450 series disappeared"""

    def setUp(self):
        self.cache = Cache()
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        for patched in (patch.object(wordpress, 'cache', self.cache), patch.object(wordpress, 'SITES', []),
                        patch.object(wordpress, 'SNAPSHOTS_DIR', Path(self.directory.name)),
                        patch.object(wordpress, 'snapshots_url', None), patch.object(wordpress.time, 'sleep')):
            patched.start()
            self.addCleanup(patched.stop)

    def site(self, *answers):
        site = wordpress.WordPressSite('https://site', snapshot='site.json.gz', media_host=('media', 'other'))
        site.session = MagicMock()
        site.session.get.side_effect = answers
        return site

    def test_a_part_of_the_answers_is_not_kept_as_the_last_ones(self):
        site = self.site(answer(['first']), *[answer(None, 429)] * 3)
        site.api('rav', {'slug': 'a'})
        with self.assertRaises(OSError):
            site.api('rav', {'slug': 'b'})
        site.remember_answers()
        self.assertEqual({}, self.cache.section('answers'))

    def test_a_busy_site_is_asked_again(self):
        site = self.site(answer(None, 429), answer(['found']))
        self.assertEqual((['found'], 1), site.api('rav', {'slug': 'a'}))
        site.remember_answers()
        self.assertIn('https://site', self.cache.section('answers'))

    def test_the_last_answers_become_a_snapshot_which_a_refused_run_with_none_uses(self):
        kept = {'saved': '2026-12-13T00:00:00+00:00', 'api': {'rav?slug=a': [['found'], 1]}}
        self.cache.section('answers')['https://site'] = kept
        self.cache.section('audio').update({'https://media/1.mp3': {'duration': 1}, 'https://other/2.mp3': {'duration': 2},
                                            'https://elsewhere/3.mp3': {'duration': 3},
                                            'https://media/broken.mp3': {'error': 'HTTP Error 500: '}})
        refused = self.site(*[answer(None, 429)] * 3)
        self.assertEqual((['found'], 1), refused.api('rav', {'slug': 'a'}))
        refused.save_snapshot()

        self.cache.data.clear()
        elsewhere = self.site(*[answer(None, 429)] * 3)
        self.assertEqual((['found'], 1), elsewhere.api('rav', {'slug': 'a'}))
        self.assertEqual({'https://media/1.mp3', 'https://other/2.mp3', 'https://media/broken.mp3'},
                         set(self.cache.section('audio')))

    def test_newer_answers_that_lack_some_do_not_hide_the_snapshot(self):
        self.cache.section('answers')['https://site'] = {'saved': '2026-12-13', 'api': {'rav?slug=a': [['old'], 1], 'rav?slug=b': [['b'], 1]}}
        self.site(*[answer(None, 429)] * 3).save_snapshot()
        self.cache.section('answers')['https://site'] = {'saved': '2026-12-15', 'api': {'rav?slug=a': [['new'], 1]}}
        site = self.site(*[answer(None, 429)] * 3)
        self.assertEqual(['new'], site.api('rav', {'slug': 'a'})[0])
        self.assertEqual(['b'], site.api('rav', {'slug': 'b'})[0])

    def test_lesson_pages_that_are_refused_have_their_audio_from_the_snapshot(self):
        # the api answered GitHub, and then the pages didn't: 1,268 of Rav Kelner's lessons were left out
        self.cache.section('answers')['https://site'] = {'saved': '2026-12-13', 'api': {}}
        self.cache.section('site:audio').update({'1': 'https://media/1.mp3', '2': 'https://media/2.mp3'})
        saver = self.site()
        saver.cache_sections.add('site:audio')
        saver.save_snapshot()

        self.cache.data.clear()
        site = self.site(answer(None, 429))  # asked once, and no more
        site.find_audio('site:audio', [{'id': n, 'link': f'https://site/{n}'} for n in (1, 2, 3)], str)
        self.assertEqual({'1': 'https://media/1.mp3', '2': 'https://media/2.mp3'}, self.cache.section('site:audio'))
        self.assertEqual(1, site.session.get.call_count)


class PublishedCacheTest(unittest.TestCase):
    def download(self, *results):
        with patch.object(cache_module.urllib.request, 'urlopen', side_effect=results), \
                patch.object(cache_module.time, 'sleep'):
            return Cache.download('https://site/cache.json')

    def error(self, code):
        return urllib.error.HTTPError('https://site/cache.json', code, 'error', {}, io.BytesIO())

    def test_a_run_does_not_go_on_without_the_published_cache(self):
        with self.assertRaises(RuntimeError):
            self.download(*[self.error(503)] * 4)

    def test_it_is_tried_again_and_a_first_run_has_none(self):
        self.assertEqual({'a': 1}, self.download(self.error(503), io.BytesIO(b'{"a": 1}')))
        self.assertEqual({}, self.download(self.error(404)))


class ShrinkingTest(unittest.TestCase):
    def check(self, count, published):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, 'catalog.json').write_text(json.dumps({'series': [0] * count}), encoding='utf8')
            answer = contextlib.closing(io.BytesIO(json.dumps({'series': [0] * published}).encode()))
            with patch.object(main.urllib.request, 'urlopen', return_value=answer):
                main.refuse_shrinking(Path(directory), 'https://site')

    def test_a_site_that_lost_many_series_is_not_published(self):
        with self.assertRaises(SystemExit):
            self.check(338, 786)
        self.check(780, 786)


if __name__ == '__main__':
    unittest.main()
