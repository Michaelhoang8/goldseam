// Is it going up? Reads a run of daily numbers without being fooled by the day of the week.
export const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
export const DAY = 86400000;
export const weekday = (t) => (new Date(t).getUTCDay() + 6) % 7;
export const sum = (a, from, to) => { let s = 0; for (let i = from; i < to; i++) s += a[i]; return s; };

// The five ways people read a daily chart. Each looks only at day t and before, and says up (1), down (-1) or can't tell (0).
export const RULES = {
  yesterday: { name: 'Today against yesterday', needs: 2, read: (v, t) => Math.sign(v[t] - v[t - 1]) },
  sameday: { name: 'Today against the same day last week', needs: 8, read: (v, t) => Math.sign(v[t] - v[t - 7]) },
  three: { name: 'Last 3 days against the 3 before', needs: 6, read: (v, t) => Math.sign(sum(v, t - 2, t + 1) - sum(v, t - 5, t - 2)) },
  week: { name: 'Last 7 days against the 7 before', needs: 14, read: (v, t) => Math.sign(sum(v, t - 6, t + 1) - sum(v, t - 13, t - 6)) },
  fortnight: { name: 'Last 14 days against the 14 before', needs: 28, read: (v, t) => Math.sign(sum(v, t - 13, t + 1) - sum(v, t - 27, t - 13)) },
};

const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
const utc = (y, m, d) => { const t = Date.UTC(y, m - 1, d), x = new Date(t); return x.getUTCMonth() === m - 1 && x.getUTCDate() === d ? t : NaN; };

export function parseNumber(s) {
  const x = s.trim().replace(/^[$£€]\s*/, '').replace(/\s/g, '');
  if (!/^-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$/.test(x)) return NaN;
  return Number(x.replaceAll(',', ''));
}

function parseDate(s, dayFirst) {
  const x = s.trim().replace(/^(mon|tue|wed|thu|fri|sat|sun)[a-z]*,?\s+/i, '');
  let m = x.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T ].*)?$/);
  if (m) return utc(+m[1], +m[2], +m[3]);
  m = x.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})$/);
  if (m) { const y = +m[3] < 100 ? 2000 + +m[3] : +m[3]; return dayFirst ? utc(y, +m[2], +m[1]) : utc(y, +m[1], +m[2]); }
  m = x.match(/^([a-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})$/i) || (x.match(/^(\d{1,2})[\s-]+([a-z]{3})[a-z]*\.?[\s-]+(\d{4})$/i) || []).map((v, i, a) => [a[0], a[2], a[1], a[3]][i]);
  return m && m.length && MONTHS.includes(m[1].toLowerCase()) ? utc(+m[3], MONTHS.indexOf(m[1].toLowerCase()) + 1, +m[2]) : NaN;
}

// Rows copied from a spreadsheet: a date and a number on each line. Says what it couldn't use instead of guessing.
export function parse(text) {
  const rows = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).map((line) => {
    const tab = line.split(/\t|;/);
    if (tab.length > 1) return { line, date: tab[0], value: tab[1] };
    const m = line.match(/^"?((?:[a-z]+,?\s+)?(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[T ][\d:.]+Z?)?|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|[a-z]+\.?\s+\d{1,2},?\s+\d{4}|\d{1,2}[\s-]+[a-z]+[\s-]+\d{4}))"?\s*[,\s]\s*(.+)$/i);
    if (m) return { line, date: m[1], value: m[2].replace(/^"|"$/g, '') };
    const two = line.match(/^(\S+)\s+(\S+)$/);
    return two ? { line, date: two[1], value: two[2] } : { line, date: line, value: '' };
  });
  const slashed = rows.map((r) => r.date.trim().match(/^(\d{1,2})[-/.](\d{1,2})[-/.]\d{2,4}$/)).filter(Boolean);
  const dayFirst = slashed.some((m) => +m[1] > 12), monthFirst = slashed.some((m) => +m[2] > 12);
  const notes = [], bad = [], by = new Map();
  if (slashed.length) notes.push(dayFirst && monthFirst ? 'Some dates put the day first and some the month, so those that made no sense were left out.' : dayFirst ? 'The dates put the day first.' : monthFirst ? 'The dates put the month first.' : 'The dates could be read two ways. I took the month as coming first.');
  let twice = 0;
  rows.forEach((r, i) => {
    const t = parseDate(r.date, dayFirst && !monthFirst), v = parseNumber(r.value);
    if (Number.isNaN(t) || Number.isNaN(v)) { if (i > 0 || /\d/.test(r.line)) bad.push(r.line); return; }
    if (by.has(t)) twice++;
    by.set(t, (by.get(t) || 0) + v);
  });
  if (bad.length) notes.push(`${bad.length} line${bad.length > 1 ? "s aren't" : " isn't"} a date and a number, so left out: “${bad[0].slice(0, 40)}”.`);
  if (twice) notes.push(`${twice} line${twice > 1 ? 's' : ''} repeated a date, so I added them together.`);
  const times = [...by.keys()].sort((a, b) => a - b);
  if (!times.length) return { start: null, values: [], notes, missing: 0 };
  const values = [];
  let missing = 0;
  for (let t = times[0]; t <= times.at(-1) && values.length < 20000; t += DAY) { if (!by.has(t)) missing++; values.push(by.get(t) || 0); }
  if (missing) notes.push(`${missing} day${missing > 1 ? 's have' : ' has'} no line, so counted as 0.`);
  return { start: times[0], values, notes, missing };
}

// How each day of the week usually compares with the average day, over the last eight weeks. 1 is average.
export function shape(values, start, t = values.length - 1, weeks = 8) {
  const n = Math.min(weeks, Math.floor((t + 1) / 7)), from = t + 1 - n * 7, day = Array(7).fill(0);
  for (let i = from; i <= t; i++) day[weekday(start + i * DAY)] += values[i];
  const all = day.reduce((a, b) => a + b, 0);
  return { weeks: n, share: day.map((x) => (all > 0 ? (x / all) * 7 : 0)) };
}

// The answer: this week against last, and whether that's more than it usually moves.
export function answer(values, t = values.length - 1) {
  if (t < 13) return null;
  const now = sum(values, t - 6, t + 1), before = sum(values, t - 13, t - 6), change = before > 0 ? now / before - 1 : null;
  const moves = [];
  for (let w = 1; w <= 8 && t - 7 * (w + 2) + 1 >= 0; w++) { const a = sum(values, t - 7 * (w + 1) + 1, t - 7 * w + 1), b = sum(values, t - 7 * (w + 2) + 1, t - 7 * (w + 1) + 1); if (b > 0) moves.push(Math.abs(a / b - 1)); }
  moves.sort((a, b) => a - b);
  const usual = moves.length >= 3 ? (moves[(moves.length - 1) >> 1] + moves[moves.length >> 1]) / 2 : null;
  const says = change === null ? null : Math.abs(change) < 0.02 ? 'flat' : change > 0 ? 'up' : 'down';
  return { now, before, change, usual, weeks: moves.length, says, ordinary: usual !== null && change !== null && Math.abs(change) <= usual, calls: Object.fromEntries(Object.entries(RULES).map(([k, r]) => [k, t + 1 >= r.needs ? r.read(values, t) : null])) };
}
