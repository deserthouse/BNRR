/* Battle Nations database — header, table filters and client-side name search. No dependencies.
   On a narrow screen only the search row of the header stays fixed and the rest waits behind a menu button; the
   room every anchor needs is measured from the header as it is (app.js sets --header-h; the stylesheet reads it). */
(function () {
  'use strict';

  function all(selector, root) { return Array.prototype.slice.call((root || document).querySelectorAll(selector)); }
  function one(selector, root) { return (root || document).querySelector(selector); }
  function on(target, event, handler) { if (target) target.addEventListener(event, handler); }

  var isZh = (document.documentElement.lang || '').toLowerCase().indexOf('zh') === 0;
  var ROW_LABEL = isZh ? '显示 {n} / {total} 行' : 'Showing {n} of {total}';
  var NO_MATCH = isZh ? '没有匹配的结果' : 'No matches';
  var SHOW_ALL = isZh ? '查看全部结果' : 'Show all results';
  var LOADING = isZh ? '正在加载…' : 'Loading…';
  var INDEX_FAILED = isZh ? '搜索索引没有加载出来。' : 'The search index did not load.';
  var RETRY = isZh ? '重试' : 'Retry';
  var LIST_SEP = isZh ? '、' : ', ';
  var VERSIONS = isZh ? '{n} 个版本' : '{n} versions';

  /* ---- theme: follow the system unless the visitor picks one; the choice is remembered ---- */
  var doc = document.documentElement;  // not "root": further down that name is the site prefix
  var themeButton = one('#theme-toggle');
  if (themeButton) {
    var THEME_KEY = 'bnrr-theme';
    var THEME_ORDER = ['auto', 'light', 'dark'];
    var saved = doc.getAttribute('data-theme');
    var mode = THEME_ORDER.indexOf(saved) > 0 ? saved : 'auto';

    function paintTheme() {
      var word = themeButton.getAttribute('data-' + mode);
      themeButton.textContent = themeButton.getAttribute('data-theme-word') + ': ' + word;
      themeButton.setAttribute('aria-label', themeButton.getAttribute('data-aria').replace('{mode}', word));
      themeButton.setAttribute('data-mode', mode);
    }
    themeButton.addEventListener('click', function () {
      mode = THEME_ORDER[(THEME_ORDER.indexOf(mode) + 1) % THEME_ORDER.length];
      try {
        if (mode === 'auto') { localStorage.removeItem(THEME_KEY); } else { localStorage.setItem(THEME_KEY, mode); }
      } catch (error) { /* storage blocked: the choice lasts for this page only */ }
      if (mode === 'auto') { doc.removeAttribute('data-theme'); } else { doc.setAttribute('data-theme', mode); }
      paintTheme();
    });
    paintTheme();
  }

  /* ---- header ----
     The page's own script (in <head>) marks a narrow screen before the first paint; this keeps the mark true
     when the window changes and wires the menu button. --header-h is the header's height as it stands closed, so
     that anchors land below it whether the page carries a second navigation row or is seen on a phone. */
  var header = one('header.top');
  var menuButton = one('.menu-toggle');
  var narrow = window.matchMedia ? window.matchMedia('(max-width: 640px)') : null;

  function setMenu(open) {
    header.classList.toggle('open', open);
    menuButton.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  function measureHeader() {
    var wasOpen = header.classList.contains('open');
    if (wasOpen) header.classList.remove('open');  // the room is that of the header as it stands closed
    var height = Math.ceil(header.getBoundingClientRect().height);
    if (wasOpen) header.classList.add('open');
    doc.style.setProperty('--header-h', height + 'px');
  }
  /* A link with a fragment lands its target on load, before the header's height is known; with it known, put the
     target back below the header. A page come back to through history keeps the position the browser saved. */
  function landOnHash() {
    if (!location.hash) return;
    var navigations = performance.getEntriesByType ? performance.getEntriesByType('navigation') : [];
    if (navigations.length && navigations[0].type === 'back_forward') return;
    var id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (error) { id = location.hash.slice(1); }
    var target = document.getElementById(id);
    if (target) target.scrollIntoView();
  }
  if (header && narrow) {
    function syncHeader() {
      doc.classList.toggle('compact', narrow.matches);
      if (!narrow.matches && menuButton) setMenu(false);
      measureHeader();
    }
    if (menuButton) {
      on(menuButton, 'click', function () { setMenu(!header.classList.contains('open')); });
      on(document, 'click', function (event) {
        if (header.classList.contains('open') && !header.contains(event.target)) setMenu(false);
      });
      on(document, 'keydown', function (event) {
        if (event.key === 'Escape' && header.classList.contains('open')) { setMenu(false); menuButton.focus(); }
      });
    }
    if (narrow.addEventListener) on(narrow, 'change', syncHeader); else if (narrow.addListener) narrow.addListener(syncHeader);
    /* Once the layout and the fonts have settled the height may have moved: measure again, and only if it did,
       land the anchor once more (a visitor who has scrolled on by then is not pulled back for nothing). */
    function settle() {
      var before = doc.style.getPropertyValue('--header-h');
      measureHeader();
      if (doc.style.getPropertyValue('--header-h') !== before) landOnHash();
    }
    syncHeader();
    landOnHash();
    on(window, 'load', settle);
    on(window, 'resize', settle);
    if (document.fonts && document.fonts.ready && document.fonts.ready.then) document.fonts.ready.then(settle);
  }

  /* ---- the version-diff page: a button swaps the readable field names for the configs' own paths ---- */
  all('.raw-toggle').forEach(function (button) {
    var wrap = button.nextElementSibling;
    button.hidden = false;
    button.setAttribute('aria-pressed', 'false');
    on(button, 'click', function () {
      var raw = wrap.classList.toggle('show-raw');
      button.textContent = raw ? button.getAttribute('data-readable-label') : button.getAttribute('data-raw-label');
      button.setAttribute('aria-pressed', raw ? 'true' : 'false');
    });
  });

  /* ---- table filters: a row is shown when every active filter matches its data-* attributes ---- */
  all('[data-target]').forEach(function (bar) {
    var table = document.getElementById(bar.getAttribute('data-target'));
    if (!table) return;
    var rows = all('tbody tr', table);
    var inputs = all('[data-key]', bar);
    var count = one('[data-count]', bar);

    function apply() {
      var shown = 0;
      rows.forEach(function (row) {
        var ok = true;
        inputs.forEach(function (input) {
          var key = input.getAttribute('data-key');
          var value = (input.value || '').trim().toLowerCase();
          if (!value) return;
          var cell = (row.getAttribute('data-' + key) || '').toLowerCase();
          if (key === 'text') {
            if (cell.indexOf(value) === -1) ok = false;
          } else if (cell.split(' ').indexOf(value) === -1) {
            ok = false;
          }
        });
        row.hidden = !ok;
        if (ok) shown += 1;
      });
      if (count) count.textContent = ROW_LABEL.replace('{n}', shown).replace('{total}', rows.length);
      var more = one('[data-more-count]', bar);
      if (more) {  // how many of the filters behind the summary are on, so they are not forgotten while it is closed
        var on = all('.more-filters [data-key]', bar).filter(function (input) { return (input.value || '').trim() !== ''; }).length;
        more.textContent = on ? ' \u00b7 ' + on : '';
      }
    }

    inputs.forEach(function (input) {
      on(input, 'input', apply);
      on(input, 'change', apply);
    });
    var query = new URLSearchParams(window.location.search).get('q');
    var text = one('[data-key="text"]', bar);
    if (query && text) text.value = query;
    apply();
    /* A page come back to through history has its typed values put back by the browser, after this script ran
       and without any event: apply them again when the page is shown, a few times over while the restoration
       settles, and whenever someone reaches for the filters. */
    function applyAgain() { apply(); [0, 100, 400, 1200].forEach(function (delay) { setTimeout(apply, delay); }); }
    on(window, 'pageshow', applyAgain);
    on(bar, 'focusin', apply);
    on(bar, 'click', apply);
    on(document, 'visibilitychange', function () { if (!document.hidden) apply(); });
  });

  /* ---- name search over the per-language index ---- */
  var base = one('.search[data-base]');
  base = base ? base.getAttribute('data-base') : '';
  var rootBox = one('.search[data-root]');
  var root = rootBox ? rootBox.getAttribute('data-root') : '';  // site root prefix, shared by both languages

  var entries = null;      // loaded on first use: the index is large and most page views never search
  var loading = false;
  var failed = false;

  function loadIndex(done) {
    fetch(base + '/search-index.json')
      .then(function (response) { if (!response.ok) throw new Error(response.status); return response.json(); })
      .then(function (data) { done(data.entries || []); }, function () { done(null); });  // null: it did not load
  }
  /* Makes sure the index is there, then calls `after`; a failed load is reported through `failed` and is tried
     again on the next use, so a visitor is never left with "no results" for a search that could not run. */
  function ensureIndex(after) {
    if (entries !== null) { after(); return; }
    if (loading) return;
    loading = true;
    failed = false;
    loadIndex(function (loaded) {
      loading = false;
      if (loaded === null) failed = true; else entries = loaded;
      after();
    });
  }

  var KIND_RANK = { unit: 0, ability: 1, status: 2, building: 3, encounter: 4, boss_strike: 5, mission: 6, spawn_table: 7 };

  var KIND_LABELS = {};
  var kindSource = one('[data-kind-labels]');
  if (kindSource) {
    try { KIND_LABELS = JSON.parse(kindSource.getAttribute('data-kind-labels') || '{}'); } catch (error) { KIND_LABELS = {}; }
  }

  function idOf(term) {
    var match = term.match(/^#?(\d+)$/);
    return match ? Number(match[1]) : null;
  }
  function hasId(entry, id) {
    return entry.i === id || !!(entry.ids && entry.ids.indexOf(id) !== -1);  // several versions share one entry
  }
  /* How well an entry matches: the lower the better, null for no match. A query that is an id ("525" or "#525")
     is surest; then the entry's full name, a name that starts with the query, one that contains it; the same in
     the other language comes last. */
  function score(entry, query, terms) {
    var title = entry.t.toLowerCase();
    var alt = entry.a.toLowerCase();
    var every = terms.every(function (term) {
      var id = idOf(term);
      return title.indexOf(term) !== -1 || alt.indexOf(term) !== -1 || (id !== null && hasId(entry, id));
    });
    if (!every) return null;
    var id = idOf(query);
    if (id !== null && hasId(entry, id)) return 0;
    if (title === query) return 1;
    if (alt === query) return 2;
    if (title.indexOf(query) === 0) return 3;
    if (title.indexOf(query) !== -1) return 4;
    return alt.indexOf(query) !== -1 ? 5 : 6;
  }
  function matches(entries, query) {
    var text = query.trim().toLowerCase();
    var terms = text.split(/\s+/).filter(Boolean);
    if (!terms.length) return [];
    var found = [];
    entries.forEach(function (entry) {
      var rank = score(entry, text, terms);
      if (rank !== null) found.push({ entry: entry, rank: rank });
    });
    // The best matches first; among equals units before other kinds, then by id
    return found.sort(function (a, b) {
      return a.rank - b.rank || (KIND_RANK[a.entry.k] ?? 9) - (KIND_RANK[b.entry.k] ?? 9) || a.entry.i - b.entry.i;
    }).map(function (item) { return item.entry; });
  }

  function retryButton(onRetry) {
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'retry';
    button.textContent = RETRY;
    button.addEventListener('click', onRetry);
    return button;
  }

  function resultLink(entry, query) {
    var li = document.createElement('li');
    var link = document.createElement('a');
    link.href = base + entry.u;
    var byId = query && query.trim().match(/^#?(\d+)$/);
    if (byId && entry.ids && entry.ids.length > 1 && entry.ids.indexOf(Number(byId[1])) !== -1) link.href += '#v' + byId[1];
    var title = document.createElement('span');
    title.className = 'title';
    if (entry.ic) {  // icons live at the site root, not under the language prefix
      var image = document.createElement('img');
      image.className = 'icon icon-s';
      image.src = root + '/' + entry.ic;
      image.alt = '';
      image.loading = 'lazy';
      title.appendChild(image);
    }
    title.appendChild(document.createTextNode(entry.t));
    link.appendChild(title);
    var kind = document.createElement('span');
    kind.className = 'kind';
    kind.textContent = (KIND_LABELS[entry.k] || entry.k) + ' ' + idText(entry);
    li.appendChild(link);
    li.appendChild(kind);
    return li;
  }
  /* Which ids stand behind an entry: the id itself, the ids when a few versions share a name, else how many. */
  function idText(entry) {
    var ids = entry.ids && entry.ids.length > 1 ? entry.ids.slice().sort(function (a, b) { return a - b; }) : null;
    if (!ids) return '#' + entry.i;
    return ids.length > 3 ? VERSIONS.replace('{n}', ids.length) : '#' + ids.join(LIST_SEP + '#');
  }

  var input = one('#search-input');
  var dropdown = one('#search-results');
  if (input && dropdown) {
    function close() { dropdown.hidden = true; }

    function render() {
      var query = input.value.trim();
      if (!query) { close(); return; }
      dropdown.innerHTML = '';
      if (entries === null) {  // still loading, or it did not load: then a way to try again
        var state = document.createElement('li');
        state.className = 'state' + (failed ? ' failed' : '');
        state.appendChild(document.createTextNode(failed ? INDEX_FAILED + ' ' : LOADING));
        if (failed) state.appendChild(retryButton(function () { ensureIndex(render); }));
        dropdown.appendChild(state);
      } else {
        var found = matches(entries, query).slice(0, 12);
        if (!found.length) {
          var empty = document.createElement('li');
          empty.className = 'state';
          empty.textContent = NO_MATCH;
          dropdown.appendChild(empty);
        } else {
          found.forEach(function (entry) { dropdown.appendChild(resultLink(entry, query)); });
          var more = document.createElement('li');
          var moreLink = document.createElement('a');
          moreLink.href = base + '/search/?q=' + encodeURIComponent(query);
          moreLink.textContent = SHOW_ALL;
          more.appendChild(moreLink);
          dropdown.appendChild(more);
        }
      }
      dropdown.hidden = false;
    }

    input.addEventListener('focus', function () { ensureIndex(render); });
    input.addEventListener('input', function () { ensureIndex(render); });
    input.addEventListener('keydown', function (event) {
      if (event.key === 'Enter') {
        window.location.href = base + '/search/?q=' + encodeURIComponent(input.value.trim());
      } else if (event.key === 'Escape') {
        close();
      }
    });
    document.addEventListener('click', function (event) {
      if (!one('.search').contains(event.target)) close();
    });
  }

  var pageResults = one('#search-page-results');
  if (pageResults) {
    var pageQuery = new URLSearchParams(window.location.search).get('q') || '';
    var heading = one('#search-heading');
    var caption = one('#search-query');
    var error = one('#search-error');
    if (heading) heading.textContent = isZh ? '搜索' : 'Search';
    function show() {
      if (entries === null) {  // "no results" is said only of a search that ran
        pageResults.innerHTML = '';
        if (caption) caption.textContent = '';
        if (error) error.hidden = false;
        return;
      }
      if (error) error.hidden = true;
      var found = matches(entries, pageQuery);
      if (caption) {
        caption.textContent = isZh ? '“' + pageQuery + '”：' + found.length + ' 条结果'
                                   : found.length + ' results for “' + pageQuery + '”';
      }
      pageResults.innerHTML = '';
      found.forEach(function (entry) { pageResults.appendChild(resultLink(entry, pageQuery)); });
      if (!found.length) {
        var empty = document.createElement('li');
        empty.className = 'state';
        empty.textContent = NO_MATCH;
        pageResults.appendChild(empty);
      }
    }
    on(one('#search-retry'), 'click', function () { ensureIndex(show); });
    ensureIndex(show);
  }
})();
