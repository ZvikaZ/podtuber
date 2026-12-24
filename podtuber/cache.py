import json
import logging
import time
import urllib.error
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

FILENAME = 'cache.json'
# a cache file to merge in, if present, such as one built elsewhere, to spare hosts that rate-limit data centers
SEED_FILENAME = 'cache-seed.json'
DOWNLOAD_WAITS = (10, 30, 60)  # seconds, before each new try to download the published cache


class Cache:
    """
    Facts that don't change once found, such as a lesson's audio url or an mp3's duration, kept between runs so each
    run only fetches what's new. It's written next to the feeds, so the published copy seeds the next run.
    """

    def __init__(self):
        self.data = {}
        self.path = None

    def load(self, output_dir, base_url):
        self.path = output_dir / FILENAME
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding='utf8'))
        else:
            self.data = self.download(f'{base_url.rstrip("/")}/{FILENAME}')
        seed = Path(SEED_FILENAME)
        if seed.exists():
            self.merge(json.loads(seed.read_text(encoding='utf8')))
            logger.info(f'Merged {SEED_FILENAME}')

    @staticmethod
    def download(url):
        """
        The published cache; empty only if there's none (404). If it can't be had, the run stops, and what's published
        stays: a run that went on without it (after one 503) lost what it had, read thousands of pages again, was
        refused for it, and published the site without most of its series.
        """
        for wait in (*DOWNLOAD_WAITS, None):
            try:
                with urllib.request.urlopen(url, timeout=60) as response:
                    data = json.load(response)
                logger.info(f'Loaded {url}')
                return data
            except Exception as err:
                if isinstance(err, urllib.error.HTTPError) and err.code == 404:
                    logger.info('Starting without a cache: none is published yet')
                    return {}
                if wait is None:
                    raise RuntimeError(f"Couldn't load {url} ({err}); stopping, so what's published stays") from err
                logger.warning(f"Couldn't load {url} ({err}); trying again in {wait} seconds")
                time.sleep(wait)

    def merge(self, other):
        """add the other cache's entries, where this one has none, or only an error"""
        for name, entries in other.items():
            section = self.section(name)
            for key, value in entries.items():
                current = section.get(key)
                if current is None or (isinstance(current, dict) and 'error' in current):
                    section[key] = value

    def section(self, name):
        return self.data.setdefault(name, {})

    def save(self):
        if self.path:
            self.path.write_text(json.dumps(self.data, ensure_ascii=False), encoding='utf8')


cache = Cache()
