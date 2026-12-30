const $ = id => document.getElementById(id);
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
  use.setAttribute('href', `#i-${name}`);
  svg.append(use);
  return svg;
}
function button(text, className, run, iconName) {
  const node = element('button', null, className);
  node.type = 'button';
  if (iconName) node.append(icon(iconName));
  if (className.includes('icon-btn')) node.setAttribute('aria-label', text);
  else node.append(text);
  node.onclick = run;
  return node;
}
const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_, key) => values[key]);
// with Hebrew's own marks, for typewritten ones: תשס״ה for תשס"ה, and פרק ג׳ for פרק ג'
const typeset = text => text.replace(/(?<=[א-ת])"(?=[א-ת])/g, '״').replace(/(?<=[א-ת])'(?![א-ת])/g, '׳');
/** short facts in a line, which breaks only between them */
const inLine = (facts, between = ' · ') => typeset(facts.filter(Boolean).map(fact => fact.replaceAll(' ', '\u00a0')).join(between));
const number = value => Number(value).toLocaleString('en-US');  // 9,438
let toastTimer;
function toast(text, shown = 5000, action) {  // action: [its name, what it does], such as undoing
  const box = $('toast');
  box.replaceChildren(element('span', text));
  if (action) box.append(button(action[0], '', () => { box.hidden = true; action[1](); }));
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.hidden = true, shown);
}
function copy(text, done) {
  navigator.clipboard.writeText(text).then(() => toast(done), () => window.prompt('', text));
}
const store = {  // per-viewer conveniences only; the page works without them
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch {} },
};

// in the Android app (android/), whose screen is this page: a lesson is played by its player (as in the car, where it
// can be continued), and what was heard is kept
const app = window.ShiurimApp;
document.documentElement.classList.toggle('in-app', !!app);
if (app) {  // the phone's text size, which enlarges the app's letters but not what's measured by them (rem)
  const letter = element('span', 'א');
  letter.style.cssText = 'position:absolute;font-size:100px;line-height:1;visibility:hidden';
  document.body.append(letter);
  document.documentElement.style.setProperty('--zoom', Math.max(1, letter.offsetHeight / 100));
  letter.remove();
}

const byId = Object.fromEntries(SERIES.map(series => [series.id, series]));
const ravCards = [...document.querySelectorAll('.ravs > li')];
const ravCard = rav => ravCards.find(card => card.dataset.name === rav);
const clothOf = rav => ravCard(rav)?.dataset.cloth || '';

// searching: gershayim, quotes and niqqud don't count ('עין איה' finds 'עין אי"ה'), nor do common spellings:
// 'אלוקים', 'אלקים' and 'אלהים' are one word, as are 'ודאות' and 'וודאות'. Every word must appear, even within a
// word ('פור' finds 'פורים'); or, with "whole words", as a word of its own, perhaps after prefixes ('פורים' finds
// 'לפורים', but not 'הכיפורים')
const strip = text => text.replace(/[֑-ׇ]/g, '').replace(/["'`״׳’‘”“]/g, '').toLowerCase();
const normalize = text => strip(text).replace(/אלוק/g, 'אלק').replace(/אלה(?=(ים|ות|י|ית|יך|ינו)(?![א-ת]))/g, 'אלק')
  .replace(/וו/g, 'ו').replace(/יי/g, 'י');
const queryWords = query => normalize(query).split(/\s+/).filter(Boolean);
const wholeWords = $('whole-words');
const escapeRegex = word => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
function found(normalized, word) {
  if (!wholeWords.checked) return normalized.includes(word);
  return new RegExp(`(^|[^\\p{L}\\p{N}])[ובהלמשכ]{0,3}${escapeRegex(word)}(?![\\p{L}\\p{N}])`, 'u').test(normalized);
}
function matcher(query) {
  const words = queryWords(query);
  return text => { const normalized = normalize(text); return words.every(word => found(normalized, word)); };
}
// what a lesson is searched by: its title and description, and its series' name and rav ('אבינר שבת')
const lessonText = ([, title, text], [, seriesName, rav]) => `${title} ${text} ${seriesName} ${rav}`;
// the search box, for the address's query: as typed, if that's the query give or take spaces (a space typed before
// the next word is kept)
const boxValue = (typed, query) => typed.trim() === query ? typed : query;
// whether a lesson is found: by the words searched for, among the lessons of the rav chosen (if one is)
const lessonFound = (lesson, series, matches, rav) => (!rav || series[2] === rav) && matches(lessonText(lesson, series));
// the text, with the words searched for marked (as typed, gershayim and niqqud aside)
function highlighted(text, query) {
  const node = document.createElement('span');
  const words = strip(query).split(/\s+/).filter(word => word.length > 1);
  if (!words.length) { node.textContent = text; return node; }
  const any = `[\\u0591-\\u05C7"'״׳]*`;
  const pattern = new RegExp(words.map(word => [...word].map(escapeRegex).join(any)).join('|'), 'gu');
  let at = 0;
  for (const match of text.matchAll(pattern)) {
    node.append(text.slice(at, match.index), element('mark', match[0]));
    at = match.index + match[0].length;
  }
  node.append(text.slice(at));
  return node;
}
function excerpt(text, query) {
  const word = strip(query).split(/\s+/).find(Boolean) || '';
  const at = Math.max(0, strip(text).indexOf(word));
  const start = Math.max(0, at - 60), end = Math.min(text.length, at + 100);
  return (start ? '…' : '') + text.slice(start, end).trim() + (end < text.length ? '…' : '');
}


// dialogs (a lesson's or a series' actions, and how to listen), each a step in the history: so that Back closes it
let closing = false;
function openDialog(dialog) {
  history.pushState({...history.state, dialog: true}, '');
  dialog.showModal();
  dialog.scrollTop = 0;
}
for (const dialog of document.querySelectorAll('dialog')) {
  dialog.addEventListener('close', () => {
    if (!history.state?.dialog) return;  // closed by Back, or on the way to another view
    closing = true;
    history.back();
  });
  dialog.querySelector('[data-close]').onclick = () => dialog.close();
  dialog.addEventListener('click', event => {  // a tap outside it
    const box = dialog.getBoundingClientRect();
    if (event.target === dialog && (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top
                                    || event.clientY > box.bottom)) dialog.close();
  });
}
/** a sheet of actions: each {text, icon, run} (or a link: href, with run its click, or go: a place in the page) */
function openSheet(title, actions) {
  $('sheet-title').textContent = typeset(title);
  $('sheet-actions').replaceChildren(...actions.filter(Boolean).map(action => {
    const item = element('li');
    let node;
    if (action.href) {
      node = element('a');
      node.href = action.href;
      node.append(icon(action.icon), action.text);
      node.addEventListener('click', event => { action.run(event, node); $('sheet').close(); });
    } else {
      node = button(action.text, '', () => {
        if (action.go) {
          const {dialog, ...state} = history.state;
          history.replaceState({...state, inPage: true}, '', action.go);
          $('sheet').close();
          show({moved: true});
        } else {
          action.run();
          $('sheet').close();
        }
      }, action.icon);
    }
    item.append(node);
    return item;
  }));
  openDialog($('sheet'));
}
const openHelp = () => openDialog($('help'));
$('help-open').onclick = $('promo-open').onclick = openHelp;
// the app installed from the site's file, before it was on Google Play (fromPlay: of apps since it was added; the
// iPhone's says true): it isn't updated, so it shows where the app is now. Only it needs Android Auto's unknown sources
const sideloaded = !!app && !(app.fromPlay && app.fromPlay());
if (app) {
  // the app is here already: only how to have it in the car
  $('help').querySelectorAll('.download').forEach(step => step.remove());
  $('help').querySelector('.android h3').textContent = TEXTS.in_car;
  if (app.platform === 'ios') $('help').querySelector('.android').remove();  // the iPhone's app (ios/)
}
$('moved').hidden = !sideloaded;
if (!sideloaded) for (const step of $('help').querySelectorAll('.sideload')) step.remove();

// opening a podcast app: Apple's (on an iPhone, an iPad or a Mac) by podcast://, as the Mac's fails to add a feed
// by pcast://; any other by pcast:// (Pocket Casts, Podcast Addict...)
function appLink(href, userAgent) {
  return /iPhone|iPad|iPod|Macintosh/.test(userAgent) ? href.replace(/^pcast:/, 'podcast:') : href;
}
// but a Mac's Podcasts app, opened so, doesn't fill in the feed's address (Apple has no link that does): there, it's
// copied first, to paste in the app (an iPad asks for a Mac's pages too, but has a touch screen, and its app fills it)
function isMac(userAgent, touchPoints) {
  return /Macintosh/.test(userAgent) && !(touchPoints > 1);
}
function feedAddress(href) {
  return href.replace(/^[a-z]+:\/\//, 'https://');
}
function openInApp(event, link) {  // if the page is still in view a moment later, none opened
  if (isMac(navigator.userAgent, navigator.maxTouchPoints)) {
    event.preventDefault();
    const address = feedAddress(link.href), open = () => location.href = link.href;
    navigator.clipboard.writeText(address).then(() => { toast(TEXTS.paste_feed, 10000); open(); },
                                                () => { window.prompt(TEXTS.paste_feed, address); open(); });
    return;
  }
  let left = false;
  document.addEventListener('visibilitychange', () => left = true, {once: true});
  setTimeout(() => { if (!left && document.visibilityState === 'visible') toast(TEXTS.no_app, 7000); }, 1800);
}
function shareLink(hash, title, text) {
  const url = new URL(location.pathname, location.origin);
  url.hash = hash;
  if (app && typeof app.share === 'function') app.share(text ? `${title}
${text}` : title, url.href);  // its share sheet
  else if (navigator.share) navigator.share({title, text, url: url.href}).catch(() => {});
  else copy(`${text ? text + ' ' : ''}${url.href}`, TEXTS.link_copied);
}

// a lesson: "<series id>/<its number>"; {lesson, title, about, date, minutes, url, text, query}
const stateOf = lesson => app ? app.state(lesson) : '';
const recentLessons = () => { try { return JSON.parse(app.recent()); } catch { return []; } };
/** what's in the app's player: {lesson, playing}; of an app from before it told, nothing */
function inPlayer() { try { return JSON.parse(app.current()) || {}; } catch { return {}; } }
function decorateLesson(item, current = inPlayer()) {  // whether it was heard, or begun (which only the app knows)
  if (!app) return;
  const lesson = item.dataset.lesson, state = stateOf(lesson), now = current.lesson === lesson;
  const percent = state === 'started' && app.progress ? app.progress(lesson) : 0;
  item.classList.toggle('heard', state === 'heard');
  item.classList.toggle('started', state === 'started');
  item.classList.toggle('playing', now);
  const label = item.querySelector('.state');
  label.replaceChildren();
  if (now) label.append(current.playing ? TEXTS.playing : TEXTS.paused);
  else if (state === 'heard') label.append(icon('check'), ` ${TEXTS.heard}`);
  else if (state === 'started') label.append(remaining(item.dataset.minutes, percent) || TEXTS.started);
  // what's left of it says its length too
  const length = label.previousElementSibling;
  if (length) length.hidden = !now && percent > 0 && !!item.dataset.minutes;
  if (label.childNodes.length && item.dataset.facts && !(length?.hidden && !item.dataset.date)) label.prepend(' · ');
  const bar = item.querySelector('.progress');
  bar.hidden = !percent;
  bar.firstChild.style.width = `${percent}%`;
}
/** "24 minutes left", of a lesson of that many minutes of which that percent was heard */
function remaining(minutes, percent) {
  return minutes && percent ? fill(TEXTS.remaining, {count: Math.max(1, Math.round(minutes * (100 - percent) / 100))}) : '';
}
/** the lesson of a series to go on from: the one heard last (or the next, if it was heard to its end); else the first not heard */
function nextLesson(count, state, last) {
  if (last) {
    const position = state(last) === 'heard' ? last + 1 : last;
    if (position <= count) return position;
  }
  for (let position = 1; position <= count; position++) if (state(position) !== 'heard') return position;
  return 1;
}
function decorateAll() {
  const current = inPlayer();
  for (const item of document.querySelectorAll('main > :not([hidden]) .lesson')) decorateLesson(item, current);
  updateGo();
}
let updateGo = () => {};  // the series' "continue" button, of the series shown
window.playerChanged = () => { decorateAll(); showContinue(); };  // called by the app, when another lesson plays, or it stops
function setHeard(lesson, heard) {
  if (heard) app.markHeard(lesson); else app.markUnheard(lesson);
}
function lessonActions(data, place) {
  const heard = stateOf(data.lesson) === 'heard';
  // of "continue"; or, from its series, one that's there (the one playing isn't shown in it)
  const key = place === 'continue' ? data.key : app && recentLessons().find(key => key === data.lesson);
  openSheet(data.title, [
    app && {text: heard ? TEXTS.mark_unheard : TEXTS.mark_heard, icon: heard ? 'uncheck' : 'check', run() {
      setHeard(data.lesson, !heard);
      decorateAll();
      showContinue();
    }},
    {text: TEXTS.share, icon: 'share', run: () => shareLink(data.lesson, data.title)},
    place !== 'series' && {text: TEXTS.to_series, icon: 'list', go: `${location.pathname}${location.search}#${data.lesson}`},
    key && {text: TEXTS.remove_continue, icon: 'close', run() {
      app.removeFromContinue(key);
      showContinue();
    }},
  ]);
}
/** place: 'series' (its own series' page) or 'continue', where tapping it plays it; elsewhere, it opens its series */
function lessonRow(data, place) {
  const item = element('li', null, 'lesson');
  item.dataset.lesson = item.dataset.key = data.lesson;
  item.dataset.minutes = data.minutes || '';
  item.dataset.date = data.date || '';
  const plays = place === 'series' || place === 'continue';
  const play = element('a', null, 'play');
  if (data.url) play.href = data.url;
  play.target = '_blank';
  play.rel = 'noopener';
  play.dataset.play = data.lesson;
  play.append(icon('play'));
  const body = element('div', null, 'body');
  const title = element('a', null, 'title');
  title.dir = 'auto';
  if (data.number) title.append(element('span', `${data.number}. `, 'sr'));
  title.append(data.query ? highlighted(typeset(data.title), data.query) : typeset(data.title));
  if (plays) {  // one link, for whoever goes over the links
    if (data.url) title.href = data.url;
    title.target = '_blank';
    title.rel = 'noopener';
    title.dataset.play = data.lesson;
    if (!data.url) title.removeAttribute('target');
    play.tabIndex = -1;
    play.setAttribute('aria-hidden', 'true');
  } else {
    title.href = `#${data.lesson}`;
    title.dataset.go = '';
    play.setAttribute('aria-label', `${TEXTS.listen}: ${data.title}`);
  }
  body.append(title);
  if (data.about) body.append(element('div', typeset(data.about), 'meta'));
  const meta = element('div', null, 'meta');
  const length = data.minutes && fill(TEXTS.minutes, {count: data.minutes}).replace(' ', '\u00a0');
  const facts = inLine([data.date, !data.url && TEXTS.no_audio]);
  item.dataset.facts = facts || length || '';
  if (facts) meta.append(facts);
  if (length) meta.append(element('span', (facts ? ' · ' : '') + length));
  meta.append(element('span', null, 'state'));
  body.append(meta);
  if (data.excerpt) {  // found by its description: the part of it that matched
    const why = element('div', null, 'meta');
    why.dir = 'auto';
    why.append(highlighted(data.excerpt, data.query));
    body.append(why);
  }
  if (data.text) body.append(descriptionButton(data.text));
  const bar = element('span', null, 'progress');
  bar.append(element('i'));
  bar.hidden = true;
  body.append(bar);
  const more = button(`${TEXTS.more_actions}: ${data.title}`, 'icon-btn', () => lessonActions(data, place), 'more');
  item.append(place === 'series' ? element('span', data.number, 'num') : play, body, more);
  if (place === 'series') item.firstChild.setAttribute('aria-hidden', 'true');
  decorateLesson(item);
  return item;
}
function descriptionButton(text) {  // two lines of it, all of it when tapped
  const node = button(text, 'description', () =>
    node.setAttribute('aria-expanded', node.getAttribute('aria-expanded') !== 'true'));
  node.dir = 'auto';
  node.setAttribute('aria-expanded', 'false');
  return node;
}
document.addEventListener('click', event => {
  const play = event.target.closest('a[data-play]');
  if (play && app) {
    event.preventDefault();
    if (play.href) app.play(play.dataset.play);
    return;
  }
  const link = event.target.closest('a[data-go]');
  if (!link || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  go(location.pathname + location.search + link.hash, link.closest('[data-key]').dataset.key);
});

// a series' lessons, from its own file (lessons/<feed id>.json): [title, date, minutes, url, description] each
const episodesOf = {};
function loadEpisodes(id) {
  episodesOf[id] = episodesOf[id] || fetch(`lessons/${encodeURIComponent(id)}.json`).then(response => {
    if (!response.ok) throw new Error(response.status);
    return response.json();
  }).catch(error => { delete episodesOf[id]; throw error; });
  return episodesOf[id];
}
const lessonData = (id, episodes, position) => {
  const [title, date, minutes, url, text] = episodes[position - 1];
  return {lesson: `${id}/${position}`, title, date, minutes, url, text};
};
function trouble(retry) {  // what's shown instead of lessons that couldn't be loaded
  const box = element('div', null, 'trouble');
  box.append(element('p', TEXTS.load_failed), button(TEXTS.retry, 'btn', retry));
  return box;
}

/** a series in a list; again: under one of the same name, so it's named by its years */
function volumeRow(series, {withRav = false, query = '', again = false} = {}) {
  const item = element('li', null, 'volume-row');
  item.dataset.key = series.id;
  const years = typeset(series.years || series.year), name = typeset(series.title);
  const title = element('a', null, 'title');
  title.dir = 'auto';
  title.href = `#${series.id}`;
  title.dataset.go = '';
  if (again) {
    item.classList.add('again');
    title.append(element('span', `${name}, `, 'sr'), years);
  } else title.append(query ? highlighted(name, query) : name);
  item.append(title, element('span', again ? '' : years, 'years'));
  if (withRav) {
    item.classList.add('spined');
    item.style.setProperty('--cloth', clothOf(series.rav));
    item.append(element('div', series.rav, 'meta'));
  }
  item.append(element('div', inLine([series.count, series.length], ', '), 'meta'));
  if (series.ongoing) item.append(element('div', TEXTS.ongoing, 'meta ongoing'));
  return item;
}
/** a rav's series by name, as an index: [initial letter, if it's the first of it (and there are many), series, again] each */
function indexed(list) {
  const letter = series => normalize(series.title).match(/[\p{L}\p{N}]/u)?.[0] || '';
  const letters = list.length > 30 && list.every(series => !series.order);
  return list.map((series, index) => {
    const before = list[index - 1];
    return [letters && letter(series) !== (before && letter(before)) ? letter(series).toUpperCase() : '', series,
            !!before && before.title === series.title && !!(series.years || series.year)];
  });
}

async function showSeries(series, position, current) {
  const box = $('series');
  const cover = element('div', null, 'cover');
  cover.style.setProperty('--cloth', clothOf(series.rav));
  const heading = element('h1', typeset(series.title));
  heading.tabIndex = -1;
  heading.dir = 'auto';
  cover.append(heading);
  if (series.year) heading.append(' ', element('span', typeset(series.year), 'year'));
  cover.append(button(series.rav, 'by', () => go(address({rav: series.rav}))));
  const facts = element('div', null, 'facts');
  const span = series.years !== series.year && series.years;
  facts.append(element('p', inLine([series.count, series.length, span], ', ')),
    element('p', inLine([series.origin && fill(TEXTS.from, {origin: series.origin}), series.ongoing && TEXTS.ongoing], ', ')));
  if (series.missing) facts.append(element('p', `${series.missing}: ${TEXTS.missing_title}`));
  const inside = element('div', null, 'inside');
  const list = element('div', TEXTS.loading, 'waiting');
  inside.append(facts, list);
  updateGo = () => {};
  box.replaceChildren(cover, inside);
  let episodes;
  try { episodes = await loadEpisodes(series.id); }
  catch {
    if (current()) list.replaceWith(trouble(() => show()));
    return;
  }
  if (!current()) return;
  const lessons = element('ul', null, 'plain lessons numbered');
  lessons.append(...episodes.map((_, index) => {
    const row = lessonRow({...lessonData(series.id, episodes, index + 1), number: index + 1}, 'series');
    row.id = `${series.id}/${index + 1}`;
    return row;
  }));

  const appLinkOf = appLink(series.open, navigator.userAgent);
  const actions = element('div', null, 'actions');
  const allHeard = () => episodes.every((_, index) => stateOf(`${series.id}/${index + 1}`) === 'heard');
  function markSeries() {  // with an undo, as it's of many lessons at once
    const was = allHeard(), changed = episodes.map((_, index) => `${series.id}/${index + 1}`)
      .filter(lesson => (stateOf(lesson) === 'heard') === was);
    const update = () => { decorateAll(); showContinue(); };
    if (was) app.markSeriesUnheard(series.id, episodes.length); else app.markSeriesHeard(series.id, episodes.length);
    update();
    toast(was ? TEXTS.series_unheard : TEXTS.series_heard, 8000,
          [TEXTS.undo, () => { for (const lesson of changed) setHeard(lesson, was); update(); }]);
  }
  if (app) {  // on from where it was left (unless it's playing now)
    let position;
    const goOn = button('', 'btn filled', () => app.play(`${series.id}/${position}`));
    updateGo = () => {
      const last = recentLessons().find(key => key.slice(0, key.lastIndexOf('/')) === series.id);
      const state = position => stateOf(`${series.id}/${position}`), now = inPlayer();
      position = nextLesson(episodes.length, state, last && Number(last.slice(last.lastIndexOf('/') + 1)));
      const begun = position > 1 || state(position) === 'started';
      goOn.replaceChildren(icon('play'), fill(begun ? TEXTS.go_on : TEXTS.begin, {number: position}));
      goOn.hidden = !!now.playing && now.lesson === `${series.id}/${position}`;
    };
    updateGo();
    actions.append(goOn);
  } else {
    const link = element('a', null, 'btn filled');
    link.href = appLinkOf;
    link.append(icon('add'), TEXTS.open);
    link.addEventListener('click', event => openInApp(event, link));
    actions.append(link);
  }
  const shareSeries = () => shareLink(series.id, series.name,
    fill(TEXTS.share_text, {name: series.name, rav: series.rav, count: episodes.length}));
  actions.append(button(TEXTS.share, 'icon-btn', shareSeries, 'share'),
    button(TEXTS.more_actions, 'icon-btn', () => openSheet(series.name, [
      app && {text: allHeard() ? TEXTS.mark_series_unheard : TEXTS.mark_series_heard, icon: allHeard() ? 'uncheck' : 'check',
              run: markSeries},
      app && {text: TEXTS.open, icon: 'add', href: appLinkOf, run: openInApp},
      {text: TEXTS.copy, icon: 'copy', run: () => copy(series.url, TEXTS.copied)},
    ]), 'more'));

  const head = element('div', null, 'group-head');
  head.append(element('h2', TEXTS.lessons));
  if (episodes.length > 1) {
    const order = button(TEXTS.from_first, 'btn text', () => {
      lessons.append(...[...lessons.children].reverse());
      order.lastChild.textContent = order.lastChild.textContent === TEXTS.from_first ? TEXTS.from_last : TEXTS.from_first;
    }, 'order');
    head.append(order);
  }
  list.replaceWith(actions, head, lessons);
  const chosen = position && document.getElementById(`${series.id}/${Number(position)}`);
  if (chosen) chosen.classList.add('chosen');
  return chosen;
}

// the views: home (the ravs and the newest lessons), a rav's series (?rav=), search results (?q=), a series (#feed, or
// #feed/n for one of its lessons); the address is kept up to date, so any view can be shared, and Back returns to the
// one before, where it was
let rav = '';
history.scrollRestoration = 'manual';
function address({q = '', rav = '', w = ''}) {
  const url = new URL(location.pathname, location.origin);
  for (const [key, value] of [['q', q], ['rav', rav], ['w', w]]) if (value) url.searchParams.set(key, value);
  return url.href;
}
/** on to a view; key: the row it was opened from, which Back returns to */
function go(url, key, state) {
  const row = key && [...document.querySelectorAll('main > :not([hidden]) [data-key]')].find(node => node.dataset.key === key);
  history.replaceState({...history.state, y: scrollY, key, top: row ? row.getBoundingClientRect().top : 0}, '');
  history.pushState({inPage: true, ...state}, '', url);
  show({moved: true});
}
function goBack() {
  if (history.state?.inPage) return history.back();
  const series = byId[decodeURIComponent(location.hash.slice(1)).split('/')[0]];  // opened by its link: to its rav's page
  history.replaceState(null, '', address({rav: series ? series.rav : ''}));
  show({moved: true});
}
$('back').onclick = goBack;
function restoreScroll({y = 0, key, top} = {}) {
  window.scrollTo(0, y);
  const row = key && [...document.querySelectorAll('main > :not([hidden]) [data-key]')].find(node => node.dataset.key === key);
  if (!row) return;
  let times = 0;  // rows not drawn yet are of an estimated height, until they're scrolled to
  (function settle() {
    window.scrollBy(0, row.getBoundingClientRect().top - top);
    if (++times < 4) requestAnimationFrame(settle);
  })();
}

const ravFilter = $('rav-filter');  // the rav chosen: searching only his lessons; or all ravs'
ravFilter.onchange = () => { rav = ravFilter.value; typed(); };
const ravList = document.querySelector('.ravs');
for (const card of ravCards) card.querySelector('button').onclick = () => go(address({rav: card.dataset.name}), card.dataset.key);
const ravSort = $('rav-sort');
ravSort.value = store.get('rav-sort') || 'series';
function sortRavs() {
  const key = ravSort.value;
  const bySurname = (a, b) => a.dataset.name.trim().split(/\s+/).at(-1).localeCompare(
    b.dataset.name.trim().split(/\s+/).at(-1), 'he') || a.dataset.name.localeCompare(b.dataset.name, 'he');
  ravList.append(...[...ravCards].sort((a, b) => key === 'series' ? b.dataset.series - a.dataset.series || bySurname(a, b)
    : key === 'lessons' ? b.dataset.lessons - a.dataset.lessons || bySurname(a, b)
    : bySurname(a, b)));
  ravList.classList.toggle('by-lessons', key === 'lessons');
}
ravSort.onchange = () => { store.set('rav-sort', ravSort.value); sortRavs(); };
sortRavs();
const sortSelect = $('sort');
sortSelect.value = store.get('sort') || 'name';
sortSelect.onchange = () => { store.set('sort', sortSelect.value); showBrowse(); sortSelect.focus(); };

// by name; but series that have a place of their own (books of the Bible) by it
function byName(a, b) {
  return a.order - b.order || a.name.localeCompare(b.name, 'he');
}
function sorted(list) {
  const key = sortSelect.value;
  return [...list].sort((a, b) => key === 'updated' ? b.updated.localeCompare(a.updated)
    : key === 'size' ? b.size - a.size
    : byName(a, b));
}
function titleWithCount(title, count) {
  const heading = element('h2', title);
  heading.append(element('span', number(count), 'of'));
  return heading;
}
const sortLabel = $('browse-sort');  // beside the first group's title
function showBrowse() {
  const card = ravCard(rav), cover = $('browse-cover');
  cover.className = 'cover rav';
  cover.style.setProperty('--cloth', clothOf(rav));
  const heading = element('h1', rav);
  heading.tabIndex = -1;
  cover.replaceChildren(...(card ? [card.querySelector('.portrait').cloneNode(true)] : []), heading,
                        element('p', card ? card.dataset.counts : ''));
  const groups = [], mine = SERIES.filter(series => series.rav === rav);
  for (const [group, label] of Object.entries(TEXTS.groups)) {
    let members = mine.filter(series => series.group === group);
    if (!members.length) continue;
    members = group === 'holiday' ? members.sort((a, b) => a.order - b.order) : sorted(members);
    const list = element('ul', null, 'plain series');
    if (group !== 'holiday' && sortSelect.value === 'name')
      for (const [initial, series, again] of indexed(members)) {
        if (initial) list.append(element('li', initial, 'initial'));
        list.append(volumeRow(series, {again}));
      }
    else list.append(...members.map(series => volumeRow(series)));
    const head = element('div', null, 'group-head');
    head.append(titleWithCount(label, members.length));
    if (!groups.length) head.append(sortLabel);
    groups.push(head, list);
  }
  $('groups').replaceChildren(...groups);
}

let searchTimer, lessons = null, loading = null;
function loadLessons() {
  loading = loading || fetch(LESSONS_URL).then(response => {
    if (!response.ok) throw new Error(response.status);
    return response.json();
  }).then(data => lessons = data).catch(error => { loading = null; throw error; });
  return loading;
}
const input = $('search');
input.addEventListener('focus', () => loadLessons().catch(() => {}));
input.oninput = () => { $('clear').hidden = !input.value; clearTimeout(searchTimer); searchTimer = setTimeout(typed, 180); };
input.onkeydown = event => { if (event.key === 'Enter') input.blur(); };  // (closes the phone's keyboard)
$('clear').onclick = () => { input.value = ''; typed(); input.focus(); };
$('search-open').onclick = () => { $('bar').classList.remove('titled'); input.focus(); };
wholeWords.onchange = () => typed();

function foundRow([series, title, description, date, minutes, position, url], query) {
  const [feedId, seriesName, rav] = lessons.series[series];
  return lessonRow({lesson: `${feedId}/${position}`, title, date, minutes, url, query,
                    about: [rav, seriesName].filter(Boolean).join(', '),
                    excerpt: description && !matcher(query)(title) ? excerpt(description, query) : ''}, 'found');
}

let continueShown = 3, continueTurn = 0;
async function showContinue() {  // the series heard lately, each at the lesson to go on from
  if (!app) return;
  const recent = recentLessons();
  // the one in the mini player isn't here too (unless all are shown, as it can be removed from here)
  const shownBelow = data => continueShown !== Infinity && data.lesson === inPlayer().lesson;
  let kept = {};  // as they were last time, shown at once; and again when they're loaded, if they've changed since
  try { kept = JSON.parse(store.get('continue')) || {}; } catch {}
  const mine = ++continueTurn, loaded = {};
  const rowOf = data => {
    const series = byId[data.key.slice(0, data.key.lastIndexOf('/'))];
    const row = lessonRow({...data, about: `${series.name}, ${series.rav.replaceAll(' ', '\u00a0')}`}, 'continue');
    row.classList.add('spined');
    row.style.setProperty('--cloth', clothOf(series.rav));
    return row;
  };
  const next = async key => {
    const slash = key.lastIndexOf('/'), id = key.slice(0, slash);
    const position = Number(key.slice(slash + 1)) + (stateOf(key) === 'heard' ? 1 : 0);
    if (!byId[id]) return null;
    const episodes = await loadEpisodes(id).catch(() => []);
    if (!episodes[position - 1]) return null;
    const {text, date, ...data} = lessonData(id, episodes, position);
    return loaded[data.lesson] = {...data, key};
  };
  const place = (found, more) => {
    $('continue-list').replaceChildren(...found.slice(0, continueShown).map(rowOf));
    $('continue-home').hidden = !found.length;
    $('continue-all').hidden = !more;
  };
  if (!$('continue-list').childElementCount) {
    const before = recent.map(key => Object.values(kept).find(data => data.key === key && byId[key.slice(0, key.lastIndexOf('/'))]))
      .filter(data => data && !shownBelow(data));
    if (before.length) place(before, recent.length > continueShown);
  }
  const rows = [];
  let at = 0;
  for (; at < recent.length && rows.length < continueShown; at += 3)  // no more than are shown are loaded
    rows.push(...(await Promise.all(recent.slice(at, at + 3).map(next))).filter(data => data && !shownBelow(data)));
  if (mine !== continueTurn) return;  // asked for again meanwhile
  if (!rows.length && recent.length && $('continue-list').childElementCount && !navigator.onLine) return;
  place(rows, at < recent.length || rows.length > continueShown);
  store.set('continue', JSON.stringify(loaded));
}
$('continue-all').onclick = async () => {
  const shown = $('continue-list').childElementCount;
  continueShown = Infinity;
  await showContinue();
  $('continue-list').children[shown]?.querySelector('.title').focus({preventScroll: true});
};
if (app) document.addEventListener('visibilitychange', () => {  // back from the player: what was heard there
  if (document.visibilityState !== 'visible') return;
  decorateAll();
  showContinue();
});

async function showResults(query, current) {
  const matches = matcher(query), SHOWN = 3, LIMIT = 100;
  const seriesFound = SERIES.filter(series => (!rav || series.rav === rav) && matches(series.search));
  const showFound = count => $('series-results').replaceChildren(...seriesFound.slice(0, count)
    .map(series => volumeRow(series, {withRav: true, query})));
  showFound(SHOWN);
  $('series-found').hidden = !seriesFound.length;
  $('series-found').firstElementChild.replaceWith(titleWithCount(TEXTS.found_series, seriesFound.length));
  $('series-all').hidden = seriesFound.length <= SHOWN;
  $('series-all').textContent = fill(TEXTS.all_series, {count: seriesFound.length});
  $('series-all').onclick = () => {
    showFound(Infinity);
    $('series-all').hidden = true;
    $('series-results').children[SHOWN].querySelector('.title').focus({preventScroll: true});
  };
  $('lessons-found').hidden = true;
  const status = $('status');
  status.className = 'note';
  status.textContent = '';
  if (query.length < 2) return;
  if (!lessons) status.textContent = TEXTS.loading;
  try { await loadLessons(); }
  catch {
    if (current()) status.replaceChildren(trouble(() => show()));
    return;
  }
  if (!current()) return;  // typed on in the meantime
  const all = lessons.lessons.filter(lesson => lessonFound(lesson, lessons.series[lesson[0]], matches, rav));
  $('lessons-found').hidden = !all.length;
  $('lessons-found').firstElementChild.replaceWith(titleWithCount(TEXTS.lessons, all.length));
  $('lessons').replaceChildren(...all.slice(0, LIMIT).map(lesson => foundRow(lesson, query)));
  $('lessons-more').textContent = all.length > LIMIT ? fill(TEXTS.more, {count: number(all.length - LIMIT)}) : '';
  if (seriesFound.length || all.length) {  // said, for whoever doesn't see them
    status.className = 'sr';
    status.textContent = fill(TEXTS.found, {series: seriesFound.length, lessons: all.length});
  } else {
    status.className = '';
    const box = element('div', null, 'trouble');
    box.append(element('h2', fill(TEXTS.nothing, {query})),
      element('p', [wholeWords.checked ? TEXTS.nothing_whole : TEXTS.nothing_try, rav && TEXTS.nothing_rav].filter(Boolean).join(' ')),
      button(TEXTS.clear, 'btn', () => $('clear').click()));
    status.replaceChildren(box);
  }
}

function typed() {  // a search is one new page in the history, however it's typed on
  const query = input.value.trim(), url = address({q: query, rav, w: wholeWords.checked ? '1' : ''});
  if (query && !history.state?.search && !new URL(location.href).searchParams.get('q')) go(url, null, {search: true});
  else {
    history.replaceState(history.state, '', url);
    show();
  }
}

let turn = 0;
/** shows the view the address is of; moved: by going on to it, back: by Back */
async function show({moved = false, back = false} = {}) {
  const mine = ++turn, current = () => mine === turn;
  const url = new URL(location.href);
  input.value = boxValue(input.value, url.searchParams.get('q') || '');
  $('clear').hidden = !input.value;
  rav = url.searchParams.get('rav') || '';
  wholeWords.checked = url.searchParams.get('w') === '1';
  ravFilter.value = rav;
  const [feedId, position] = decodeURIComponent(url.hash.slice(1)).split('/');
  const query = input.value.trim(), series = byId[feedId];
  const view = series ? 'series' : query ? 'results' : ravCard(rav) ? 'browse' : 'home';
  for (const name of ['home', 'browse', 'results', 'series']) $(name).hidden = view !== name;
  $('mast').hidden = view !== 'home';
  $('back').hidden = view === 'home';
  $('filters').hidden = view !== 'results';
  $('status').textContent = '';
  input.placeholder = view === 'browse' ? fill(TEXTS.filter_rav, {rav}) : TEXTS.filter;
  const name = series ? series.name : view === 'browse' ? rav : view === 'results' ? query : '';
  document.title = name ? `${name} – ${TEXTS.site}` : TEXTS.site;
  $('bar').classList.toggle('titled', view === 'series');
  $('bar-title').textContent = series ? typeset(series.name) : '';
  let chosen;
  if (moved) window.scrollTo(0, 0);
  if (view === 'browse') showBrowse();
  if (view === 'results') await showResults(query, current);
  if (view === 'series') chosen = await showSeries(series, position, current);
  if (!current()) return;
  if (back) restoreScroll(history.state || {});
  else if (chosen) {
    chosen.scrollIntoView({block: 'center'});
    requestAnimationFrame(() => chosen.scrollIntoView({block: 'center'}));  // (now that the rows by it are drawn)
  }
  if ((moved || back) && document.activeElement !== input)
    (chosen?.querySelector('.title') || document.querySelector('header:not([hidden]) h1, main > :not([hidden]) h1') || $('content'))
      .focus({preventScroll: true});
  titleInBar();
}
window.addEventListener('popstate', event => {
  if (closing) { closing = false; return; }
  const open = document.querySelector('dialog[open]');
  if (open) return open.close();
  show({back: true});
});
document.querySelector('.skip').onclick = event => {
  event.preventDefault();
  $('content').focus();
  $('content').scrollIntoView();
};

const toTop = $('top');
function titleInBar() {  // a series' name is in the bar once its own title is out of view
  const heading = document.querySelector('#series:not([hidden]) h1');
  $('bar-title').classList.toggle('shown', !!heading && heading.getBoundingClientRect().bottom < $('bar').offsetHeight);
}
window.addEventListener('scroll', () => {  // (and not over the page's foot)
  toTop.hidden = scrollY < 1500 || document.querySelector('footer').getBoundingClientRect().top < innerHeight;
  titleInBar();
}, {passive: true});
toTop.onclick = () => window.scrollTo({top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});

$('new').append(...NEWEST.map(([lesson, title, about, date, minutes, url]) =>
  lessonRow({lesson, title, about, date, minutes, url}, 'new')));
show();
showContinue();
