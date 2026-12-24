"""The site's page, made again from the feeds of the last run (public/), to see a change to its design within seconds,
rather than after reading all the sites again:

    uv run python tools/preview_site.py <directory>             # the site, there; serve it with python -m http.server
    uv run python tools/preview_site.py <directory> --covers    # with the series' covers drawn again too

Podcasts published elsewhere have no feed here, so they're left out; all the rest is the real data.
"""
import json
import shutil
import sys
import tomllib
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from podtuber.index_page import write_index  # noqa: E402
from podtuber.presentation import make_artwork  # noqa: E402

PUBLIC = ROOT / 'public'
ITUNES = '{http://www.itunes.com/dtds/podcast-1.0.dtd}'


def seconds(text):
    total = 0
    for part in (text or '').split(':'):
        total = total * 60 + int(part or 0)
    return total


def episode(item):
    enclosure, length = item.find('enclosure'), seconds(item.findtext(f'{ITUNES}duration'))
    title = item.findtext('title') or ''
    media = SimpleNamespace(url=enclosure.get('url'), duration=timedelta(seconds=length) if length else None) \
        if enclosure is not None else None
    return SimpleNamespace(title=title, original_title=title.split('. ', 1)[-1] if title[:1].isdigit() else title,
                           original_summary=(item.findtext('description') or '').split('\n')[0],
                           publication_date=parsedate_to_datetime(item.findtext('pubDate')), media=media)


def podcast(entry, base_url):
    channel = ElementTree.parse(PUBLIC / f'{entry["id"]}.rss').find('channel')
    art = entry['art']
    return SimpleNamespace(episodes=[episode(item) for item in channel.iter('item')], years=entry['years'],
                           course=entry['course'], missing=0, feed_url=entry['feed'],
                           image=art if '://' in art else base_url + art)


def draw_cover(job):
    make_artwork(*job)


def main():
    out = Path(sys.argv[1])
    config = tomllib.loads((ROOT / 'config.toml').read_text(encoding='utf8'))
    base_url = config['general']['base_url'].rstrip('/') + '/'
    catalog = json.loads((PUBLIC / 'catalog.json').read_text(encoding='utf8'))
    images = {rav['name']: rav['image'] for rav in catalog['ravs'] if not rav['image'].startswith('art/')}
    credits = {entry['rav']: entry for entry in config['podcasts'] if entry.get('image_credit')}
    entries = [entry for entry in catalog['series'] if (PUBLIC / f'{entry["id"]}.rss').is_file()]
    with ThreadPoolExecutor() as pool:
        podcasts = list(pool.map(lambda entry: podcast(entry, base_url), entries))

    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / config['general']['static_dir'], out, dirs_exist_ok=True)
    if not (out / 'art').is_dir():
        shutil.copytree(PUBLIC / 'art', out / 'art')
    if '--covers' in sys.argv:
        with ProcessPoolExecutor(6) as pool:
            list(pool.map(draw_cover, [
                (out / entry['art'], entry['name'], entry['rav'], entry['source'],
                 out / images[entry['rav']] if entry['rav'] in images else None)
                for entry in entries if entry['art'].startswith('art/')], chunksize=20))
    write_index([{'podcast': made, 'name': entry['name'], 'feed_id': entry['id'], 'source': entry['source'],
                  'order': entry['order'], 'rav': entry['rav'],
                  'rav_image': base_url + images[entry['rav']] if entry['rav'] in images else None,
                  'image_credit': credits.get(entry['rav'], {}).get('image_credit'),
                  'image_credit_url': credits.get(entry['rav'], {}).get('image_credit_url')}
                 for entry, made in zip(entries, podcasts) if made.episodes],
                out / 'index.html', title=config['general']['title'], lang=config['general']['language'],
                base_url=base_url)
    print('wrote', out / 'index.html', 'of', len(entries), 'series')


if __name__ == '__main__':
    main()
