/* Battle Nations database — table filters and client-side name search. No dependencies. */
(function () {
  'use strict';

  function all(selector, root) { return Array.prototype.slice.call((root || document).querySelectorAll(selector)); }
  function one(selector, root) { return (root || document).querySelector(selector); }

  var isZh = (document.documentElement.lang || '').toLowerCase().indexOf('zh') === 0;
  var ROW_LABEL = isZh ? '显示 {n} / {total} 行' : 'Showing {n} of {total}';
  var NO_MATCH = isZh ? '没有匹配的结果' : 'No matches';
  var SHOW_ALL = isZh ? '查看全部结果' : 'Show all results';

  /* ---- theme: follow the system unless the visitor picks one; the choice is remembered ---- */
  var docEl = document.documentElement;  // not "root": further down that name is the site prefix
  var themeButton = one('#theme-toggle');
  if (themeButton) {
    var THEME_KEY = 'bnrr-theme';
    var THEME_ORDER = ['auto', 'light', 'dark'];
    var saved = docEl.getAttribute('data-theme');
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
      if (mode === 'auto') { docEl.removeAttribute('data-theme'); } else { docEl.setAttribute('data-theme', mode); }
      paintTheme();
    });
    paintTheme();
  }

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
    }

    inputs.forEach(function (input) { input.addEventListener('input', apply); });
    var query = new URLSearchParams(window.location.search).get('q');
    var text = one('[data-key="text"]', bar);
    if (query && text) text.value = query;
    apply();
  });

  /* ---- name search over the per-language index (substring match on both languages) ---- */
  var base = one('.search[data-base]');
  base = base ? base.getAttribute('data-base') : '';
  var rootBox = one('.search[data-root]');
  var root = rootBox ? rootBox.getAttribute('data-root') : '';  // site root prefix, shared by both languages

  function loadIndex(done) {
    fetch(base + '/search-index.json')
      .then(function (response) { return response.json(); })
      .then(function (data) { done(data.entries || []); })
      .catch(function () { done([]); });
  }

  var KIND_RANK = { unit: 0, ability: 1, status: 2, building: 3, encounter: 4, boss_strike: 5, mission: 6, spawn_table: 7 };

  function matches(entries, query) {
    var terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!terms.length) return [];
    var found = entries.filter(function (entry) {
      var title = entry.t.toLowerCase();
      var alt = entry.a.toLowerCase();
      return terms.every(function (term) {
        // "#299" finds the unit with that id, also when several versions share one index entry
        return title.indexOf(term) !== -1 || alt.indexOf(term) !== -1 || term === '#' + entry.i
          || (term.charAt(0) === '#' && !!entry.ids && entry.ids.indexOf(Number(term.slice(1))) !== -1);
      });
    });
    // Units first, then other kinds; a hit in the shown title outranks a hit in the other language.
    return found.sort(function (a, b) {
      var byKind = (KIND_RANK[a.k] ?? 9) - (KIND_RANK[b.k] ?? 9);
      if (byKind) return byKind;
      var aTitle = a.t.toLowerCase().indexOf(terms[0]) !== -1 ? 0 : 1;
      var bTitle = b.t.toLowerCase().indexOf(terms[0]) !== -1 ? 0 : 1;
      return aTitle - bTitle || a.i - b.i;
    });
  }

  var KIND_LABELS = {};
  var kindSource = one('#search-page-results[data-kind-labels]');
  if (kindSource) {
    try { KIND_LABELS = JSON.parse(kindSource.getAttribute('data-kind-labels') || '{}'); } catch (error) { KIND_LABELS = {}; }
  }

  function resultLink(entry, query) {
    var li = document.createElement('li');
    var link = document.createElement('a');
    link.href = base + entry.u;
    var byId = query && query.trim().match(/^#(\d+)$/);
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
    var ids = entry.ids && entry.ids.length > 1 ? '#' + Math.min.apply(null, entry.ids) + '–#' + Math.max.apply(null, entry.ids) : '#' + entry.i;
    kind.textContent = (KIND_LABELS[entry.k] || entry.k) + ' ' + ids;
    li.appendChild(link);
    li.appendChild(kind);
    return li;
  }

  var input = one('#search-input');
  var dropdown = one('#search-results');
  if (input && dropdown) {
    var entries = null;      // loaded on first use: the index is large and most page views never search
    var loading = false;

    function ensureIndex() {
      if (entries !== null || loading) return;
      loading = true;
      loadIndex(function (loaded) {
        entries = loaded;
        loading = false;
        render();
      });
    }

    function close() { dropdown.hidden = true; }

    function render() {
      var query = input.value.trim();
      if (!query || entries === null) { close(); return; }
      var found = matches(entries, query).slice(0, 12);
      dropdown.innerHTML = '';
      if (!found.length) {
        var empty = document.createElement('li');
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
      dropdown.hidden = false;
    }

    input.addEventListener('focus', function () { ensureIndex(); render(); });
    input.addEventListener('input', function () { ensureIndex(); render(); });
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
    if (heading) heading.textContent = isZh ? '搜索' : 'Search';
    loadIndex(function (loaded) {
      var found = matches(loaded, pageQuery);
      if (caption) {
        caption.textContent = isZh ? '“' + pageQuery + '”：' + found.length + ' 条结果'
                                   : found.length + ' results for “' + pageQuery + '”';
      }
      found.forEach(function (entry) { pageResults.appendChild(resultLink(entry, pageQuery)); });
      if (!found.length) {
        var empty = document.createElement('li');
        empty.textContent = NO_MATCH;
        pageResults.appendChild(empty);
      }
    });
  }
})();
