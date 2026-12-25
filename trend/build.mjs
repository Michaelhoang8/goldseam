// Packs the page, its numbers and its lettering into one file: node trend/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';

const here = (p) => new URL(p, import.meta.url), text = (p) => readFileSync(here(p), 'utf8').replaceAll('\r\n', '\n');
const font = (n) => readFileSync(here(`fonts/${n}.woff2`)).toString('base64');

export function page() {
  const r = JSON.parse(text('results.json')), n = (x) => x.toLocaleString('en-CA'), pct = (k) => Math.round((r.rules[k].right / r.asked) * 100);
  const part = (s) => Math.round((s.right / s.asked) * 100), small = r.size[0], big = r.size[3];
  const put = {
    FAT: font('sniglet-latin-800-normal'), TEXT: font('mali-latin-500-normal'), BOLD: font('mali-latin-700-normal'),
    CODE: (text('trend.js') + text('page/page.js')).replaceAll('export ', ''), DATA: text('days.json').trim(), RESULTS: JSON.stringify(r),
    ASKED: n(r.asked), FLAT: n(r.flat), COUNTRIES: n(r.countries), DAYS: n(r.days), YESTERDAY: pct('yesterday'), WEEK: pct('week'), SMALL: part(small), BIG: part(big),
  };
  return text('page/source.html').replace(/@@([A-Z]+)@@/g, (_, k) => { if (!(k in put)) throw new Error(k); return put[k]; });
}

if (process.argv[1]?.endsWith('build.mjs')) writeFileSync(here('../site/trend.html'), page());
