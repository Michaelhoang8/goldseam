// How often does each way of reading a daily chart call the next week right?
//   node trend/measure.mjs time_series_covid19_confirmed_global.csv      writes trend/results.json and trend/days.json
import { readFileSync, writeFileSync } from 'node:fs';
import { DAY, RULES, answer, shape, sum, weekday } from './trend.js';

const here = (p) => new URL(p, import.meta.url);
const SHOW = ['Canada', 'US', 'United Kingdom', 'France', 'Germany', 'Italy', 'Spain', 'Sweden', 'Switzerland', 'Netherlands', 'Belgium', 'Poland', 'Brazil', 'Mexico', 'Argentina', 'Colombia', 'India', 'Japan', 'South Africa', 'Australia'];
const FLAT = 0.1, ENOUGH = 2800;

export function countries(csv) {
  const lines = csv.trim().split(/\r?\n/), cells = (l) => [...l.matchAll(/("([^"]*)"|[^,]*)(,|$)/g)].map((m) => m[2] ?? m[1]);
  const head = cells(lines[0]), dates = head.slice(4).filter(Boolean), [m, d, y] = dates[0].split('/').map(Number), total = new Map();
  for (const l of lines.slice(1)) {
    const c = cells(l), row = total.get(c[1]) || Array(dates.length).fill(0);
    for (let i = 0; i < dates.length; i++) row[i] += Number(c[i + 4] || 0);
    total.set(c[1], row);
  }
  return { start: Date.UTC(2000 + y, m - 1, d), daily: new Map([...total].map(([k, v]) => [k, v.map((x, i) => (i ? x - v[i - 1] : 0))])) };
}

export function measure({ start, daily }) {
  const right = Object.fromEntries(Object.keys(RULES).map((k) => [k, { right: 0, cant: 0, day: Array(7).fill(0) }]));
  const size = [[0, 0.05], [0.05, 0.1], [0.1, 0.2], [0.2, 0.4], [0.4, Infinity]].map(([a, b]) => ({ from: a, to: b === Infinity ? null : b, asked: 0, right: 0 }));
  const usual = { ordinary: { asked: 0, right: 0 }, beyond: { asked: 0, right: 0 } };
  let asked = 0, flat = 0; const dayAsked = Array(7).fill(0);
  for (const v of daily.values()) for (let t = 27; t + 7 < v.length; t++) {
    let ok = sum(v, t - 27, t + 1) >= ENOUGH;
    for (let i = t - 27; ok && i <= t + 7; i++) if (v[i] < 0) ok = false;
    const last = ok ? sum(v, t - 6, t + 1) : 0, next = ok ? sum(v, t + 1, t + 8) : 0;
    if (!last) continue;
    if (Math.abs(next / last - 1) < FLAT) { flat++; continue; }
    const truth = Math.sign(next - last), w = weekday(start + t * DAY);
    asked++; dayAsked[w]++;
    for (const [k, r] of Object.entries(RULES)) { const said = r.read(v, t); if (said === truth) { right[k].right++; right[k].day[w]++; } else if (!said) right[k].cant++; }
    const a = answer(v, t), moved = Math.abs(a.change ?? Infinity), hit = a.calls.week === truth;      // from nothing to something is the biggest change there is
    const b = size.find((s) => moved >= s.from && (s.to === null || moved < s.to));
    b.asked++; if (hit) b.right++;
    if (a.usual !== null && a.change !== null) { const u = usual[a.ordinary ? 'ordinary' : 'beyond']; u.asked++; if (hit) u.right++; }
  }
  return { countries: daily.size, days: daily.values().next().value.length, asked, flat, rules: Object.fromEntries(Object.entries(right).map(([k, r]) => [k, { right: r.right, cant: r.cant, day: r.day.map((x, i) => +(x / dayAsked[i]).toFixed(4)) }])), size, usual };
}

if (process.argv[1]?.endsWith('measure.mjs')) {
  const data = countries(readFileSync(process.argv[2], 'utf8')), r = measure(data);
  const at = (Date.UTC(2021, 5, 1) - data.start) / DAY - 1;
  r.week = Object.fromEntries(SHOW.map((c) => [c, shape(data.daily.get(c), data.start, at, 39).share.map((x) => +x.toFixed(3))]));
  writeFileSync(here('results.json'), JSON.stringify(r, null, 1) + '\n');
  writeFileSync(here('days.json'), JSON.stringify({ start: data.start, daily: Object.fromEntries(SHOW.map((c) => [c, data.daily.get(c)])) }) + '\n');
  console.log(r.asked, 'asked', r.flat, 'flat');
  for (const [k, x] of Object.entries(r.rules)) console.log(k, (x.right / r.asked * 100).toFixed(1), x.cant, x.day.map((d) => Math.round(d * 100)).join(' '));
  console.log(r.size.map((s) => `${s.from}: ${(s.right / s.asked * 100).toFixed(1)}% of ${s.asked}`).join(' | '), Object.entries(r.usual).map(([k, u]) => `${k} ${(u.right / u.asked * 100).toFixed(1)}% of ${u.asked}`).join(' '));
}
