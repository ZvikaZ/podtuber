podtuber
========

Simple Python application to create podcast `.rss` files from YouTube playlists,
and from the recorded lessons on [haravyosefkalner.com](https://www.haravyosefkalner.com/shiurim),
[bneidavid.org](https://bneidavid.org), [meirtv.com](https://meirtv.com), [hakotel.org.il](https://www.hakotel.org.il)
and [shaveihevron.org](https://shaveihevron.org).

Podcasts that already exist can be listed too (`feeds = [...]` in `config.toml`): they're searched and listed
on the index page, but subscribed to at their own feeds.

A series published on several sites becomes a single podcast when the sites have the same lessons
(the same dates and durations), or when one has all of the other's lessons and more.

Installation
------------
You might want to start with creating a Python virtual env. For example:
```shell
conda create -n podtuber python=3
conda activate podtuber
```

and then:
```shell
pip install podtuber
```
you might need to logout and login, in order for the new `podtuber` command to be updated in `PATH`.

Usage
-----
- copy the [example config.toml](https://github.com/ZvikaZ/podtuber/blob/master/config.toml) to your working directory, and modify it as needed (it's thoroughly commented),
- and run: 
```shell
podtuber
```

Notes
-----
- The .rss file needs to be served from an HTTP(S) server. Running the server is out of the scope of this tool.

- Also, you might want to periodically update the .rss file (because the playlist might have been updated).
It can be achieved for example by using a Cron job to run `podtuber` on regular times.

Development
-----------
The project is managed with [uv](https://docs.astral.sh/uv/):
```shell
uv sync
uv run podtuber
```
The page (which is also the Android app's screen) is `podtuber/page/`: its HTML, style and script. After a run, it can be
made again from what the run wrote to `public/`, within seconds, to see a change to it:
```shell
uv run python tools/preview_site.py /tmp/site
uv run python -m http.server 8765 --directory /tmp/site
```
and in the app, on an emulator: `android/gradlew -p android installDebug -PsiteUrl=http://10.0.2.2:8765/`.

Publishing with GitHub Pages
----------------------------
`config.toml` writes the feeds, and an `index.html` listing them, to `output_dir`,
along with a `cache.json` of what doesn't change between runs (such as each lesson's audio and duration),
which the next run reads back from `base_url`, so it only fetches what's new.
The `Publish podcasts` workflow in this repository runs `podtuber` every 3 hours (and on every push),
and deploys that folder to GitHub Pages, at `base_url`.
To use it in a fork, set the repository's *Settings → Pages → Source* to *GitHub Actions*, and update `base_url`.

Sites that refuse GitHub's servers (Meir TV) are read there from snapshots, kept as the single commit of the
`snapshots` branch; run `./refresh-snapshots.sh` on another computer to refresh them.

The Android app on Google Play
------------------------------
`android/` is the app (`io.github.zvikaz.shiurim`). A release for Google Play, signed with the upload key, whose
`keystore.properties` is kept out of the repository (raise `versionCode` in `android/app/build.gradle.kts` first):
```shell
SIGNING_PROPERTIES=path/to/keystore.properties android/gradlew -p android bundleRelease
```
The store listing is `store/` (texts in `store/listing.md`; `tools/store_assets.py` makes its graphics). With a
Play service account, `tools/play_listing.py` uploads the listing, and `tools/play_upload.py` the bundle, as a draft:
```shell
PLAY_SERVICE_ACCOUNT=path/to/service-account.json uv run --with google-api-python-client --with google-auth python tools/play_upload.py
```

GitHub pauses scheduled workflows in repositories with no activity for 60 days,
so the workflow re-enables itself on every run, which resets that timer.
