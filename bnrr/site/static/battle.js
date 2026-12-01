/* Battle Nations database — the interactive battlefield on unit pages and the lineup sandbox. No dependencies.
   Geometry follows the game's configs: each side has three rows of cells, row 0 being the front row and the
   back row holding only its three middle cells; a cell is (side, row, col). Absolute rows 0..5 run from the
   enemy's back row to ours. An ability's tiles keep the config's (x, y): x counts columns from the origin
   cell, y counts rows with the negative side pointing away from the attacker. */
(function () {
  'use strict';

  var isZh = (document.documentElement.lang || '').toLowerCase().indexOf('zh') === 0;
  var T = isZh ? {
    rankShort: 'R{n}', waveUnlabelled: '未标注波次', waveAll: '全部单位', move: '点击己方的一个格子放置单位', aim: '点击一个能打到的格子作为落点', idle: '拖动或点击单位换位置；拖动或点击落点换目标格。',
    idleEnemy: '这是敌方单位：它站在上方，面朝下方的己方。拖动或点击可换位置、换落点。',
    locked: '当前军阶未解锁', backFacing: '后向攻击没有行列位置，范围见技能卡。',
    pick: '先在左侧选一个单位，再点格子放置。', place: '已选中 {name}，点一个空格子放置（任意一方）。',
    remove: '移除', clear: '清空双方', wave: '波次', copied: '链接已复制', level: '遭遇等级 {n}', slots: '己方最多 {n} 个单位',
    none: '无', own: '己方', enemy: '敌方', select: '点击场上单位查看或调整', custom: '自定义', hp: '生命', armor: '装甲',
    noMatch: '没有匹配的结果', searchUnits: '搜索单位名称或编号…', searchEncounters: '搜索遭遇名称…', pickEncounter: '载入预设的敌方阵容（按波次）',
    share: '复制分享链接', loaded: '已载入 {name}', rank: '军阶', abilities: '技能', rowBack: '后排', rowMid: '中排', rowFront: '前排'
  } : {
    rankShort: 'R{n}', waveUnlabelled: 'No wave number', waveAll: 'All units', move: 'Click a cell on the unit\'s side to place it', aim: 'Click a cell in reach as the landing cell', idle: 'Drag or click the unit to move it; drag or click the landing cell to aim.',
    idleEnemy: 'An enemy unit: it stands on the top side, facing the player\'s side below. Drag or click to move it or the landing cell.',
    locked: 'Locked at this rank', backFacing: 'A back-facing attack has no row geometry; see the attack card.',
    pick: 'Pick a unit on the left, then click a cell.', place: '{name} picked: click an empty cell on either side to place it.',
    remove: 'Remove', clear: 'Clear both sides', wave: 'Wave', copied: 'Link copied', level: 'Encounter level {n}', slots: 'At most {n} units on your side',
    none: 'none', own: 'Yours', enemy: 'Enemy', select: 'Click a placed unit to inspect or adjust it', custom: 'Custom', hp: 'HP', armor: 'Armor',
    noMatch: 'No matches', searchUnits: 'Search units by name or id…', searchEncounters: 'Search encounters…', pickEncounter: 'Load a preset enemy lineup (wave by wave)',
    share: 'Copy a link to these lineups', loaded: 'Loaded {name}', rank: 'Rank', abilities: 'Abilities', rowBack: 'Back', rowMid: 'Middle', rowFront: 'Front'
  };

  function all(selector, root) { return Array.prototype.slice.call((root || document).querySelectorAll(selector)); }
  function one(selector, root) { return (root || document).querySelector(selector); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function fmt(text, args) { return text.replace(/\{(\w+)\}/g, function (_, k) { return args[k] != null ? args[k] : ''; }); }
  function byId(list, id) { for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i]; return null; }

  // ---- geometry
  function sideOf(R) { return R < 3 ? 'enemy' : 'own'; }
  function rowIndex(R) { return R < 3 ? 2 - R : R - 3; }           // 0 = the side's front row
  function absRow(side, row) { return side === 'own' ? 3 + row : 2 - row; }
  function other(side) { return side === 'own' ? 'enemy' : 'own'; }
  function usable(grid, R, col) { return grid[rowIndex(R)][col] === 1; }
  function onField(R, col, grid) { return R >= 0 && R <= 5 && usable(grid, R, col); }

  /* What an attack covers from a cell: the opponent's rows in reach and inside the minimum range, the cells a
     hit damages (with their share, or their weight for a random drop) and where it lands. Same rules as the
     static picture (views.battlefield). landing: {R, col} in absolute rows, or null. */
  function attack(ability, unitR, unitCol, landing, grid) {
    var out = {reach: {}, near: {}, hits: {}, numbers: null, landing: null, inset: false, fixed: ability.type === 1, back: ability.dir === 2, uniform: false};
    if (out.back) return out;
    var foe = other(sideOf(unitR)), r, R;
    for (r = 0; r < 3; r++) {
      var d = rowIndex(unitR) + r + 1;
      R = absRow(foe, r);
      if (d >= ability.min && d <= ability.max) out.reach[R] = true; else if (d < ability.min) out.near[R] = true;
    }
    var reachable = Object.keys(out.reach).map(Number);
    if (!reachable.length) return out;
    var nearest = reachable.reduce(function (a, b) { return Math.abs(rowIndex(a) - 1) <= Math.abs(rowIndex(b) - 1) ? a : b; });
    var originR = unitR, originCol = unitCol;
    if (!out.fixed) {
      out.landing = landing && out.reach[landing.R] ? {R: landing.R, col: landing.col} : {R: nearest, col: 2};
      originR = out.landing.R; originCol = out.landing.col;
    }
    var towards = sideOf(unitR) === 'own' ? 1 : -1;  // y negative points away from the attacker
    function put(Rr, col, pct, weight, target) {
      if (!onField(Rr, col, grid) || sideOf(Rr) !== foe) return;
      var key = Rr + ':' + col;
      if (!out.hits[key] || target) out.hits[key] = {pct: pct == null ? 100 : pct, weight: weight == null ? null : weight, target: !!target};
    }
    var tiles = ability.tiles || [], splash = ability.splash || [], i, t;
    var single = !out.fixed && tiles.length <= 1;
    if (single) {
      put(originR, originCol, 100, null, true);
      for (i = 0; i < tiles.length; i++) { t = tiles[i]; if (t[0] !== 0 || t[1] !== 0) put(originR - towards * t[1], originCol + t[0], t[2], t[3], false); }
      for (i = 0; i < splash.length; i++) { t = splash[i]; if (t[0] !== 0 || t[1] !== 0) put(originR - towards * t[1], originCol + t[0], t[2], null, false); }
    } else {
      for (i = 0; i < tiles.length; i++) {
        t = tiles[i];
        put(originR - towards * t[1], originCol + t[0], t[2], t[3], !out.fixed && t[0] === 0 && t[1] === 0);
      }
      out.inset = splash.length > 1;  // how the splashes of several cells add up is not in the configs: a picture beside the field
    }
    var keys = Object.keys(out.hits);
    out.numbers = keys.some(function (k) { return out.hits[k].weight != null; }) ? 'weight'
      : keys.some(function (k) { return out.hits[k].pct !== 100; }) ? 'pct' : (keys.length ? 'uniform' : null);
    out.clipped = tiles.length + (single ? splash.length : 0) - keys.length;
    return out;
  }

  // ---- numbers and icons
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
  function iconEl(unit, prefix, size) {
    if (!unit || !unit.icon) return null;
    var img = document.createElement('img');
    img.src = prefix + '/' + unit.icon; img.width = size || 28; img.height = size || 28; img.alt = unit.name; img.draggable = false; img.loading = 'eager';
    return img;
  }

  // ---- the field: six rows of five cells (cells that do not exist stay blank), drawn from a view object
  function Field(container, prefix) {
    var self = this;
    this.container = container; this.prefix = prefix; this.grid = null; this.mirror = false; this.drag = null; this.onClick = null; this.onDrop = null; this.targets = null;
    this.table = el('table', 'field-grid'); this.inset = el('div', 'splash-inset');
    container.innerHTML = ''; container.appendChild(this.table); container.appendChild(this.inset);
    this.table.addEventListener('click', function (ev) {
      var td = self.cellAt(ev.target);
      if (!td || self.dropped) { self.dropped = false; return; }
      self.onClick(sideOf(td.R), rowIndex(td.R), td.col);
    });
    // dragging: a cell with a movable element starts a drag; a drop counts only on a cell that is a target of that kind
    this.table.addEventListener('pointerdown', function (ev) {
      var td = self.cellAt(ev.target);
      if (!td || !td.movable) return;
      self.drag = {mode: td.movable};
      try { self.table.setPointerCapture(ev.pointerId); } catch (e) { /* older browsers */ }
      ev.preventDefault();
    });
    this.table.addEventListener('pointermove', function (ev) {
      if (!self.drag) return;
      all('.hover', self.table).forEach(function (c) { c.className = c.className.replace(' hover', ''); });
      var td = self.cellAt(document.elementFromPoint(ev.clientX, ev.clientY));
      if (td && td.targetKinds && td.targetKinds[self.drag.mode]) td.className += ' hover';
    });
    this.table.addEventListener('pointerup', function (ev) {
      if (!self.drag) return;
      var drag = self.drag; self.drag = null;
      var td = self.cellAt(document.elementFromPoint(ev.clientX, ev.clientY));
      all('.hover', self.table).forEach(function (c) { c.className = c.className.replace(' hover', ''); });
      if (td && td.targetKinds && td.targetKinds[drag.mode]) { self.dropped = true; self.onDrop(drag.mode, sideOf(td.R), rowIndex(td.R), td.col); }
    });
  }
  Field.prototype.cellAt = function (node) {
    while (node && node !== this.table && !(node.tagName === 'TD' && node.R != null)) node = node.parentNode;
    return node && node !== this.table ? node : null;
  };
  /* view = {grid, mirror, units: [{side, row, col, unit, rank, selected, movable}], cover, ability, attacker, showPct, showDmg,
             landing: {R, col} | null, landingMovable, targets: function(side, row, col) -> {move, aim} (where a drop counts),
             dropOk: function(side, row, col) (what to highlight now), sideNames: {own, enemy}, rowNames: [front, mid, back]} */
  Field.prototype.render = function (view) {
    var self = this, d, R, col;
    this.grid = view.grid; this.mirror = !!view.mirror; this.targets = view.targets || null;
    this.table.innerHTML = ''; this.inset.innerHTML = '';
    var cover = view.cover, unitsByCell = {};
    (view.units || []).forEach(function (u) { unitsByCell[absRow(u.side, u.row) + ':' + u.col] = u; });
    for (d = 0; d < 6; d++) {
      R = this.mirror ? 5 - d : d;
      if (d === 3) { var fl = el('tr', 'frontline'); fl.appendChild(el('td')); fl.firstChild.setAttribute('colspan', '6'); this.table.appendChild(fl); }
      var tr = el('tr', sideOf(R));
      for (col = 0; col < 5; col++) {
        var td = el('td', 'cell ' + sideOf(R));
        td.R = R; td.col = col; td.movable = null; td.targetKinds = this.targets ? this.targets(sideOf(R), rowIndex(R), col) : null;
        if (!usable(this.grid, R, col)) { td.className += ' void'; tr.appendChild(td); continue; }
        if (cover) {
          if (cover.reach[R]) td.className += ' range';
          if (cover.near[R]) td.className += ' near';
          var hit = cover.hits[R + ':' + col];
          if (hit) {
            td.className += ' hit' + (hit.target ? ' target' : '');
            var text = cellText(view.attacker, view.ability, hit, view.showDmg, view.showPct);
            if (text.main != null) td.appendChild(el('b', null, text.main));
            if (text.sub != null) td.appendChild(el('small', null, text.sub));
          }
        }
        var u = unitsByCell[R + ':' + col];
        if (u) {
          td.className += ' unit' + (u.selected ? ' selected' : '');
          if (u.movable) { td.className += ' movable'; td.movable = 'move'; }
          var img = iconEl(u.unit, this.prefix, 28);
          if (img) td.appendChild(img);
          if (u.rank && u.rank > 1) td.appendChild(el('small', 'rank-badge', fmt(T.rankShort, {n: u.rank})));
        }
        if (view.landing && view.landing.R === R && view.landing.col === col && !(cover && cover.fixed)) {
          td.className += ' landing';
          if (view.landingMovable) { td.className += ' movable'; td.movable = td.movable || 'aim'; }
          if (!hit) td.appendChild(el('span', 'landing-mark', '◎'));
        }
        if (view.dropOk && view.dropOk(sideOf(R), rowIndex(R), col)) td.className += ' drop-ok';
        tr.appendChild(td);
      }
      var label = el('td', 'rowlabel', (sideOf(R) === 'own' ? view.sideNames.own : view.sideNames.enemy) + ' ' + view.rowNames[rowIndex(R)]);
      tr.appendChild(label);
      this.table.appendChild(tr);
    }
    if (cover && cover.inset) this.inset.appendChild(insetGrid(view.ability, view.attacker, view.showPct, view.showDmg));
  };
  function insetGrid(ability, attacker, showPct, showDmg) {
    var wrap = el('div', 'board shape'), table = el('table', 'board-grid');
    var xs = ability.splash.map(function (s) { return s[0]; }), ys = ability.splash.map(function (s) { return s[1]; });
    var x0 = Math.min.apply(null, xs.concat([0])), x1 = Math.max.apply(null, xs.concat([0])), y0 = Math.min.apply(null, ys.concat([0])), y1 = Math.max.apply(null, ys.concat([0]));
    for (var y = y0; y <= y1; y++) {
      var tr = el('tr');
      for (var x = x0; x <= x1; x++) {
        var s = null;
        for (var i = 0; i < ability.splash.length; i++) if (ability.splash[i][0] === x && ability.splash[i][1] === y) s = ability.splash[i];
        var td = el('td', 'tile-cell ' + (!s ? 'empty' : (x === 0 && y === 0 ? 'target' : 'hit')));
        if (s) {
          var text = cellText(attacker, ability, {pct: s[2], weight: null}, showDmg, showPct);
          if (text.main != null) td.appendChild(el('b', null, text.main));
        }
        tr.appendChild(td);
      }
      table.appendChild(tr);
    }
    wrap.appendChild(table);
    return wrap;
  }

  // ---- the unit page widget: one unit, its abilities; move the unit or the landing cell
  function Widget(root, data, prefix) {
    var self = this;
    this.root = root; this.data = data; this.prefix = prefix;
    this.unit = byId(data.units, data.unit); this.rank = this.unit.ranks.length; this.abilityId = null;
    this.cell = {row: 0, col: 2}; this.landing = null; this.showPct = true; this.showDmg = true; this.mode = 'idle';
    this.field = new Field(one('.field', root), prefix);
    this.field.onClick = function (side, row, col) { self.click(side, row, col); };
    this.field.onDrop = function (mode, side, row, col) { self.place(mode, side, row, col); };
    this.wire();
    this.render();
  }
  Widget.prototype.abilities = function () {
    var self = this;
    return this.unit.abilities.map(function (id) { return self.data.abilities[id]; }).filter(Boolean);
  };
  Widget.prototype.render = function () {
    var self = this, unit = this.unit, abilities = this.abilities();
    var ability = byId(abilities, this.abilityId) || abilities[0];
    this.abilityId = ability ? ability.id : null;
    var cover = ability ? attack(ability, absRow('own', this.cell.row), this.cell.col, this.landing ? {R: absRow('enemy', this.landing.row), col: this.landing.col} : null, this.data.grid) : null;
    this.lastCover = cover;
    var canLand = !!(cover && cover.landing && !cover.fixed);
    var isMoveTarget = function (side, row, col) { return side === 'own'; };
    var isAimTarget = function (side, row, col) { return side === 'enemy' && !!cover.reach[absRow('enemy', row)]; };
    this.field.render({
      grid: this.data.grid, mirror: !unit.playerSide, ability: ability, attacker: unit, cover: cover, showPct: this.showPct, showDmg: this.showDmg,
      units: [{side: 'own', row: this.cell.row, col: this.cell.col, unit: unit, rank: this.rank, movable: true}],
      landing: cover && cover.landing, landingMovable: canLand,
      targets: function (side, row, col) { var t = {}; if (isMoveTarget(side, row, col)) t.move = true; if (canLand && isAimTarget(side, row, col)) t.aim = true; return t; },
      dropOk: this.mode === 'move' ? isMoveTarget : this.mode === 'aim' ? isAimTarget : null,
      sideNames: {own: T.own, enemy: T.enemy}, rowNames: [T.rowFront, T.rowMid, T.rowBack]
    });
    this.paintControls(abilities, ability);
  };
  Widget.prototype.paintControls = function (abilities, ability) {
    var self = this, unit = this.unit, root = this.root;
    var chips = one('.battle-abilities', root); chips.innerHTML = '';
    abilities.forEach(function (a) {
      var need = unit.unlocks[a.id] || 1, locked = need > self.rank;
      var b = el('button', 'chip' + (a.id === self.abilityId ? ' active' : '') + (locked ? ' locked' : ''), a.name);
      b.type = 'button'; b.setAttribute('data-ability', a.id);
      if (locked) b.title = fmt(T.locked, {n: need});
      b.addEventListener('click', function () { if (!locked) { self.abilityId = a.id; self.landing = null; self.mode = 'idle'; self.render(); } });
      chips.appendChild(b);
    });
    var rankSel = one('.battle-rank', root);
    rankSel.innerHTML = '';
    unit.ranks.forEach(function (r, i) { var o = el('option', null, fmt(T.rankShort, {n: i + 1})); o.value = String(i + 1); rankSel.appendChild(o); });
    rankSel.value = String(this.rank);
    var varSel = one('.battle-variant', root);
    varSel.innerHTML = '';
    this.data.units.forEach(function (u) {
      var o = el('option', null, u.name + ' #' + u.id + (u.level ? ' (' + T.level.replace('{n}', u.level.join('–')) + ')' : ''));
      o.value = String(u.id); varSel.appendChild(o);
    });
    varSel.value = String(unit.id);
    all('.battle-show', root).forEach(function (box) { box.checked = box.getAttribute('data-toggle') === 'pct' ? self.showPct : self.showDmg; });
    var hint = one('.battle-hint', root), text = T.idle;
    if (!unit.playerSide) text = T.idleEnemy;
    if (this.mode === 'move') text = T.move; else if (this.mode === 'aim') text = T.aim;
    if (ability && ability.back) text = T.backFacing;
    hint.textContent = text; hint.hidden = false;
  };
  Widget.prototype.wire = function () {
    var self = this, root = this.root;
    one('.battle-rank', root).addEventListener('change', function () { self.rank = Number(this.value); self.render(); });
    one('.battle-variant', root).addEventListener('change', function () {
      self.unit = byId(self.data.units, Number(this.value)); self.rank = self.unit.ranks.length; self.abilityId = null; self.landing = null; self.mode = 'idle'; self.render();
    });
    all('.battle-show', root).forEach(function (box) {
      box.addEventListener('change', function () {
        if (box.getAttribute('data-toggle') === 'pct') self.showPct = box.checked; else self.showDmg = box.checked;
        self.render();
      });
    });
  };
  Widget.prototype.click = function (side, row, col) {
    var cover = this.lastCover, onUnit = side === 'own' && row === this.cell.row && col === this.cell.col;
    var onLanding = !!(cover && cover.landing && !cover.fixed && cover.landing.R === absRow('enemy', row) && cover.landing.col === col);
    var moveTarget = side === 'own', aimTarget = !!(cover && side === 'enemy' && cover.reach[absRow('enemy', row)]);
    if (this.mode === 'idle' && onUnit) this.mode = 'move';
    else if (this.mode === 'idle' && onLanding) this.mode = 'aim';
    else if (this.mode === 'move' && moveTarget) { this.place('move', side, row, col); return; }
    else if (this.mode === 'aim' && aimTarget) { this.place('aim', side, row, col); return; }
    else this.mode = 'idle';
    this.render();
  };
  Widget.prototype.place = function (mode, side, row, col) {
    if (mode === 'move') this.cell = {row: row, col: col}; else this.landing = {row: row, col: col};
    this.mode = 'idle'; this.render();
  };

  // ---- the sandbox: both sides, presets from the encounters, a link that carries the lineups
  function Sandbox(root, data, prefix) {
    var self = this;
    this.root = root; this.data = data; this.prefix = prefix;
    this.grid = data.grid; this.placed = {}; this.selected = null; this.abilityId = null; this.landing = {}; this.held = null;
    this.showPct = true; this.showDmg = true; this.mode = 'idle'; this.encounter = null; this.wave = 1;
    this.field = new Field(one('.field', root), prefix);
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
    var self = this, p = this.placed[key]; if (!p) return null;
    var unit = this.unit(p), abilities = unit.abilities.map(function (id) { return self.data.abilities[id]; }).filter(Boolean);
    var ability = byId(abilities, p.abilityId) || abilities[0]; if (!ability) return null;
    var land = this.landing[key];
    return attack(ability, absRow(p.side, p.row), p.col, land ? {R: absRow(other(p.side), land.row), col: land.col} : null, this.grid);
  };
  Sandbox.prototype.render = function () {
    var self = this, units = [], view = {grid: this.grid, mirror: false, ability: null, attacker: null, cover: null, showPct: this.showPct, showDmg: this.showDmg,
      units: units, landing: null, landingMovable: false, sideNames: {own: T.own, enemy: T.enemy}, rowNames: [T.rowFront, T.rowMid, T.rowBack]};
    Object.keys(this.placed).forEach(function (key) {
      var p = self.placed[key];
      units.push({side: p.side, row: p.row, col: p.col, unit: self.unit(p), rank: p.rank, selected: key === self.selected, movable: key === self.selected});
    });
    var p = this.placed[this.selected], cover = p ? this.coverFor(this.selected) : null;
    this.lastCover = cover;
    if (cover) {
      var unit = this.unit(p), abilities = unit.abilities.map(function (id) { return self.data.abilities[id]; }).filter(Boolean);
      var ability = byId(abilities, p.abilityId) || abilities[0];
      var canLand = !!(cover.landing && !cover.fixed), foe = other(p.side);
      var isMoveTarget = function (side, row, col) { return side === p.side && !self.placed[self.key(side, row, col)]; };
      var isAimTarget = function (side, row) { return side === foe && !!cover.reach[absRow(foe, row)]; };
      view.cover = cover; view.ability = ability; view.attacker = unit; view.landing = cover.landing; view.landingMovable = canLand;
      view.targets = function (side, row, col) { var t = {}; if (isMoveTarget(side, row, col)) t.move = true; if (canLand && isAimTarget(side, row)) t.aim = true; return t; };
      view.dropOk = this.mode === 'move' ? isMoveTarget : this.mode === 'aim' ? isAimTarget : null;
    }
    this.field.render(view);
    this.paintPanels();
  };
  Sandbox.prototype.paintPanels = function () {
    var self = this, root = this.root, panel = one('.sb-selected', root);
    panel.innerHTML = '';
    var p = this.placed[this.selected];
    var hint = one('.sb-hint', root);
    if (!p) { panel.appendChild(el('p', 'muted', T.select)); hint.textContent = this.held ? fmt(T.place, {name: this.held.name}) : T.pick; return; }
    var unit = this.unit(p), stats = unit.ranks[p.rank - 1];
    var head = el('div', 'sb-selected-head'); head.appendChild(iconEl(unit, this.prefix, 32)); head.appendChild(el('b', null, unit.name + ' #' + unit.id)); panel.appendChild(head);
    var facts = el('p', 'muted', T.rank + ' ' + fmt(T.rankShort, {n: p.rank}) + ' · ' + T.hp + ' ' + stats.hp + (stats.armor_hp ? ' · ' + T.armor + ' ' + stats.armor_hp : ''));
    panel.appendChild(facts);
    var rankSel = el('select', 'sb-rank'); rankSel.setAttribute('aria-label', T.rank);
    unit.ranks.forEach(function (r, i) { var o = el('option', null, fmt(T.rankShort, {n: i + 1})); o.value = String(i + 1); rankSel.appendChild(o); });
    rankSel.value = String(p.rank);
    rankSel.addEventListener('change', function () { p.rank = Number(this.value); self.render(); });
    var row = el('div', 'sb-row'); row.appendChild(rankSel); panel.appendChild(row);
    var chips = el('p', 'chips');
    unit.abilities.forEach(function (id) {
      var a = self.data.abilities[id]; if (!a) return;
      var b = el('button', 'chip' + (id === p.abilityId ? ' active' : ''), a.name); b.type = 'button';
      b.addEventListener('click', function () { p.abilityId = id; delete self.landing[self.selected]; self.mode = 'idle'; self.render(); });
      chips.appendChild(b);
    });
    var remove = el('button', 'chip', T.remove); remove.type = 'button';
    remove.addEventListener('click', function () { delete self.placed[self.selected]; self.selected = null; self.render(); });
    chips.appendChild(remove);
    row.appendChild(chips);
    hint.textContent = this.mode === 'move' ? T.move : this.mode === 'aim' ? T.aim : T.select;
  };
  Sandbox.prototype.wire = function () {
    var self = this, root = this.root;
    var unitBox = one('.sb-unit-search', root), unitOut = one('.sb-unit-results', root);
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
        var img = iconEl(u, self.prefix, 24); if (img) b.appendChild(img);
        b.appendChild(el('span', null, u.name + ' #' + u.id + (u.level ? ' · ' + u.level.join('–') : '')));
        b.addEventListener('click', function () { self.held = u; self.selected = null; self.mode = 'idle'; self.render(); });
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
        b.addEventListener('click', function () { self.load(e); });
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
      var done = function () { one('.sb-share').textContent = T.copied; setTimeout(function () { one('.sb-share').textContent = T.share; }, 1500); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(location.href).then(done, done); else done();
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
  Sandbox.prototype.waves = function (e) { return this.waveList(e).length; };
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
    var key = this.key(side, row, col), p = this.placed[key];
    var sel = this.placed[this.selected], foe = sel ? other(sel.side) : null;
    if (this.mode === 'move' && sel && !p && side === sel.side) { this.place('move', side, row, col); return; }
    if (this.mode === 'aim' && sel && this.lastCover && side === foe && this.lastCover.reach[absRow(foe, row)]) { this.place('aim', side, row, col); return; }
    if (p) { this.selected = key; this.mode = 'idle'; }
    else if (this.held && this.grid[row][col]) {
      this.placed[key] = {side: side, row: row, col: col, unitId: this.held.id, rank: this.defaultRank(this.held.id)};
      this.selected = key; this.held = null; this.mode = 'idle';
    } else { this.selected = null; this.mode = 'idle'; }
    this.render();
  };
  Sandbox.prototype.place = function (mode, side, row, col) {
    var p = this.placed[this.selected]; if (!p) { this.mode = 'idle'; return; }
    if (mode === 'move') { delete this.placed[this.selected]; p.row = row; p.col = col; this.selected = this.key(p.side, row, col); this.placed[this.selected] = p; }
    else this.landing[this.selected] = {row: row, col: col};
    this.mode = 'idle'; this.render();
  };
  Sandbox.prototype.toHash = function () {
    var self = this, parts = ['l=' + (this.grid === this.data.grid ? 2 : 1)];
    function encode(side, tag) {
      var items = Object.keys(self.placed).map(function (k) { return self.placed[k]; }).filter(function (p) { return p.side === side; })
        .map(function (p) { return self.gridId(p.row, p.col) + '.' + p.unitId + '.' + p.rank; });
      if (items.length) parts.push(tag + '=' + items.join(','));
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
      var e = byId(this.data.encounters, Number(params.e)), list = e ? this.waveList(e) : [];
      if (e) {
        this.wave = list.indexOf(Number(params.w)) >= 0 ? Number(params.w) : list[0];
        this.lastEncounter = e;  // keeps the wave when load() runs
        if (params.x) { this.encounter = e; this.paintEncounter(e); }  // the link carries the lineups themselves
        else this.load(e);  // a link that only names the encounter opens its preset
      }
    }
  };
  Sandbox.prototype.paintEncounter = function (e) {
    var waveSel = one('.sb-wave', this.root), list = this.waveList(e);
    waveSel.innerHTML = '';
    list.forEach(function (w, i) { var o = el('option', null, (w ? T.wave + ' ' + w : (list.length === 1 ? T.waveAll : T.waveUnlabelled)) + ' (' + (i + 1) + '/' + list.length + ')'); o.value = String(w); waveSel.appendChild(o); });
    waveSel.value = String(this.wave); waveSel.disabled = list.length <= 1;
    one('.sb-loaded', this.root).textContent = fmt(T.loaded, {name: e.name}) + ' · ' + fmt(T.level, {n: e.level}) + (e.slots ? ' · ' + fmt(T.slots, {n: e.slots}) : '');
  };

  function parse(el_) { try { return JSON.parse(el_.textContent); } catch (e) { return null; } }
  function mount() {
    all('.battle-lab').forEach(function (root) {
      var dataEl = one('script[type="application/json"]', root); if (!dataEl) return;
      var data = parse(dataEl); if (!data) return;
      root.classList.add('js');
      new Widget(root, data, root.getAttribute('data-prefix') || '');
    });
    var sandbox = one('.sandbox'); if (!sandbox) return;
    var base = sandbox.getAttribute('data-prefix') || '', lang = sandbox.getAttribute('data-lang');
    Promise.all(['units', 'abilities', 'encounters'].map(function (name) {
      return fetch(base + '/data/' + lang + '/battle-' + name + '.json').then(function (r) { return r.json(); });
    })).then(function (parts) {
      sandbox.classList.add('js');
      var grids = parts[0].grids;
      new Sandbox(sandbox, {units: parts[0].units, abilities: parts[1], encounters: parts[2].encounters, grid: grids['2'], grids: grids}, base);
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
})();
