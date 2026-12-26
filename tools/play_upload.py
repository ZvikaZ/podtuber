"""Upload the Android app's release bundle to a Google Play track, as a draft release:

    PLAY_SERVICE_ACCOUNT=path/to/service-account.json \
        uv run --with google-api-python-client --with google-auth python tools/play_upload.py [track] [--notes "..."]

track: production (the default), beta, alpha or internal. The bundle is built, signed with the upload key, by

    SIGNING_PROPERTIES=path/to/keystore.properties android/gradlew -p android bundleRelease

(android/app/build.gradle.kts; versionCode must be raised for every upload). The release is left as a draft:
review it and send it from Play Console (Publishing overview).
"""
import argparse
from pathlib import Path

from googleapiclient.http import MediaFileUpload

from play_listing import PACKAGE, LANGUAGE, edits

BUNDLE = Path(__file__).resolve().parent.parent / 'android/app/build/outputs/bundle/release/app-release.aab'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('track', nargs='?', default='production')
    parser.add_argument('--notes', default='גרסה ראשונה בחנות.')
    parser.add_argument('--bundle', default=str(BUNDLE))
    parser.add_argument('--status', default='draft', choices=['draft', 'completed'],
                        help='completed: out to the track at once (as for internal testers), not a draft')
    args = parser.parse_args()
    api = edits()
    ids = dict(packageName=PACKAGE, editId=api.insert(packageName=PACKAGE, body={}).execute()['id'])
    bundle = api.bundles().upload(**ids, media_body=MediaFileUpload(
        args.bundle, mimetype='application/octet-stream', resumable=True)).execute()
    print('uploaded versionCode', bundle['versionCode'])
    api.tracks().update(**ids, track=args.track, body={'track': args.track, 'releases': [{
        'versionCodes': [str(bundle['versionCode'])], 'status': args.status,
        'releaseNotes': [{'language': LANGUAGE, 'text': args.notes}],
    }]}).execute()
    # once the app is live, Play sends API commits for review on their own (with any changes saved in Play Console)
    api.commit(**ids).execute()
    print(f'a {args.status} release on {args.track}, committed')


if __name__ == '__main__':
    main()
