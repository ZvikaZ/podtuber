"""What Apple has for the app, read from the App Store Connect API (nothing is changed): the App ID's capabilities,
its provisioning profiles and their entitlements, and the team's certificates. Run by ios-upload.yml before the
build, so a signing failure (as "carplay-audio ... could not be included in profile") can be read in its log.

    ASC_KEY_FILE=AuthKey_X.p8 ASC_KEY_ID=X ASC_ISSUER_ID=... \
        uv run --with pyjwt --with cryptography python ios/asc_report.py [bundle id]
"""
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

import jwt

BUNDLE = next((a for a in sys.argv[1:] if not a.startswith('--')), 'io.github.zvikaz.shiurim')
API = 'https://api.appstoreconnect.apple.com/v1/'


def get(path):
    token = jwt.encode({'iss': os.environ['ASC_ISSUER_ID'], 'iat': int(time.time()), 'exp': int(time.time()) + 600,
                        'aud': 'appstoreconnect-v1'}, open(os.environ['ASC_KEY_FILE']).read(), algorithm='ES256',
                       headers={'kid': os.environ['ASC_KEY_ID']})
    request = urllib.request.Request(path if path.startswith('http') else API + path,
                                     headers={'Authorization': 'Bearer ' + token})
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def main():
    ids = get(f'bundleIds?filter[identifier]={BUNDLE}&include=bundleIdCapabilities,profiles&limit=5')
    for b in ids['data']:
        if b['attributes']['identifier'] != BUNDLE:
            continue
        print('App ID', b['attributes']['identifier'], b['attributes']['name'], b['attributes']['platform'])
    for item in ids.get('included', []):
        a = item['attributes']
        if item['type'] == 'bundleIdCapabilities':
            print('  capability', a.get('capabilityType'), json.dumps(a.get('settings') or [])[:300])
        elif item['type'] == 'profiles':
            content = base64.b64decode(a.get('profileContent') or '').decode('latin-1')
            entitlements = re.search(r'<key>Entitlements</key>\s*<dict>(.*?)</dict>', content, re.S)
            keys = re.findall(r'<key>([^<]+)</key>', entitlements.group(1)) if entitlements else []
            print('  profile', a.get('name'), a.get('profileType'), a.get('profileState'), 'expires',
                  a.get('expirationDate'), 'entitlements:', ', '.join(keys))
    for c in get('certificates?limit=20')['data']:
        a = c['attributes']
        print('certificate', a.get('certificateType'), a.get('name'), 'expires', a.get('expirationDate'))
    builds()


def builds():
    """
    The latest builds and their TestFlight states: processing, then (external) waiting for / in / passed beta review;
    and Apple's counts of their use, and of the testers
    """
    apps = get(f'apps?filter[bundleId]={BUNDLE}')['data']
    if not apps:
        print('no app in App Store Connect for', BUNDLE)
        return
    found = get(f'builds?filter[app]={apps[0]["id"]}&sort=-uploadedDate&limit=5&include=buildBetaDetail,preReleaseVersion')
    details = {i['id']: i['attributes'] for i in found.get('included', []) if i['type'] == 'buildBetaDetails'}
    versions = {i['id']: i['attributes'] for i in found.get('included', []) if i['type'] == 'preReleaseVersions'}
    for b in found['data']:
        a, rel = b['attributes'], b['relationships']
        beta = details.get((rel.get('buildBetaDetail', {}).get('data') or {}).get('id'), {})
        version = versions.get((rel.get('preReleaseVersion', {}).get('data') or {}).get('id'), {}).get('version')
        print(f"BUILD {version} ({a.get('version')}) uploaded {a.get('uploadedDate')} processing={a.get('processingState')}"
              f" internal={beta.get('internalBuildState')} external={beta.get('externalBuildState')}")
        usage(b['id'])
    testers(apps[0]['id'])


def usage(build):
    """Apple's own counts of a build's use in TestFlight: invites, installs, sessions, crashes, feedback"""
    try:
        points = [point for series in get(f'builds/{build}/metrics/betaBuildUsages')['data']
                  for point in series.get('dataPoints', [])]
    except urllib.error.HTTPError as error:
        print('  usage: unavailable', error.code)
        return
    keys = ('inviteCount', 'installCount', 'sessionCount', 'crashCount', 'feedbackCount')
    print('  usage:', ', '.join(f'{key.removesuffix("Count")}s={sum(p.get("values", {}).get(key, 0) for p in points)}'
                                for key in keys))


def testers(app):
    """the app's TestFlight testers, by their state (invited, accepted, installed)"""
    try:
        found = get(f'betaTesters?filter[apps]={app}&limit=200')
    except urllib.error.HTTPError as error:
        print('TESTERS unavailable', error.code)
        return
    states = {}
    for tester in found['data']:
        state = tester['attributes'].get('state') or '?'
        states[state] = states.get(state, 0) + 1
    print('TESTERS', found.get('meta', {}).get('paging', {}).get('total', len(found['data'])),
          ' '.join(f'{state}={count}' for state, count in sorted(states.items())))


if __name__ == '__main__':
    builds() if '--builds' in sys.argv else main()
