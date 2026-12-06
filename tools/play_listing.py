"""Upload the Android app's Google Play store listing (Hebrew texts, icon, feature graphic, phone screenshots)
through the Play Developer API:

    PLAY_SERVICE_ACCOUNT=path/to/service-account.json \
        uv run --with google-api-python-client --with google-auth python tools/play_listing.py

Texts come from store/listing.md (its "## App name", "## Short description" and "## Full description" sections),
images from store/. The service account needs access to the app in Play Console (Users and permissions).
"""
import os
import re
import sys
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

PACKAGE = 'io.github.zvikaz.shiurim'
LANGUAGE = 'iw-IL'
STORE = Path(__file__).resolve().parent.parent / 'store'


def texts():
    listing = (STORE / 'listing.md').read_text(encoding='utf-8')
    sections = {m.group(1).strip(): m.group(2).strip()
                for m in re.finditer(r'^## ([^\n(]+)[^\n]*\n(.*?)(?=^## |\Z)', listing, re.M | re.S)}
    result = {'title': sections['App name'], 'shortDescription': sections['Short description'],
              'fullDescription': sections['Full description']}
    for key, limit in (('title', 30), ('shortDescription', 80), ('fullDescription', 4000)):
        assert len(result[key]) <= limit, f'{key} is {len(result[key])} characters, of at most {limit}'
    return result


def edits():
    path = os.environ.get('PLAY_SERVICE_ACCOUNT') or sys.exit('set PLAY_SERVICE_ACCOUNT to the service account JSON file')
    credentials = service_account.Credentials.from_service_account_file(
        path, scopes=['https://www.googleapis.com/auth/androidpublisher'])
    return build('androidpublisher', 'v3', credentials=credentials, cache_discovery=False).edits()


def main():
    api = edits()
    ids = dict(packageName=PACKAGE, editId=api.insert(packageName=PACKAGE, body={}).execute()['id'])
    listing = texts()
    api.listings().update(**ids, language=LANGUAGE, body={'language': LANGUAGE, **listing}).execute()
    print('texts:', {key: len(value) for key, value in listing.items()})
    images = {
        'icon': [STORE / 'icon-512.png'],
        'featureGraphic': [STORE / 'feature-graphic.png'],
        'phoneScreenshots': sorted((STORE / 'screenshots').glob('*.png')),
    }
    for kind, files in images.items():
        api.images().deleteall(**ids, language=LANGUAGE, imageType=kind).execute()
        for file in files:
            api.images().upload(**ids, language=LANGUAGE, imageType=kind,
                                media_body=MediaFileUpload(str(file), mimetype='image/png')).execute()
            print(f'{kind}: {file.name}')
    api.commit(**ids).execute()
    print('committed')


if __name__ == '__main__':
    main()
