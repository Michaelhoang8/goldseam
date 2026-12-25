
const $ = (id) => document.getElementById(id), LAND = Object.keys(DATA.daily), THE = { US: 'the US', 'United Kingdom': 'the United Kingdom', Netherlands: 'the Netherlands' };
const full = (x) => x.toLocaleString('en-CA', { maximumFractionDigits: 2 });
const short = (x) => { const a = Math.abs(x); return a < 1000 ? full(+x.toFixed(a < 10 ? 1 : 0)) : a < 1e6 ? `${+(x / 1000).toFixed(a < 9950 ? 1 : 0)}k` : `${+(x / 1e6).toFixed(1)}m`; };
const date = (t, o = { day: 'numeric', month: 'long', year: 'numeric' }) => new Date(t).toLocaleDateString('en-CA', { ...o, timeZone: 'UTC' });
const make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };

let n = 0;
const paint = [['#d9302c', '#94160f'], ['#f7b613', '#ad7600'], ['#1f63c4', '#113d80'], ['#1c8a4b', '#0d5329'], ['#ea7317', '#a04600']];
for (const word of 'Is it going up?'.split(' ')) {
  const w = make('span'); w.ariaHidden = 'true';
  for (const ch of word) { const i = make('i', '', ch), [c, d] = paint[n % 5]; i.style.cssText = `--c:${c};--d:${d};--r:${[-5, 4, -2, 6, -4, 3, 1][n % 7]}deg;--n:${n++}`; w.append(i); }
  $('title').append(w);
}

function calendar(box, values, start, from, to, fresh = Infinity, blanks = 0) {
  const top = Math.max(1, ...values.slice(from, to));
  box.replaceChildren(...DAYS.map((d) => { const h = make('span', 'h', d.slice(0, 3)); h.title = d; return h; }));
  for (let i = 0; i < weekday(start + from * DAY); i++) box.append(make('span'));
  for (let i = from; i < to; i++) {
    const t = start + i * DAY, c = make('div', `cell${weekday(t) > 4 ? ' end' : ''}${i >= fresh ? ' new' : ''}`), bar = make('s');
    bar.style.height = `${(Math.max(0, values[i]) / top) * 60}%`;
    c.title = `${date(t)}: ${full(values[i])}`;
    c.append(bar, make('b', '', short(values[i])), make('small', '', new Date(t).getUTCDate()));
    box.append(c);
  }
  for (let i = 0; i < blanks; i++) box.append(make('div', 'cell ask', '?'));
}

// The game
const played = { asked: 0, you: 0, week: 0, yesterday: 0 };
let now = null, seed = 7;
const rand = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
function fair(v, t) {
  if (sum(v, t - 27, t + 1) < 2800 || v.slice(t - 27, t + 8).some((x) => x < 0)) return false;
  const a = sum(v, t - 6, t + 1);
  return a > 0 && Math.abs(sum(v, t + 1, t + 8) / a - 1) >= 0.1;
}
function deal() {
  let land, t;
  do { land = LAND[Math.floor(rand() * LAND.length)]; t = 27 + Math.floor(rand() * (DATA.daily[land].length - 36)); } while (!fair(DATA.daily[land], t));
  now = { land, t, v: DATA.daily[land] };
  $('where').textContent = land; $('when').textContent = `up to ${date(DATA.start + t * DAY)}`;
  calendar($('cal'), now.v, DATA.start, t - 27, t + 1, Infinity, 7);
  $('more').disabled = $('less').disabled = false;
  $('outcome').textContent = 'Your call.';
  $('says').replaceChildren();
}
function call(up) {
  const { v, t } = now, last = sum(v, t - 6, t + 1), next = sum(v, t + 1, t + 8), truth = Math.sign(next - last), won = up === truth;
  $('more').disabled = $('less').disabled = true;
  calendar($('cal'), v, DATA.start, t - 27, t + 8, t + 1);
  $('outcome').textContent = `${won ? 'You got it.' : 'Not this time.'} It went ${truth > 0 ? 'up' : 'down'} by ${full(Math.round(Math.abs(next / last - 1) * 100))}%, from ${full(last)} to ${full(next)}.`;
  played.asked++; if (won) played.you++;
  $('says').replaceChildren(...Object.entries(RULES).map(([k, r]) => {
    const s = r.read(v, t), li = make('li'), ok = s === truth;
    if (ok && k in played) played[k]++;
    li.append(make('span', `dot ${ok ? 'y' : 'n'}`, ok ? '✓' : '✗'), make('span', '', r.name), make('em', '', s > 0 ? 'said more' : s < 0 ? 'said less' : 'no idea'));
    return li;
  }));
  $('score').textContent = `Out of ${played.asked}: you ${played.you}, whole weeks ${played.week}, yesterday ${played.yesterday}.`;
  $('next').focus({ preventScroll: true });
}
$('more').onclick = () => call(1); $('less').onclick = () => call(-1); $('next').onclick = deal;

// How often each was right
for (const [[k, r], c] of Object.entries(RULES).map((e, i) => [e, ['--red', '--orange', '--blue', '--green', '--blue'][i]])) {
  const row = make('div', 'bar'), track = make('div', 'track'), fill = make('i'), p = (RESULTS.rules[k].right / RESULTS.asked) * 100;
  fill.style.cssText = `width:${p}%;--c:var(${c})`; fill.append(make('b', '', `${Math.round(p)}%`)); track.append(fill, make('u'));
  row.append(make('span', '', r.name), track); $('bars').append(row);
}

// Their own numbers
const list = (a) => (a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a.at(-1)}`);
function mine() {
  const box = $('mineSays'), text = $('mine').value;
  box.replaceChildren();
  if (!text.trim()) { box.append(make('p', 'big', 'Waiting for your numbers'), make('p', '', 'Two weeks is enough to start. With five or more I can also tell you whether a change is bigger than usual.')); return; }
  const r = parse(text), a = answer(r.values), notes = make('ul', 'notes');
  notes.append(...r.notes.map((x) => make('li', '', x)));
  if (!a) { box.append(make('p', 'big', r.values.length ? `That's ${r.values.length} day${r.values.length > 1 ? 's' : ''}` : "I can't find a date and a number"), make('p', '', r.values.length ? 'I need at least 14 days in a row, so there are two whole weeks to compare.' : 'Put one day on each line, like 2026-01-05, 340.'), notes); return; }
  const p = a.change === null ? '' : `${full(Math.round(Math.abs(a.change) * 100))}%`;
  if (a.change === null) box.append(make('p', 'big', "There's nothing to compare with"), make('p', '', 'The week before adds up to 0.'));
  else {
    box.append(make('p', `big ${a.says}`, a.says === 'flat' ? 'It\'s level' : a.ordinary ? `${a.says === 'up' ? 'Up' : 'Down'} ${p}, but that's normal` : `${a.says === 'up' ? 'Up' : 'Down'} ${p}`));
    box.append(make('p', '', `The last seven days add up to ${full(+a.now.toFixed(2))}. The seven before were ${full(+a.before.toFixed(2))}.${a.usual === null ? ' I need five weeks to say whether that is unusual.' : a.says === 'flat' ? '' : a.ordinary ? ` It usually moves about ${full(Math.round(a.usual * 100))}% from one week to the next, so I wouldn't read much into this.` : ` It usually moves about ${full(Math.round(a.usual * 100))}% from one week to the next, so this is more than normal.`}`));
    const y = a.calls.yesterday;
    if (y && a.says !== 'flat' && y !== Math.sign(a.change)) box.append(make('p', '', `Going by yesterday, you'd have said it was ${y > 0 ? 'rising' : 'falling'}.`));
  }
  const cal = make('div', 'cal'), len = r.values.length;
  calendar(cal, r.values, r.start, Math.max(0, len - 28), len);
  box.append(cal);
  const s = shape(r.values, r.start), low = DAYS.filter((_, i) => s.share[i] < 0.75), high = DAYS.filter((_, i) => s.share[i] > 1.25), many = (d) => list(d.map((x) => `${x}s`));
  if (s.weeks >= 3 && (low.length || high.length)) { const q = make('p', '', `${low.length ? `${many(low)} usually run quiet` : ''}${low.length && high.length ? ', and ' : ''}${high.length ? `${many(high)} usually run busy` : ''}. Compare a ${low[0] || high[0]} with last ${low[0] || high[0]}, not with the day before.`); q.style.marginTop = '14px'; box.append(q); }
  box.append(notes);
}
$('mine').oninput = mine;
$('clear').onclick = () => { $('mine').value = ''; mine(); $('mine').focus(); };
$('sample').onclick = () => { const v = DATA.daily.Germany, end = (Date.UTC(2021, 9, 24) - DATA.start) / DAY; $('mine').value = v.slice(end - 55, end + 1).map((x, i) => `${new Date(DATA.start + (end - 55 + i) * DAY).toISOString().slice(0, 10)}, ${x}`).join('\n'); mine(); };

// The shape of the week
$('names').append(...DAYS.map((d) => make('span', '', d.slice(0, 3))));
$('land').append(...Object.keys(RESULTS.week).map((c) => new Option(c, c)));
$('week').append(...DAYS.map((_, i) => { const d = make('div', i > 4 ? 'end' : ''); d.append(make('b')); return d; }));
function week() {
  const c = $('land').value, s = RESULTS.week[c], top = Math.max(...s), low = s.indexOf(Math.min(...s)), high = s.indexOf(top), none = DAYS.filter((_, i) => s[i] < 0.03);
  [...$('week').children].forEach((d, i) => { d.style.height = `${(s[i] / top) * 84}%`; d.firstChild.textContent = `${Math.round(s[i] * 100)}%`; });
  $('weekSays').textContent = none.length ? `In ${THE[c] || c}, almost nothing was reported on ${list(none.map((x) => `${x}s`))}. It all landed on ${DAYS[high]}, which looked ${top.toFixed(1)} times as busy as an average day.` : `In ${THE[c] || c}, ${DAYS[high]}s came in ${Math.round((top - 1) * 100)}% above an average day and ${DAYS[low]}s ${Math.round((1 - s[low]) * 100)}% below.`;
}
$('land').onchange = week; $('land').value = 'Sweden';
week(); mine(); deal();
