/* Runs attack() from bnrr/site/static/battle.js over every ability and every cell and prints what it covers.
   tests/test_battle.py compares the output with battle.coverage in Python (bnrr/site/battle.py): the two must
   agree cell for cell.

   Under node:   node tests/js/coverage.js < cases.json        (stdin: {"abilities": {id: area}, "grid": [[...]]})
   In a page:    loaded as a script, it only defines bnrrCoverage(bnrr, abilities, grid). */
'use strict';

/* What every ability covers from every cell of both sides, and — where it can be aimed — with every cell of the
   opposing side as its landing cell. Key: "<id>|<side>|<row>|<col>|<landing row>.<landing col>", the landing
   being "-" when the attack lands by itself. The same walk as battle.coverage_cases in Python. */
function bnrrCoverage(bnrr, abilities, grid) {
  const out = {};
  const cells = [];
  grid.forEach((flags, row) => flags.forEach((flag, col) => { if (flag === 1) cells.push([row, col]); }));
  const norm = (cover) => {
    const hits = {};
    Object.keys(cover.hits).forEach((key) => { const hit = cover.hits[key]; hits[key] = [hit.pct, hit.weight, hit.target]; });
    return {
      reach: Object.keys(cover.reach).map(Number).sort(), near: Object.keys(cover.near).map(Number).sort(), hits: hits,
      landing: cover.landing, inset: cover.inset, clipped: cover.clipped, numbers: cover.numbers, fixed: cover.fixed, back: cover.back,
    };
  };
  Object.keys(abilities).forEach((id) => {
    const ability = abilities[id];
    ['own', 'enemy'].forEach((side) => {
      const foe = bnrr.other(side);
      cells.forEach(([row, col]) => {
        const at = bnrr.absRow(side, row), name = id + '|' + side + '|' + row + '|' + col + '|';
        out[name + '-'] = norm(bnrr.attack(ability, at, col, null, grid));
        if (ability.type !== 1 && ability.dir !== 2) {
          cells.forEach(([foeRow, foeCol]) => {
            out[name + bnrr.absRow(foe, foeRow) + '.' + foeCol] = norm(bnrr.attack(ability, at, col, {R: bnrr.absRow(foe, foeRow), col: foeCol}, grid));
          });
        }
      });
    });
  });
  return out;
}

if (typeof require === 'function' && typeof process !== 'undefined' && process.versions && process.versions.node) {
  const fs = require('fs');
  const path = require('path');
  const bnrr = require(path.join(__dirname, '..', '..', 'bnrr', 'site', 'static', 'battle.js'));
  const input = JSON.parse(fs.readFileSync(0, 'utf8'));
  process.stdout.write(JSON.stringify(bnrrCoverage(bnrr, input.abilities, input.grid)));
}
