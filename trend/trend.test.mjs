import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DAY, RULES, answer, parse, parseNumber, shape, sum, weekday } from './trend.js';
import { countries, measure } from './measure.mjs';
import { page } from './build.mjs';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const JAN5 = Date.UTC(2026, 0, 5);            // a Monday

test('dates and numbers copied from a spreadsheet are read', () => {
  assert.equal(weekday(JAN5), 0);
  for (const s of ['2026-01-05,1,234\n2026-01-06,900', '5 Jan 2026;1,234\n6 Jan 2026;900', 'Date\tSales\nMon Jan 5, 2026\t$1,234\nJan 6, 2026\t900', '2026-01-05,"1,234"\n2026-01-06,"900"']) {
    const r = parse(s);
    assert.deepEqual([r.start, r.values], [JAN5, [1234, 900]], s);
  }
  assert.equal(parseNumber('1,23'), NaN);
  assert.equal(parseNumber('-3.5'), -3.5);
});

test('it says what it had to assume, and what it left out', () => {
  assert.match(parse('13/01/2026\t90\n05/01/2026\t10').notes[0], /day first/);
  assert.match(parse('1/5/2026 40\n1/6/2026 41').notes[0], /two ways/);
  assert.match(parse('2026-01-05,4\n2026-02-30,4').notes[0], /left out/);
  assert.match(parse('2026-01-05,4\n2026-01-05,6').notes[0], /added them together/);
  const gap = parse('2026-01-05,4\n2026-01-07,6');
  assert.deepEqual([gap.values, gap.missing], [[4, 0, 6], 1]);
  assert.equal(parse('hello').start, null);
});

test('a level business with quiet weekends is called level, whatever day it is', () => {
  const v = Array.from({ length: 70 }, (_, i) => (weekday(JAN5 + i * DAY) > 4 ? 40 : 100));
  for (let t = 40; t < 70; t++) assert.equal(answer(v, t).says, 'flat');
  assert.equal(RULES.yesterday.read(v, 5), -1);                 // Saturday looks like a crash
  assert.equal(RULES.yesterday.read(v, 7), 1);                  // and Monday like a boom
  const s = shape(v, JAN5);
  assert.ok(Math.abs(s.share[0] - 100 / (580 / 7)) < 1e-9 && Math.abs(sum(s.share, 0, 7) - 7) < 1e-9);
});

test('a real rise is told apart from the usual wobble', () => {
  const v = Array.from({ length: 70 }, (_, i) => 100 + [0, 8, 1, 9, 0, 8, 2, 9, 1, 5][Math.floor(i / 7)]);
  const calm = answer(v, 69);
  assert.ok(calm.ordinary && calm.says === 'up');
  for (let i = 63; i < 70; i++) v[i] = 160;
  const risen = answer(v, 69);
  assert.ok(!risen.ordinary && risen.change > 0.5);
  assert.equal(answer(v, 5), null);
});

test('a rule never looks past today', () => {
  const v = Array.from({ length: 60 }, (_, i) => (i * 37) % 101), w = v.map((x, i) => (i > 40 ? 9e9 : x));
  for (const r of Object.values(RULES)) assert.equal(r.read(v, 40), r.read(w, 40));
  assert.deepEqual(answer(v, 40), answer(w, 40));
});

test('scoring: a steady rise is called right by every rule, and provinces are added up', () => {
  const days = Array.from({ length: 60 }, (_, i) => `1/${i + 1}/20`), run = (k) => days.map((_, i) => k * Math.round(1000 * 1.05 ** i)).join(',');
  const c = countries(`Province/State,Country/Region,Lat,Long,1/22/20,${days.slice(1).join(',')}\nA,"Korea, South",1,2,${run(1)}\nB,"Korea, South",1,2,${run(2)}`);
  assert.equal(c.daily.get('Korea, South')[1], 150);
  const r = measure(c);
  assert.ok(r.asked > 0 && Object.values(r.rules).every((x) => x.right === r.asked));
});

test('the saved results agree with themselves', () => {
  const r = JSON.parse(read('results.json'));
  assert.equal(r.size.reduce((a, s) => a + s.asked, 0), r.asked);
  assert.equal(r.size.reduce((a, s) => a + s.right, 0), r.rules.week.right);
  assert.ok(Object.values(r.rules).every((x) => x.right <= r.rules.week.right));
});

test('the committed page is current', () => assert.equal(read('../site/trend.html'), page()));
