/* Battle Nations database — the interactive battlefield on unit pages and the lineup sandbox. No dependencies.
   Geometry follows the game's configs: each side has three rows of cells, row 0 being the front row and the
   back row holding only its three middle cells; a cell is (side, row, col). Absolute rows 0..5 run from the
   enemy's back row (the top of the picture) to ours. An ability's tiles keep the config's (x, y): x counts
   columns from the origin cell, y counts rows away from the attacker.
   attack() restates battle.coverage in bnrr/site/battle.py statement by statement; a test runs both over every
   ability and every cell, so a change here goes with a change there. */
(function () {
  'use strict';

  var isZh = typeof document !== 'undefined' && (document.documentElement.lang || '').toLowerCase().indexOf('zh') === 0;
  var T = isZh ? {
    rankShort: 'R{n}', waveUnlabelled: '未标注波次', waveAll: '全部单位',
    idle: '拖动或点击单位换位置；拖动或点击落点换目标格。',
    idleEnemy: '这是敌方单位：它站在上方，面朝下方的己方。拖动或点击可换位置、换落点。',
    move: '点击同一侧的一个格子，把单位移过去', aim: '点击一个能打到的格子作为落点',
    unlockAt: 'R{n} 解锁', switched: '当前 {rank} 用不了“{name}”（{need}），图中改为“{shown}”。',
    backFacing: '后向攻击没有行列位置，不随站位变化。下面是它各格之间的相对位置；配置没有说明它相对哪一格摆放。',
    backFacingBare: '后向攻击没有行列位置，不随站位变化；配置里也没有给出它的格子。',
    shownUnit: '图中显示的是 {name} #{id}；页面其余内容仍是 #{page}。',
    pick: '先选一个单位，再点格子放置。', place: '已选中 {name}，点一个空格子放置（任意一方）。',
    remove: '移除', clear: '清空双方', waveN: '第 {n} 波', copied: '链接已复制', copyFailed: '无法自动复制，请手动复制下面的链接。',
    level: '遭遇等级 {n}', slots: '己方最多 {n} 个单位',
    none: '无', own: '己方', enemy: '敌方', select: '点击场上单位查看或调整', custom: '自定义', hp: '生命', armor: '装甲',
    noMatch: '没有匹配的结果', searchUnits: '搜索单位名称或编号…', searchEncounters: '搜索遭遇名称…', pickEncounter: '载入预设的敌方阵容（按波次）',
    share: '复制分享链接', loaded: '已载入 {name}', rank: '军阶', abilities: '技能', rowBack: '后排', rowMid: '中排', rowFront: '前排',
    field: '战场', splash: '溅射', column: '第 {n} 列', inReach: '能打到', tooClose: '太近，打不到', damaged: '受到伤害', landing: '落点',
    loadFailed: '沙盘的数据没有加载出来。', retry: '重试'
  } : {
    rankShort: 'R{n}', waveUnlabelled: 'No wave number', waveAll: 'All units',
    idle: 'Drag or click the unit to move it; drag or click the landing cell to aim.',
    idleEnemy: 'An enemy unit: it stands on the top side, facing the player\'s side below. Drag or click to move it or the landing cell.',
    move: 'Click a cell on the same side to move the unit there', aim: 'Click a cell in reach as the landing cell',
    unlockAt: 'unlocks at R{n}', switched: 'At {rank}, {name} is locked ({need}); the picture shows {shown}.',
    backFacing: 'A back-facing attack has no rows and does not move with the unit. The shape below is how its cells lie relative to each other; the configs do not say which cell it is placed against.',
    backFacingBare: 'A back-facing attack has no rows and does not move with the unit; its configs list no cells.',
    shownUnit: 'The picture shows {name} #{id}; the rest of the page is still #{page}.',
    pick: 'Pick a unit first, then click a cell.', place: '{name} picked: click an empty cell on either side to place it.',
    remove: 'Remove', clear: 'Clear both sides', waveN: 'Wave {n}', copied: 'Link copied', copyFailed: 'Could not copy automatically; copy the link below by hand.',
    level: 'Encounter level {n}', slots: 'At most {n} units on your side',
    none: 'none', own: 'Yours', enemy: 'Enemy', select: 'Click a placed unit to inspect or adjust it', custom: 'Custom', hp: 'HP', armor: 'Armor',
    noMatch: 'No matches', searchUnits: 'Search units by name or id…', searchEncounters: 'Search encounters…', pickEncounter: 'Load a preset enemy lineup (wave by wave)',
    share: 'Copy a link to these lineups', loaded: 'Loaded {name}', rank: 'Rank', abilities: 'Abilities', rowBack: 'Back', rowMid: 'Middle', rowFront: 'Front',
    field: 'Battlefield', splash: 'Splash', column: 'column {n}', inReach: 'in reach', tooClose: 'too close', damaged: 'damaged', landing: 'landing cell',
    loadFailed: 'The sandbox data did not load.', retry: 'Retry'
  };

  function all(selector, root) { return Array.prototype.slice.call((root || document).querySelectorAll(selector)); }
  function one(selector, root) { return (root || document).querySelector(selector); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function fmt(text, args) { return String(text == null ? '' : text).replace(/\{(\w+)\}/g, function (_, k) { return args && args[k] != null ? args[k] : ''; }); }
  function byId(list, id) { for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i]; return null; }

  // ---- geometry: the same statements as battle.coverage in bnrr/site/battle.py
  function sideOf(R) { return R < 3 ? 'enemy' : 'own'; }
  function rowIndex(R) { return R < 3 ? 2 - R : R - 3; }           // 0 = the side's front row
  function absRow(side, row) { return side === 'own' ? 3 + row : 2 - row; }
  function other(side) { return side === 'own' ? 'enemy' : 'own'; }
  function usable(grid, R, col) { return grid[rowIndex(R)][col] === 1; }
  function onField(R, col, grid) { return R >= 0 && R <= 5 && col >= 0 && col < 5 && usable(grid, R, col); }

  /* What an attack covers from a cell: the opponent's rows in reach and inside the minimum range, the cells a
     hit damages (with their share, or their weight for a random drop) and where it lands. A fixed area lies
     where it lies relative to the attacker; a target-centred one lands on `landing` ({R, col} among the
     opponent's cells) when that row is in reach. An attacking enemy is turned around with its facing. */
  function attack(ability, unitR, unitCol, landing, grid) {
    var side = sideOf(unitR), foe = other(side), fixed = ability.type === 1, r, R, i, t;
    var out = {reach: {}, near: {}, hits: {}, landing: null, inset: false, clipped: 0, numbers: null, fixed: fixed, back: ability.dir === 2};
    if (out.back || ability.min == null || ability.max == null) return out;
    for (r = 0; r < 3; r++) {
      var d = rowIndex(unitR) + r + 1;
      R = absRow(foe, r);
      if (d >= ability.min && d <= ability.max) out.reach[R] = true; else if (d < ability.min) out.near[R] = true;
    }
    var rows = Object.keys(out.reach).map(Number);
    if (!rows.length && !fixed) return out;
    var originR = unitR, originCol = unitCol;
    if (!fixed) {
      var nearest = rows.reduce(function (a, b) {  // nearest the opponent's middle row, its front row before its back row on a tie
        var ka = Math.abs(rowIndex(a) - 1) * 2 + (rowIndex(a) === 0 ? 0 : 1), kb = Math.abs(rowIndex(b) - 1) * 2 + (rowIndex(b) === 0 ? 0 : 1);
        return ka <= kb ? a : b;
      });
      var aimed = landing && out.reach[landing.R] && onField(landing.R, landing.col, grid) ? landing : null;
      originR = aimed ? aimed.R : nearest;
      originCol = aimed ? aimed.col : 2;
      out.landing = [originR, originCol];
    }
    var turn = side === 'own' ? 1 : -1;  // rows grow away from an attacker on our side, the other way for an enemy
    function put(y, x, pct, weight, target) {
      var R2 = originR + turn * y, c = originCol + turn * x;
      if (!onField(R2, c, grid) || sideOf(R2) !== foe) { out.clipped += 1; return; }
      var key = R2 + ':' + c;
      if (!out.hits[key] || target) out.hits[key] = {pct: pct == null ? 100 : pct, weight: weight == null ? null : weight, target: !!target};
    }
    var tiles = ability.tiles || [], splash = ability.splash || [];
    if (!fixed && tiles.length <= 1) {  // one target cell (or none): the hit lands there and its splash spreads around it
      put(0, 0, 100, null, true);
      for (i = 0; i < tiles.length; i++) { t = tiles[i]; if (t[0] !== 0 || t[1] !== 0) put(t[1], t[0], t[2], t[3], false); }
      for (i = 0; i < splash.length; i++) { t = splash[i]; if (t[0] !== 0 || t[1] !== 0) put(t[1], t[0], t[2], null, false); }
    } else {  // a spread of cells, or a fixed area: drawn where it lies
      for (i = 0; i < tiles.length; i++) { t = tiles[i]; put(t[1], t[0], t[2], t[3], !fixed && t[0] === 0 && t[1] === 0); }
      out.inset = splash.length > 1;
    }
    var hits = Object.keys(out.hits).map(function (k) { return out.hits[k]; });
    out.numbers = hits.some(function (h) { return h.weight != null; }) ? 'weight'
      : hits.some(function (h) { return h.pct !== 100; }) ? 'pct' : (hits.length ? 'uniform' : null);
    return out;
  }

  // ---- numbers, icons and the rank a skill needs
  function weaponOf(unit, abilityId) {
    for (var i = 0; i < unit.weapons.length; i++) {
      if (unit.weapons[i].abilities.indexOf(abilityId) >= 0 || unit.weapons[i].pvp.indexOf(abilityId) >= 0) return unit.weapons[i];
    }
    return unit.weapons[0];
  }
  function scaled(v, pct) { return Math.round(v * pct / 100); }  // the game shows whole numbers too
  function damageText(unit, ability, pct) {
    var w = weaponOf(unit, ability.id), s = w && w.stats;
    if (!s || s.base_damage_min == null) return null;
    var lo = scaled(s.base_damage_min, pct), hi = scaled(s.base_damage_max, pct);
    return lo === hi ? String(lo) : lo + '–' + hi;
  }
  function cellText(unit, ability, hit, showDmg, showPct) {
    var dmg = damageText(unit, ability, hit.pct);  // the weapon's configured damage times the cell's share
    var share = hit.weight != null ? String(hit.weight) : (hit.pct === 100 ? null : hit.pct + '%');
    var main = null, sub = null;
    if (showDmg && dmg != null) { main = dmg; if (showPct && share != null) sub = share; }
    else if (showPct && share != null) main = share;
    return {main: main, sub: sub};
  }
  function shortName(name) { return /[\u3400-\u9fff]/.test(name) ? name.slice(0, 2) : name.slice(0, 3); }
  /* The picture of a unit on the field: its icon, or the first characters of its name where the game ships none. */
  function unitEl(unit, prefix, size) {
    if (!unit) return null;
    if (!unit.icon) return el('span', 'no-icon', shortName(unit.name));
    var img = document.createElement('img');
    img.src = prefix + '/' + unit.icon; img.width = size || 28; img.height = size || 28; img.alt = unit.name; img.draggable = false; img.loading = 'eager';
    return img;
  }
  function abilitiesOf(data, unit) { return unit.abilities.map(function (id) { return data.abilities[id]; }).filter(Boolean); }
  function isUnlocked(unit, abilityId, rank) { return (unit.unlocks[abilityId] || 1) <= rank; }
  /* The ability to show: the chosen one while the rank has it, else the first one the rank has. Both pages
     ask this one question, so the unit page and the sandbox cannot disagree about a locked skill. */
  function shownAbility(abilities, unit, wantedId, rank) {
    var wanted = byId(abilities, wantedId);
    if (wanted && isUnlocked(unit, wanted.id, rank)) return wanted;
    for (var i = 0; i < abilities.length; i++) if (isUnlocked(unit, abilities[i].id, rank)) return abilities[i];
    return abilities[0] || null;
  }
  function abilityChip(a, unit, rank, active, onPick) {
    var need = unit.unlocks[a.id] || 1, locked = !isUnlocked(unit, a.id, rank);
    var b = el('button', 'chip' + (active ? ' active' : '') + (locked ? ' locked' : ''), a.name + (locked ? ' · ' + fmt(T.unlockAt, {n: need}) : ''));
    b.type = 'button'; b.disabled = locked;  // a locked skill cannot be picked; the chip says when it comes
    if (!locked) b.addEventListener('click', onPick);
    return b;
  }
  /* A bare tile shape: the landing cell red, the rest amber; a share below 100% (or a weight) is printed, as on
     the server-drawn shape. */
  function tileGrid(tiles, attacker, ability, showPct, showDmg) {
    var wrap = el('div', 'board shape'), table = el('table', 'board-grid');
    var xs = tiles.map(function (s) { return s[0]; }), ys = tiles.map(function (s) { return s[1]; });
    var x0 = Math.min.apply(null, xs.concat([0])), x1 = Math.max.apply(null, xs.concat([0])), y0 = Math.min.apply(null, ys.concat([0])), y1 = Math.max.apply(null, ys.concat([0]));
    var numbers = tiles.some(function (s) { return s[3] != null; }) ? 'weight'
      : tiles.some(function (s) { return (s[2] == null ? 100 : s[2]) !== 100; }) ? 'pct' : null;
    for (var y = y0; y <= y1; y++) {
      var tr = el('tr');
      for (var x = x0; x <= x1; x++) {
        var s = null;
        for (var i = 0; i < tiles.length; i++) if (tiles[i][0] === x && tiles[i][1] === y) s = tiles[i];
        var td = el('td', 'tile-cell ' + (!s ? 'empty' : (x === 0 && y === 0 ? 'target' : 'hit')));
        if (s && numbers === 'weight') td.appendChild(el('b', null, String(s[3])));
        else if (s && numbers === 'pct') {
          var text = cellText(attacker, ability, {pct: s[2] == null ? 100 : s[2], weight: null}, showDmg, showPct);
          if (text.main != null) td.appendChild(el('b', null, text.main));
        }
        tr.appendChild(td);
      }
      table.appendChild(tr);
    }
    wrap.appendChild(table);
    return wrap;
  }

  // ---- the field: six rows of five cells (cells that do not exist stay blank), drawn from a view object.
  // A cell answers to a click (and to Enter), to a drag once the pointer has really moved, and to the arrow keys.
  function Field(container, prefix, keyEl) {
    var self = this;
    this.container = container; this.prefix = prefix; this.grid = null; this.press = null; this.drag = null; this.dropped = false;
    this.onClick = null; this.onDrop = null; this.targets = null; this.focus = null; this.key = keyEl;
    this.table = el('table', 'field-grid'); this.table.setAttribute('role', 'grid'); this.table.setAttribute('aria-label', T.field);
    this.shape = el('div', 'field-shape'); this.inset = el('div', 'splash-inset');
    container.innerHTML = ''; container.appendChild(this.table); container.appendChild(this.shape); container.appendChild(this.inset);
    this.table.addEventListener('click', function (ev) {
      var td = self.cellAt(ev.target);
      if (!td || td.R == null) return;
      if (self.dropped) { self.dropped = false; return; }  // the click that follows a drag-and-drop is not a tap
      self.onClick(sideOf(td.R), rowIndex(td.R), td.col);
    });
    // Pressing on something movable may become a drag; until the pointer has moved a few pixels it is a click
    // (the click event that follows the release does the work).
    this.table.addEventListener('pointerdown', function (ev) {
      if (ev.button !== 0) return;
      self.dropped = false;
      var td = self.cellAt(ev.target);
      if (!td || !td.movable) return;
      self.press = {mode: td.movable, x: ev.clientX, y: ev.clientY};
    });
    this.table.addEventListener('pointermove', function (ev) {
      if (!self.press && !self.drag) return;
      if (self.press) {
        if (Math.abs(ev.clientX - self.press.x) + Math.abs(ev.clientY - self.press.y) < 6) return;
        self.drag = {mode: self.press.mode}; self.press = null;
        try { self.table.setPointerCapture(ev.pointerId); } catch (e) { /* older browsers */ }
      }
      self.hover(tdAtPoint(ev.clientX, ev.clientY, self));
    });
    this.table.addEventListener('pointerup', function (ev) {
      self.press = null;
      if (!self.drag) return;
      var drag = self.drag; self.drag = null;
      var td = tdAtPoint(ev.clientX, ev.clientY, self);
      self.hover(null);
      if (td && td.targetKinds && td.targetKinds[drag.mode]) { self.dropped = true; self.onDrop(drag.mode, sideOf(td.R), rowIndex(td.R), td.col); }
    });
    this.table.addEventListener('pointercancel', function () { self.press = null; self.drag = null; self.hover(null); });
    this.table.addEventListener('focusin', function (ev) {
      var td = self.cellAt(ev.target);
      if (td && td.R != null) { self.focus = {R: td.R, col: td.col}; self.paintTabindex(); }
    });
    this.table.addEventListener('keydown', function (ev) {
      var td = self.cellAt(ev.target);
      if (!td || td.R == null) return;
      if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); if (!ev.repeat) self.onClick(sideOf(td.R), rowIndex(td.R), td.col); return; }
      var step = ev.key === 'ArrowLeft' ? [0, -1] : ev.key === 'ArrowRight' ? [0, 1] : ev.key === 'ArrowUp' ? [-1, 0] : ev.key === 'ArrowDown' ? [1, 0]
        : ev.key === 'Home' ? [0, -1] : ev.key === 'End' ? [0, 1] : null;
      if (!step) return;
      ev.preventDefault();
      var R, col;
      if (ev.key === 'Home' || ev.key === 'End') {  // to the first or last cell of the row, past the corners that do not exist
        R = td.R; col = step[1] < 0 ? 0 : 4;
        while (col >= 0 && col <= 4 && !usable(self.grid, R, col)) col -= step[1];
      } else {
        R = td.R + step[0]; col = td.col + step[1];
      }
      if (!onField(R, col, self.grid)) return;
      self.focus = {R: R, col: col}; self.paintTabindex();
      var next = self.tdAt(R, col);
      if (next) next.focus();
    });
  }
  function tdAtPoint(x, y, field) { return field.cellAt(document.elementFromPoint(x, y)); }
  Field.prototype.cellAt = function (node) {
    while (node && node !== this.table && !(node.tagName === 'TD' && node.R != null)) node = node.parentNode;
    return node && node !== this.table ? node : null;
  };
  Field.prototype.tdAt = function (R, col) {
    var tds = all('td.cell', this.table);
    for (var i = 0; i < tds.length; i++) if (tds[i].R === R && tds[i].col === col) return tds[i];
    return null;
  };
  Field.prototype.hover = function (td) {
    all('.hover', this.table).forEach(function (c) { c.className = c.className.replace(' hover', ''); });
    if (td) td.className += ' hover';
  };
  Field.prototype.paintTabindex = function () {  // one cell in the tab order (the last one focused), the rest by arrow keys
    var focus = this.focus;
    all('td.cell:not(.void)', this.table).forEach(function (td) { td.tabIndex = focus && td.R === focus.R && td.col === focus.col ? 0 : -1; });
  };
  Field.prototype.addKey = function (kind, label) {
    if (!label || !this.key) return;
    var item = el('span', 'key-item');
    item.appendChild(el('i', 'swatch ' + kind));
    item.appendChild(document.createTextNode(label));
    this.key.appendChild(item);
  };
  /* view = {grid, cover, ability, attacker, showPct, showDmg, key, units: [{side, row, col, unit, rank, selected, movable}],
             landing: [R, col] | null, landingMovable, targets: function(side, row, col) -> {move, aim} (where a drop counts),
             dropOk: function(side, row, col) (what to mark as a destination now), sideNames: {own, enemy},
             rowNames: [front, mid, back], focus: {R, col} (where the keyboard starts)} */
  Field.prototype.render = function (view) {
    var self = this, d, R, col;
    this.grid = view.grid; this.targets = view.targets || null;
    var cover = view.cover, tiles = (view.ability && view.ability.tiles) || [];
    var back = !!(cover && cover.back && tiles.length), key = view.key || {};  // back-facing with a shape: the shape alone
    var refocus = this.table.contains(document.activeElement);
    this.table.hidden = back; this.shape.hidden = !back;
    this.table.innerHTML = ''; this.shape.innerHTML = ''; this.inset.innerHTML = '';
    if (this.key) this.key.innerHTML = '';
    if (back) {  // no rows to place it on: the shape alone
      this.shape.appendChild(tileGrid(tiles, view.attacker, view.ability, view.showPct, view.showDmg));
      this.addKey('hit', key.hit);
      if (tiles.some(function (t) { return t[0] === 0 && t[1] === 0; })) this.addKey('target', key.target);
      return;
    }
    if (!this.focus || !onField(this.focus.R, this.focus.col, this.grid)) {  // the keyboard starts on the unit's own cell
      this.focus = view.focus && onField(view.focus.R, view.focus.col, this.grid) ? view.focus : {R: 3, col: 2};
    }
    var unitsByCell = {};
    (view.units || []).forEach(function (u) { unitsByCell[absRow(u.side, u.row) + ':' + u.col] = u; });
    var drawn = {range: false, near: false, target: false, hit: false, number: false};
    for (d = 0; d < 6; d++) {
      R = d;
      if (d === 3) { var fl = el('tr', 'frontline'); fl.appendChild(el('td')); fl.firstChild.setAttribute('colspan', '6'); this.table.appendChild(fl); }
      var side = sideOf(R), name = view.rowNames[rowIndex(R)], sideName = side === 'own' ? view.sideNames.own : view.sideNames.enemy;
      var tr = el('tr', side);
      for (col = 0; col < 5; col++) {
        var td = el('td', 'cell ' + side);
        td.R = R; td.col = col; td.movable = null; td.setAttribute('data-cell', R + ':' + col);
        if (!usable(this.grid, R, col)) { td.className += ' void'; tr.appendChild(td); continue; }  // a corner the game never uses
        td.setAttribute('role', 'gridcell');
        td.targetKinds = this.targets ? this.targets(side, rowIndex(R), col) : null;
        var words = [sideName, name, fmt(T.column, {n: col + 1})], hit = cover ? cover.hits[R + ':' + col] : null;
        if (cover) {
          if (cover.reach[R]) { td.className += ' range'; drawn.range = true; words.push(T.inReach); }
          if (cover.near[R]) { td.className += ' near'; drawn.near = true; words.push(T.tooClose); }
          if (hit) {
            td.className += ' hit' + (hit.target ? ' target' : '');
            var text = cellText(view.attacker, view.ability, hit, view.showDmg, view.showPct);
            if (text.main != null) { td.appendChild(el('b', null, text.main)); drawn.number = true; }
            if (text.sub != null) { td.appendChild(el('small', null, text.sub)); td.title = (text.main != null ? text.main + ' ' : '') + text.sub; }
            drawn.hit = true; drawn.target = drawn.target || hit.target;
            words.push(hit.target ? T.landing : T.damaged, text.main != null ? text.main + (text.sub != null ? ' ' + text.sub : '') : '');
          }
        }
        var u = unitsByCell[R + ':' + col];
        if (u) {
          td.className += ' unit' + (u.selected ? ' selected' : '');
          if (u.movable) { td.className += ' movable'; td.movable = 'move'; }
          var piece = unitEl(u.unit, this.prefix, 28);
          if (piece) td.appendChild(piece);
          if (u.rank && u.rank > 1) td.appendChild(el('small', 'rank-badge', fmt(T.rankShort, {n: u.rank})));
          words.push(u.unit.name + (u.rank && u.rank > 1 ? ' ' + fmt(T.rankShort, {n: u.rank}) : ''));
        }
        if (cover && cover.landing && cover.landing[0] === R && cover.landing[1] === col && !cover.fixed) {
          td.className += ' landing';
          if (view.landingMovable) { td.className += ' movable'; td.movable = td.movable || 'aim'; }
          if (!hit) td.appendChild(el('span', 'landing-mark', '◎'));
        }
        if (view.dropOk && view.dropOk(side, rowIndex(R), col)) td.className += ' drop-ok';
        td.setAttribute('aria-label', words.filter(Boolean).join(isZh ? '，' : ', '));
        tr.appendChild(td);
      }
      var label = el('td', 'rowlabel', sideName + ' ' + name);
      label.setAttribute('role', 'rowheader');
      tr.appendChild(label);
      this.table.appendChild(tr);
    }
    if (cover) {  // one line of key, naming only what the picture shows
      if (drawn.range) this.addKey('range', key.range);
      if (drawn.near) this.addKey('near', key.near);
      if (drawn.hit) {
        this.addKey('hit', cover.numbers === 'weight' ? key.weight
          : drawn.number ? (view.showPct && cover.numbers === 'pct' ? key.numbers_dmg_pct : key.numbers_dmg)
          : (view.showPct && cover.numbers === 'pct') ? key.numbers_pct : key.hit);
      }
      if (drawn.target) this.addKey('target', key.target);
      if (cover.clipped) this.addKey('clipped', fmt(key.clipped, {n: cover.clipped}));
      if (cover.inset) {  // how the splashes of several cells add up is not in the configs: a picture beside the field
        this.inset.appendChild(el('span', 'inset-title', T.splash));
        this.inset.appendChild(tileGrid(view.ability.splash || [], view.attacker, view.ability, view.showPct, view.showDmg));
      }
    }
    this.paintTabindex();
    if (refocus && this.focus) { var again = this.tdAt(this.focus.R, this.focus.col); if (again) again.focus({preventScroll: true}); }
  };
  // ---- the unit page widget: one unit, its abilities; move the unit or the landing cell
  function Widget(root, data, prefix) {
    var self = this;
    this.root = root; this.data = data; this.prefix = prefix;
    this.unit = byId(data.units, data.unit);
    this.side = this.unit.playerSide ? 'own' : 'enemy';  // an enemy unit stands on the enemy's side, facing ours
    this.rank = this.unit.ranks.length; this.abilityId = null; this.locked = null;
    this.cell = {row: 0, col: 2}; this.landing = null; this.showPct = true; this.showDmg = true; this.mode = 'idle';
    this.field = new Field(one('.field', root), prefix, one('.field-key.js-key', root));
    this.field.onClick = function (side, row, col) { self.click(side, row, col); };
    this.field.onDrop = function (mode, side, row, col) { self.place(mode, side, row, col); };
    this.wire();
    this.render();
  }
  Widget.prototype.abilities = function () { return abilitiesOf(this.data, this.unit); };
  Widget.prototype.render = function () {
    var self = this, unit = this.unit, abilities = this.abilities();
    var ability = shownAbility(abilities, unit, this.abilityId, this.rank), foe = other(this.side), grid = this.data.grid;
    this.abilityId = ability ? ability.id : null;
    var cover = ability ? attack(ability, absRow(this.side, this.cell.row), this.cell.col,
      this.landing ? {R: absRow(foe, this.landing.row), col: this.landing.col} : null, grid) : null;
    this.lastCover = cover;
    var canLand = !!(cover && cover.landing && !cover.fixed);
    var isMoveTarget = function (side, row, col) { return side === self.side && onField(absRow(side, row), col, grid); };
    var isAimTarget = function (side, row, col) { return !!cover && side === foe && !!cover.reach[absRow(foe, row)] && onField(absRow(side, row), col, grid); };
    this.field.render({
      grid: grid, ability: ability, attacker: unit, cover: cover, showPct: this.showPct, showDmg: this.showDmg, key: this.data.key,
      units: [{side: this.side, row: this.cell.row, col: this.cell.col, unit: unit, rank: this.rank, movable: true}],
      landing: canLand ? cover.landing : null, landingMovable: canLand,
      targets: function (side, row, col) { var t = {}; if (isMoveTarget(side, row, col)) t.move = true; if (canLand && isAimTarget(side, row, col)) t.aim = true; return t; },
      dropOk: this.mode === 'move' ? isMoveTarget : this.mode === 'aim' ? isAimTarget : null,
      sideNames: {own: T.own, enemy: T.enemy}, rowNames: [T.rowFront, T.rowMid, T.rowBack],
      focus: {R: absRow(this.side, this.cell.row), col: this.cell.col}
    });
    this.paintControls(abilities, ability);
  };
  Widget.prototype.paintControls = function (abilities, ability) {
    var self = this, unit = this.unit, root = this.root;
    var chips = one('.battle-abilities', root); chips.innerHTML = '';
    abilities.forEach(function (a) {
      chips.appendChild(abilityChip(a, unit, self.rank, a.id === self.abilityId, function () {
        self.abilityId = a.id; self.landing = null; self.mode = 'idle'; self.locked = null; self.render();
      }));
    });
    var rankSel = one('.battle-rank', root);
    rankSel.innerHTML = '';
    unit.ranks.forEach(function (r, i) { var o = el('option', null, fmt(T.rankShort, {n: i + 1})); o.value = String(i + 1); rankSel.appendChild(o); });
    rankSel.value = String(this.rank);
    var varSel = one('.battle-variant', root), varName = one('.battle-variant-name', root);
    varSel.innerHTML = '';
    /* An option says the number and the encounter level only. Every version of the picture carries the unit's
       name (it stands in the label): said in each option too, it made the box wider than its cap, and the box
       cut the level off ("#506 (Encounter level 1-" on three of four unit pages). */
    this.data.units.forEach(function (u) {
      var o = el('option', null, '#' + u.id + (u.level ? ' (' + T.level.replace('{n}', u.level.join('–')) + ')' : ''));
      o.value = String(u.id); varSel.appendChild(o);
    });
    varSel.value = String(unit.id);
    varName.textContent = unit.name;
    all('.battle-show', root).forEach(function (box) { box.checked = box.getAttribute('data-toggle') === 'pct' ? self.showPct : self.showDmg; });
    var note = one('.battle-variant-note', root);
    note.textContent = fmt(T.shownUnit, {name: unit.name, id: unit.id, page: this.data.unit});
    note.hidden = unit.id === this.data.unit;
    one('.battle-facing-note', root).hidden = this.side !== 'enemy';
    var hint = one('.battle-hint', root), text = this.side === 'enemy' ? T.idleEnemy : T.idle;
    if (this.mode === 'move') text = T.move; else if (this.mode === 'aim') text = T.aim;
    if (this.locked) text = fmt(T.switched, {rank: fmt(T.rankShort, {n: this.rank}), name: this.locked.name, need: fmt(T.unlockAt, {n: this.locked.need}),
      shown: ability ? ability.name : ''});
    if (ability && ability.dir === 2) text = (ability.tiles || []).length ? T.backFacing : T.backFacingBare;
    hint.textContent = text; hint.hidden = false;
  };
  Widget.prototype.wire = function () {
    var self = this, root = this.root;
    one('.battle-rank', root).addEventListener('change', function () {
      var kept = byId(self.abilities(), self.abilityId);
      self.rank = Number(this.value);
      self.locked = kept && !isUnlocked(self.unit, kept.id, self.rank) ? {name: kept.name, need: self.unit.unlocks[kept.id] || 1} : null;
      self.landing = null;
      self.render();
    });
    one('.battle-variant', root).addEventListener('change', function () {  // only the picture changes; the page stays its own unit's
      self.unit = byId(self.data.units, Number(this.value)); self.rank = self.unit.ranks.length; self.abilityId = null; self.landing = null;
      self.mode = 'idle'; self.locked = null; self.side = self.unit.playerSide ? 'own' : 'enemy'; self.cell = {row: 0, col: 2};
      self.render();
    });
    all('.battle-show', root).forEach(function (box) {
      box.addEventListener('change', function () {
        if (box.getAttribute('data-toggle') === 'pct') self.showPct = box.checked; else self.showDmg = box.checked;
        self.render();
      });
    });
  };
  Widget.prototype.click = function (side, row, col) {
    var cover = this.lastCover, onUnit = side === this.side && row === this.cell.row && col === this.cell.col;
    var foe = other(this.side), landing = cover && cover.landing;
    var onLanding = !!(landing && !cover.fixed && landing[0] === absRow(foe, row) && landing[1] === col);
    var moveTarget = side === this.side && onField(absRow(side, row), col, this.data.grid);
    var aimTarget = !!(cover && side === foe && cover.reach[absRow(foe, row)]);
    if (this.mode === 'idle' && onUnit) this.mode = 'move';
    else if (this.mode === 'idle' && onLanding) this.mode = 'aim';
    else if (this.mode === 'move' && moveTarget) { this.place('move', side, row, col); return; }
    else if (this.mode === 'aim' && aimTarget) { this.place('aim', side, row, col); return; }
    else this.mode = 'idle';
    this.render();
  };
  Widget.prototype.place = function (mode, side, row, col) {
    var grid = this.data.grid;
    if (mode === 'move' && side === this.side && onField(absRow(side, row), col, grid)) this.cell = {row: row, col: col};
    else if (mode === 'aim') this.landing = {row: row, col: col};
    this.mode = 'idle'; this.render();
  };

  // ---- the sandbox: both sides, presets from the encounters, a link that carries the lineups
  function Sandbox(root, data, prefix) {
    var self = this;
    this.root = root; this.data = data; this.prefix = prefix;
    this.grid = data.grid; this.placed = {}; this.selected = null; this.abilityId = null; this.landing = {}; this.held = null;
    this.showPct = true; this.showDmg = true; this.mode = 'idle'; this.encounter = null; this.wave = 1; this.lastEncounter = null;
    this.field = new Field(one('.field', root), prefix, one('.field-key.js-key', root));
    this.field.onClick = function (side, row, col) { self.click(side, row, col); };
    this.field.onDrop = function (mode, side, row, col) { self.place(mode, side, row, col); };
    this.wire();
    this.fromHash(); this.render();
  }
  Sandbox.prototype.key = function (side, row, col) { return side + ':' + row + ':' + col; };
  Sandbox.prototype.unit = function (p) { return byId(this.data.units, p.unitId); };
  Sandbox.prototype.gridId = function (row, col) { return row * 5 + col; };
  Sandbox.prototype.fromGridId = function (id) { return {row: Math.floor(id / 5), col: id % 5}; };
  Sandbox.prototype.coverFor = function (key) {
    var p = this.placed[key]; if (!p) return null;
    var unit = this.unit(p), ability = shownAbility(abilitiesOf(this.data, unit), unit, p.abilityId, p.rank);
    if (!ability) return null;
    p.abilityId = ability.id;
    var land = this.landing[key], foe = other(p.side);
    return attack(ability, absRow(p.side, p.row), p.col, land ? {R: absRow(foe, land.row), col: land.col} : null, this.grid);
  };
  Sandbox.prototype.render = function () {
    var self = this, units = [], view = {grid: this.grid, ability: null, attacker: null, cover: null, showPct: this.showPct, showDmg: this.showDmg, key: this.data.key,
      units: units, landing: null, landingMovable: false, sideNames: {own: T.own, enemy: T.enemy}, rowNames: [T.rowFront, T.rowMid, T.rowBack], focus: null};
    Object.keys(this.placed).forEach(function (key) {
      var p = self.placed[key];
      units.push({side: p.side, row: p.row, col: p.col, unit: self.unit(p), rank: p.rank, selected: key === self.selected, movable: key === self.selected});
    });
    var p = this.placed[this.selected], cover = p ? this.coverFor(this.selected) : null;
    this.lastCover = cover;
    if (cover) {
      var unit = this.unit(p), abilities = abilitiesOf(this.data, unit), ability = byId(abilities, p.abilityId) || abilities[0], foe = other(p.side), grid = this.grid;
      var canLand = !!(cover.landing && !cover.fixed);
      var isMoveTarget = function (side, row, col) { return side === p.side && !self.placed[self.key(side, row, col)] && onField(absRow(side, row), col, grid); };
      var isAimTarget = function (side, row, col) { return side === foe && !!cover.reach[absRow(foe, row)] && onField(absRow(side, row), col, grid); };
      view.cover = cover; view.ability = ability; view.attacker = unit; view.landing = canLand ? cover.landing : null; view.landingMovable = canLand;
      view.targets = function (side, row, col) { var t = {}; if (isMoveTarget(side, row, col)) t.move = true; if (canLand && isAimTarget(side, row, col)) t.aim = true; return t; };
      view.dropOk = self.mode === 'move' ? isMoveTarget : self.mode === 'aim' ? isAimTarget : null;
      view.focus = {R: absRow(p.side, p.row), col: p.col};
    }
    this.field.render(view);
    this.paintPanels();
  };
  Sandbox.prototype.paintPanels = function () {
    var self = this, root = this.root, panel = one('.sb-selected', root), data = this.data;
    panel.innerHTML = '';
    var p = this.placed[this.selected];
    var hint = one('.sb-hint', root);
    if (!p) { panel.appendChild(el('p', 'muted', T.select)); hint.textContent = this.held ? fmt(T.place, {name: this.held.name}) : T.pick; return; }
    var unit = this.unit(p), stats = unit.ranks[p.rank - 1], abilities = abilitiesOf(data, unit);
    var head = el('div', 'sb-selected-head');
    var pic = unitEl(unit, this.prefix, 32); if (pic) head.appendChild(pic);
    head.appendChild(el('b', null, unit.name + ' #' + unit.id)); panel.appendChild(head);
    panel.appendChild(el('p', 'muted', T.rank + ' ' + fmt(T.rankShort, {n: p.rank}) + ' · ' + T.hp + ' ' + stats.hp + (stats.armor_hp ? ' · ' + T.armor + ' ' + stats.armor_hp : '')));
    var row = el('div', 'sb-row'), rankSel = el('select', 'sb-rank');
    rankSel.setAttribute('aria-label', T.rank);
    unit.ranks.forEach(function (r, i) { var o = el('option', null, fmt(T.rankShort, {n: i + 1})); o.value = String(i + 1); rankSel.appendChild(o); });
    rankSel.value = String(p.rank);
    rankSel.addEventListener('change', function () { p.rank = Number(this.value); delete self.landing[self.selected]; self.render(); });
    row.appendChild(rankSel);
    var chips = el('p', 'chips');
    abilities.forEach(function (a) {
      chips.appendChild(abilityChip(a, unit, p.rank, a.id === p.abilityId, function () {
        p.abilityId = a.id; delete self.landing[self.selected]; self.mode = 'idle'; self.render();
      }));
    });
    var remove = el('button', 'chip', T.remove); remove.type = 'button';
    remove.addEventListener('click', function () { delete self.placed[self.selected]; self.selected = null; self.render(); });
    chips.appendChild(remove);
    row.appendChild(chips);
    panel.appendChild(row);
    hint.textContent = this.mode === 'move' ? T.move : this.mode === 'aim' ? T.aim : T.select;
  };
  Sandbox.prototype.wire = function () {
    var self = this, root = this.root;
    var unitBox = one('.sb-unit-search', root), unitOut = one('.sb-unit-results', root);
    /* On a narrow screen the two panels stay closed under their titles, so that the field comes first; once
       something was picked in one, it closes again and the field is brought back into view (with the toolbar
       above it). */
    function fold(button) {
      var panel = button.closest ? button.closest('details') : null;
      if (!panel || !narrow()) return;
      panel.removeAttribute('open');
      var main = one('.sb-main', root);  // the toolbar and the field, under the header
      if (main) main.scrollIntoView();
    }
    function searchUnits() {
      var q = unitBox.value.trim().toLowerCase(), out = [];
      self.data.units.forEach(function (u) {
        if (out.length >= 12) return;
        if (!q || u.name.toLowerCase().indexOf(q) >= 0 || String(u.id) === q.replace('#', '')) out.push(u);
      });
      out.sort(function (a, b) { return (b.playerSide ? 1 : 0) - (a.playerSide ? 1 : 0) || a.id - b.id; });
      unitOut.innerHTML = '';
      out.forEach(function (u) {
        var li = el('li'), b = el('button', 'sb-result'); b.type = 'button';
        var pic = unitEl(u, self.prefix, 24); if (pic) b.appendChild(pic);
        b.appendChild(el('span', null, u.name + ' #' + u.id + (u.level ? ' · ' + u.level.join('–') : '')));
        b.addEventListener('click', function () { self.held = u; self.selected = null; self.mode = 'idle'; self.render(); fold(this); });
        li.appendChild(b); unitOut.appendChild(li);
      });
      if (!out.length) unitOut.appendChild(el('li', 'muted', T.noMatch));
    }
    unitBox.addEventListener('input', searchUnits); searchUnits();
    var encBox = one('.sb-enc-search', root), encOut = one('.sb-enc-results', root);
    function searchEnc() {
      var q = encBox.value.trim().toLowerCase(), out = [];
      if (q) self.data.encounters.forEach(function (e) { if (out.length < 20 && (e.name.toLowerCase().indexOf(q) >= 0 || String(e.id) === q.replace('#', ''))) out.push(e); });
      encOut.innerHTML = '';
      out.forEach(function (e) {
        var li = el('li'), b = el('button', 'sb-result'); b.type = 'button';
        b.appendChild(el('span', null, e.name + ' · Lv ' + e.level + ' #' + e.id));
        b.addEventListener('click', function () { self.load(e); fold(this); });
        li.appendChild(b); encOut.appendChild(li);
      });
      if (q && !out.length) encOut.appendChild(el('li', 'muted', T.noMatch));
    }
    encBox.addEventListener('input', searchEnc);
    one('.sb-wave', root).addEventListener('change', function () { if (self.encounter) { self.wave = Number(this.value); self.load(self.encounter); } });
    one('.sb-clear', root).addEventListener('click', function () {
      self.placed = {}; self.selected = null; self.encounter = null; self.landing = {}; self.wave = 1;
      one('.sb-wave', root).innerHTML = ''; one('.sb-wave', root).disabled = true; one('.sb-loaded', root).textContent = '';
      self.render();
    });
    one('.sb-share', root).addEventListener('click', function () {
      location.hash = self.toHash();
      var url = location.href, button = this, out = one('.sb-share-out', root);
      out.hidden = true;
      var done = function () { button.textContent = T.copied; setTimeout(function () { button.textContent = T.share; }, 1500); };
      var failed = function () {  // say so, and put the link where it can be copied by hand
        one('.sb-copy-failed', root).textContent = T.copyFailed;
        var input = one('.sb-share-out input', root); input.value = url; out.hidden = false; input.focus(); input.select();
      };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, failed); else failed();
    });
    all('.battle-show', root).forEach(function (box) {
      box.addEventListener('change', function () {
        if (box.getAttribute('data-toggle') === 'pct') self.showPct = box.checked; else self.showDmg = box.checked;
        self.render();
      });
    });
  };
  Sandbox.prototype.waveList = function (e) {  // 0 = listed without a wave number; that group comes first
    var waves = {};
    e.units.forEach(function (u) { waves[u[2]] = true; });
    return Object.keys(waves).map(Number).sort(function (a, b) { return a - b; });
  };
  Sandbox.prototype.load = function (e) {
    var self = this, c;
    this.placed = {}; this.landing = {}; this.selected = null; this.encounter = e; this.grid = this.data.grids[String(e.layout)] || this.data.grid;
    var list = this.waveList(e);
    if (this.lastEncounter !== e) this.wave = list[0];  // a newly picked encounter opens at its first group; a wave change keeps the wave
    this.lastEncounter = e;
    if (list.indexOf(this.wave) < 0) this.wave = list[0];
    e.units.forEach(function (u) {
      if (u[2] !== self.wave) return;
      c = self.fromGridId(u[0]); if (!self.grid[c.row][c.col]) return;
      self.placed[self.key('enemy', c.row, c.col)] = {side: 'enemy', row: c.row, col: c.col, unitId: u[1], rank: 1};
    });
    e.players.forEach(function (u) {
      c = self.fromGridId(u[0]); if (!self.grid[c.row][c.col]) return;
      self.placed[self.key('own', c.row, c.col)] = {side: 'own', row: c.row, col: c.col, unitId: u[1], rank: self.defaultRank(u[1])};
    });
    this.paintEncounter(e);
    this.render();
  };
  Sandbox.prototype.defaultRank = function (unitId) { var u = byId(this.data.units, unitId); return u && u.playerSide ? u.ranks.length : 1; };
  Sandbox.prototype.click = function (side, row, col) {
    var key = this.key(side, row, col), p = this.placed[key], was = this.selected;
    var sel = this.placed[this.selected], foe = sel ? other(sel.side) : null;
    if (this.mode === 'move' && sel && !p && side === sel.side) { this.place('move', side, row, col); return; }
    if (this.mode === 'aim' && sel && this.lastCover && side === foe && this.lastCover.reach[absRow(foe, row)]) { this.place('aim', side, row, col); return; }
    if (p) { this.selected = key; this.mode = 'idle'; }
    else if (this.held && onField(absRow(side, row), col, this.grid)) {
      this.placed[key] = {side: side, row: row, col: col, unitId: this.held.id, rank: this.defaultRank(this.held.id)};
      this.selected = key; this.held = null; this.mode = 'idle';
    } else { this.selected = null; this.mode = 'idle'; }
    this.render();
    if (this.selected && this.selected !== was) this.reveal();
  };
  /* On a narrow screen the panel of a unit picked on the field comes after the field and its key, which once put
     its lower part, or all of it, under the edge of the screen (review item V03). It is brought into view by
     scrolling no further than it takes, so the field stays above it as far as the screen allows. */
  Sandbox.prototype.reveal = function () {
    if (!narrow()) return;
    var panel = one('.sb-selected', this.root);
    if (panel) panel.scrollIntoView({block: 'nearest'});
  };
  Sandbox.prototype.place = function (mode, side, row, col) {
    var p = this.placed[this.selected]; if (!p) { this.mode = 'idle'; return; }
    if (mode === 'move' && side === p.side && !this.placed[this.key(side, row, col)] && onField(absRow(side, row), col, this.grid)) {
      delete this.placed[this.selected]; delete this.landing[this.selected];
      p.row = row; p.col = col; this.selected = this.key(p.side, row, col); this.placed[this.selected] = p;
    } else if (mode === 'aim') this.landing[this.selected] = {row: row, col: col};
    this.mode = 'idle'; this.render();
  };
  /* The link names the layout and both lineups — an empty one included, which is what `k` says — and the
     preset and wave they were built from, if any. A link without `k` (made before 0.5.1) carries only the sides
     it lists and opens the preset when the enemy side is missing. */
  Sandbox.prototype.toHash = function () {
    var self = this, parts = ['l=' + (this.grid === this.data.grid ? 2 : 1), 'k=1'];
    function encode(side, tag) {
      var items = Object.keys(self.placed).map(function (k) { return self.placed[k]; }).filter(function (p) { return p.side === side; })
        .map(function (p) { return self.gridId(p.row, p.col) + '.' + p.unitId + '.' + p.rank; });
      parts.push(tag + '=' + items.join(','));
    }
    encode('own', 'p'); encode('enemy', 'x');
    if (this.encounter) parts.push('e=' + this.encounter.id, 'w=' + this.wave);
    return parts.join('&');
  };
  Sandbox.prototype.fromHash = function () {
    var h = (location.hash || '').replace(/^#/, ''), self = this; if (!h) return;
    var params = {}; h.split('&').forEach(function (kv) { var p = kv.split('='); params[p[0]] = p[1]; });
    if (params.l) this.grid = this.data.grids[params.l] || this.data.grid;
    function decode(tag, side) {
      if (!params[tag]) return;
      params[tag].split(',').forEach(function (item) {
        var v = item.split('.'); var c = self.fromGridId(Number(v[0])); var unit = byId(self.data.units, Number(v[1])); if (!unit || !self.grid[c.row][c.col]) return;
        var rank = Math.min(Math.max(Number(v[2]) || 1, 1), unit.ranks.length);
        self.placed[side + ':' + c.row + ':' + c.col] = {side: side, row: c.row, col: c.col, unitId: unit.id, rank: rank};
      });
    }
    decode('p', 'own'); decode('x', 'enemy');
    if (params.e) {
      var e = byId(self.data.encounters, Number(params.e)), list = e ? self.waveList(e) : [];
      if (e) {
        self.wave = list.indexOf(Number(params.w)) >= 0 ? Number(params.w) : list[0];
        self.lastEncounter = e;  // keeps the wave when load() runs
        if (params.k || params.x) { self.encounter = e; self.paintEncounter(e); }  // the link carries the lineups themselves
        else self.load(e);  // an old link that only names the encounter opens its preset
      }
    }
  };
  Sandbox.prototype.paintEncounter = function (e) {
    var waveSel = one('.sb-wave', this.root), list = this.waveList(e);
    waveSel.innerHTML = '';
    list.forEach(function (w, i) { var o = el('option', null, (w ? fmt(T.waveN, {n: w}) : (list.length === 1 ? T.waveAll : T.waveUnlabelled)) + ' (' + (i + 1) + '/' + list.length + ')'); o.value = String(w); waveSel.appendChild(o); });
    waveSel.value = String(this.wave); waveSel.disabled = list.length <= 1;
    one('.sb-loaded', this.root).textContent = fmt(T.loaded, {name: e.name}) + ' · ' + fmt(T.level, {n: e.level}) + (e.slots ? ' · ' + fmt(T.slots, {n: e.slots}) : '');
  };

  function parse(el_) { try { return JSON.parse(el_.textContent); } catch (e) { return null; } }
  /* the width from which the sandbox's two side panels stack under each other is the width at which they fold */
  function narrow() { return !!(window.matchMedia && window.matchMedia('(max-width: 900px)').matches); }
  function mount() {
    all('.battle-lab').forEach(function (root) {
      var dataEl = one('script.battle-data', root); if (!dataEl) return;
      var data = parse(dataEl); if (!data) return;
      root.classList.add('js');
      new Widget(root, data, root.getAttribute('data-prefix') || '');
    });
    var sandbox = one('.sandbox'); if (!sandbox) return;
    var base = sandbox.getAttribute('data-prefix') || '', lang = sandbox.getAttribute('data-lang');
    var labels = one('script.sandbox-labels', sandbox);
    all('.sb-panel', sandbox).forEach(function (panel) {
      if (!narrow()) panel.setAttribute('open', '');
      /* on a desktop a panel is always open: its title is a heading, not a handle, and one that a key closed opens again */
      panel.addEventListener('toggle', function () { if (!narrow() && !panel.hasAttribute('open')) panel.setAttribute('open', ''); });
    });
    one('.sb-retry', sandbox).addEventListener('click', function () { location.reload(); });
    Promise.all(['units', 'abilities', 'encounters'].map(function (name) {
      return fetch(base + '/data/' + lang + '/battle-' + name + '.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
    })).then(function (parts) {
      sandbox.classList.add('js');
      var grids = parts[0].grids;
      new Sandbox(sandbox, {units: parts[0].units, abilities: parts[1], encounters: parts[2].encounters, grid: grids['2'], grids: grids, key: labels ? parse(labels) || {} : {}}, base);
    }).catch(function () {  // say that nothing loaded; the button starts over
      var note = one('.sb-load-error', sandbox);
      if (!note) return;
      one('.sb-load-error-text', note).textContent = T.loadFailed;
      note.hidden = false;
    });
  }

  /* The pure part of the script is also run by the tests, under node or in a page: a caller that hands in a
     `module` object gets the functions and no page is touched. */
  if (typeof module === 'object' && module.exports) {
    module.exports = {attack: attack, absRow: absRow, other: other, rowIndex: rowIndex};
    return;
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
})();
