import gzip
import html
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from curl_cffi import requests

from podtuber.cache import cache

logger = logging.getLogger(__name__)

SITES = []
SNAPSHOTS_DIR = Path('snapshots')  # where --snapshot saves them (refresh-snapshots.sh pushes them to their own branch)
snapshots_url = None  # where runs that have no snapshots of their own download them from


def set_snapshots_url(url):
    global snapshots_url
    snapshots_url = url and url.rstrip('/') + '/'
ANSWERS = 'answers'  # the cache's section of each site's last answers
BUSY_WAITS = (15, 45)  # seconds, before asking again a site that answered 'too many requests'


class WordPressSite:
    """
    A WordPress site's public api (/wp-json/wp/v2/), as the sites of several yeshivot are.

    A run that can't read the site (say, it's down, or refuses this server) uses the site's last answers instead:
    those of the last run that could read it, kept in the cache, and those in the site's snapshot file, if it has one
    (of an answer in both, the newer). A site that always refuses some servers (GitHub's, say) needs that file: a run elsewhere
    with --snapshot saves what the site answered there (and what was found about its audio).
    """

    def __init__(self, url, snapshot=None, media_host=None):
        self.url = url.rstrip('/')
        # some sites' firewalls (Cloudflare, say) turn away what doesn't look like a browser
        self.session = requests.Session(impersonate='chrome')
        self.snapshot = snapshot  # the snapshot's file name
        # where the site's audio is (a host, or several), whose durations go into the snapshot
        self.media_hosts = (media_host,) if isinstance(media_host, str) else media_host or ()
        self.recorded, self.replayed, self.cache_sections = {}, None, set()
        self.incomplete = False  # whether an answer of this run is missing: the site refused it
        self.replayed_from = None  # when this run uses the site's last answers: where they're from, and their date
        SITES.append(self)

    def api(self, path, params):
        key = f'{path}?{urlencode(sorted(params.items()))}'
        if self.replayed is None:
            try:
                response = self.ask(path, params)
                self.recorded[key] = response.json(), int(response.headers.get('X-WP-TotalPages', 1))
                return self.recorded[key]
            except Exception as err:
                self.incomplete = True
                self.use_last_answers(err)
        if key not in self.replayed:
            raise KeyError(f"{key} isn't among {self.url}'s last answers")
        return self.replayed[key]

    def ask(self, path, params):
        for wait in (*BUSY_WAITS, None):
            response = self.session.get(f'{self.url}/wp-json/wp/v2/{path}', params=params, timeout=60)
            if response.status_code != 429 or wait is None or self.incomplete:  # (once it refused, it isn't waited for again)
                response.raise_for_status()
                return response
            logger.info(f'{self.url} is busy; asking again in {wait} seconds')
            time.sleep(wait)

    def use_last_answers(self, err):
        candidates = [(answers, 'the cache') for answers in [cache.section(ANSWERS).get(self.url)] if answers]
        if snapshot := self.read_snapshot():
            candidates.append(snapshot)
        if not candidates:
            raise err
        answers, where = max(candidates, key=lambda candidate: candidate[0]['saved'])
        logger.warning(f"Couldn't read {self.url} ({err}); using its answers from {where}, of {answers['saved']}")
        self.replayed_from = f"{type(err).__name__}: {err}; using its answers from {where}, of {answers['saved']}"
        # (what the newest ones lack, from the others)
        self.replayed = {}
        for candidate, _ in sorted(candidates, key=lambda candidate: candidate[0]['saved']):
            self.replayed.update({key: tuple(value) for key, value in candidate['api'].items()})
            cache.merge(candidate.get('cache', {}))

    def read_snapshot(self):
        """(the snapshot, where it's from): the one saved here, or else the uploaded one"""
        if not self.snapshot:
            return None
        if (SNAPSHOTS_DIR / self.snapshot).exists():
            data, where = (SNAPSHOTS_DIR / self.snapshot).read_bytes(), str(SNAPSHOTS_DIR / self.snapshot)
        elif snapshots_url:
            try:
                where = snapshots_url + self.snapshot
                response = self.session.get(where, timeout=120)
                response.raise_for_status()
                data = response.content
            except Exception as err:
                logger.warning(f"Couldn't download {self.snapshot}: {err}")
                return None
        else:
            return None
        return json.loads(gzip.decompress(data).decode('utf8')), where

    def remember_answers(self):
        """
        keep this run's answers in the cache, for runs that can't read the site: only if it has them all, as a part of
        them would replace, or be taken for, the whole
        """
        if self.recorded and not self.incomplete:
            cache.section(ANSWERS)[self.url] = {'saved': now(), 'api': self.recorded}

    def save_snapshot(self):
        if self.recorded and not self.incomplete:
            answers = {'saved': now(), 'api': self.recorded}
        else:  # the last ones this computer had: better than none, if newer than the snapshot's
            answers = cache.section(ANSWERS).get(self.url)
            snapshot = self.read_snapshot()
            if not answers or snapshot and snapshot[0]['saved'] > answers['saved']:
                logger.warning(f"Not saving {self.snapshot}, as {self.url} couldn't be read")
                return
        saved = {section: cache.section(section) for section in self.cache_sections}
        # (with those that couldn't be read, or a run elsewhere would take them for new, and ask the site for them all)
        saved['audio'] = {url: info for url, info in cache.section('audio').items()
                          if any(host in url for host in self.media_hosts)}
        SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        (SNAPSHOTS_DIR / self.snapshot).write_bytes(gzip.compress(json.dumps({
            'saved': answers['saved'],
            'api': answers['api'],
            'cache': saved,
        }, ensure_ascii=False, separators=(',', ':')).encode('utf8')))
        logger.info(f'Saved {SNAPSHOTS_DIR / self.snapshot}')

    def get_all(self, path, params):
        items, page, pages = [], 1, 1
        while page <= pages:
            data, pages = self.api(path, {**params, 'per_page': 100, 'page': page})
            items += data
            page += 1
        return items

    def get_term(self, kind, slug):
        found, _ = self.api(kind, {'slug': slug})
        if not found:
            raise ValueError(f"No {kind} '{slug}' on {self.url}")
        return found[0]

    def get_terms(self, kind, ids):
        ids = sorted(ids)
        return [term for i in range(0, len(ids), 100)
                for term in self.get_all(kind, {'include': ','.join(map(str, ids[i:i + 100]))})]

    def find_audio(self, cache_section, lessons, extract):
        """
        The audio url of each lesson (an api item with 'id' and 'link') that isn't in the cache yet, read from its
        page by extract(page html) (None when it has none). Pages are read once, gently.
        """
        self.cache_sections.add(cache_section)
        audio = cache.section(cache_section)
        todo = [lesson for lesson in lessons if str(lesson['id']) not in audio]
        if todo:
            logger.info(f'Reading {len(todo)} lesson pages of {self.url}')
        refused = False
        for n, lesson in enumerate(todo, 1):
            if str(lesson['id']) in audio:  # (from the snapshot, meanwhile)
                continue
            if refused:  # asking on would only prolong it: the rest wait for the next run
                break
            response = None
            try:
                response = self.session.get(lesson['link'], timeout=60)
                response.raise_for_status()
                page = html.unescape(response.text)
            except Exception as err:
                logger.warning(f"Couldn't read {lesson['link']} (will retry next time): {err}")
                if response is not None and response.status_code in (403, 429):
                    # its pages are refused though its api answered: the snapshot may know their audio
                    refused = True
                    if snapshot := self.read_snapshot():
                        cache.merge(snapshot[0].get('cache', {}))
                continue
            audio[str(lesson['id'])] = extract(page)
            if n % 50 == 0:
                logger.info(f'  {n} of {len(todo)}')
                cache.save()
            time.sleep(1)  # be gentle


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def stale_sites():
    """the sites this run couldn't read, and used their last answers for instead"""
    return {site.url: site.replayed_from for site in SITES if site.replayed_from}


def remember_answers():
    for site in SITES:
        site.remember_answers()


def save_snapshots():
    for site in SITES:
        if site.snapshot:
            site.save_snapshot()
