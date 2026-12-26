// Dudaklar: metin -> ağız şekilleri -> kaydın içindeki yerleri.
// Türkçe şekiller TalkingHead'in lipsync-tr modülünden (ben yazdım), İngilizce photo2avatar'dan gelir.
import { LipsyncTr } from './vendor/talkinghead/lipsync-tr.mjs';
import { split } from './vendor/photo2avatar/lips.js';

const tr = new LipsyncTr();
const GUC = { aa: 0.95, E: 0.85, I: 0.8, O: 0.95, U: 0.95, PP: 1, FF: 1, TH: 0.8, DD: 0.55, kk: 0.45, CH: 0.85, SS: 0.75, nn: 0.5, RR: 0.5 };
const UNLU = ['aa', 'E', 'I', 'O', 'U'];
const HECE = 0.082;                                          // konuşma hızında 1 birimlik ses (sn)
const rampa = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x));

/** Ekrandaki yazının kayıtta okunan hâli (content/okunus.json; tools/voice/speak.py ile aynı kural). */
export function okunan(soz, tablo = {}) {
  for (const y of Object.keys(tablo).sort((a, b) => b.length - a.length)) soz = soz.replace(new RegExp(`(^|[^\\p{L}\\p{N}_])${y.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?!\\d)`, 'gu'), (_, on) => on + tablo[y]);
  return soz;
}

/** Kelimeler: { text, at, sekil: [[şekil, başlangıç, süre]], boy, pause }. */
export function kelimeler(metin, dil) {
  if (dil !== 'tr') return split(metin, dil).map((w) => { let t = 0; const sekil = w.phones.map(([v, d]) => { t += d * 1.25; return [v, t - d * 1.25, d * 1.25]; }); return { text: w.text, at: w.at, sekil, boy: t, pause: w.pause }; });
  const l = [];
  for (const m of metin.matchAll(/[\p{L}\p{M}\p{N}'’]+/gu)) {
    const { visemes, times, durations } = tr.wordsToVisemes(tr.preProcessText(m[0])), ara = metin.slice(m.index + m[0].length).match(/^[^\p{L}\p{N}]*/u)[0];
    if (!visemes.length) continue;
    l.push({ text: m[0], at: m.index, sekil: visemes.map((v, i) => [v, times[i], durations[i]]), boy: Math.max(...times.map((t, i) => t + durations[i])), pause: /[.!?…]/.test(ara) ? 3 : /[,;:–—()\n]/.test(ara) ? 1.6 : 0.15 });
  }
  if (l.length) l[l.length - 1].pause = 0;
  return l;
}

/** Kayıt yokken kelimeler konuşma hızında dizilir. */
export function yerlestir(l) {
  let t = 0;
  for (const w of l) { w.start = t; w.end = t += w.boy * HECE; t += w.pause * HECE; }
}

/** Kaydın 10 ms'lik dilimleri: ses (yükseklik, 0..1) ve tis (s, ş, ç gibi tıslama, 0..1). */
export function dinle(x, hiz) {
  const s = Math.max(1, Math.round(hiz / 22050)), adim = Math.round(hiz / 100 / s) * s, n = Math.floor(x.length / adim), ses = new Float32Array(n), tis = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let e = 1e-9, h = 0;
    for (let k = i * adim + s; k < (i + 1) * adim; k += s) { e += x[k] * x[k]; h += (x[k] - x[k - s]) ** 2; }
    ses[i] = Math.sqrt((e * s) / adim);
    tis[i] = h / e / 2;
  }
  const tepe = Float32Array.from(ses).sort()[Math.floor(n * 0.95)] || 1;
  for (let i = 0; i < n; i++) { ses[i] = Math.min(1, ses[i] / tepe); tis[i] = Math.min(1, tis[i]) * Math.min(1, Math.sqrt(ses[i]) * 2); }
  return { ses, tis, adim: adim / hiz };
}

/** Her sesi kayıttaki yerine oturtur (süreli Viterbi): ünlü sesin yüksek, s/ş/ç tıslamalı, p/b/t/k kısık olduğu yere gelir;
 *  kelime aralarındaki sessizlik durak olur. */
export function hizala(l, { ses, tis, adim }) {
  const n = ses.length, D = [];                              // birimler: { tur, boy (dilim), w, i: [şekiller] }; tur 0 durak
  const durak = (ceza) => D.push({ tur: 0, ceza });
  durak(0);
  for (const w of l) {
    w.sekil.forEach(([v, t, d], i) => {
      const o = D[D.length - 1];
      if (i && o.t === t) o.i.push(i);                       // ö: U ile O aynı anda
      else D.push({ tur: UNLU.includes(v) ? 1 : v === 'SS' || v === 'CH' ? 2 : v === 'PP' || v === 'DD' || v === 'kk' ? 3 : 4, t, d, w, i: [i] });
    });
    durak(w.pause > 1 ? 0 : 0.7);
  }
  D[D.length - 1].ceza = 0;
  let duyulan = 0;
  for (const v of ses) if (v > 0.08) duyulan++;
  const birim = duyulan / l.reduce((a, w) => a + w.boy, 0), m = D.length;
  const bedel = [(a) => (a > 0.08 ? 0.4 + a : 0), (a, h) => 0.9 * (1 - a) + 1.3 * h, (a, h) => 1.1 * (1 - h), (a, h) => 0.75 * a + 0.5 * h, (a, h) => 0.25 + 0.5 * Math.abs(a - 0.55) + 0.8 * h]
    .map((f) => { const c = new Float64Array(n + 1); for (let i = 0; i < n; i++) c[i + 1] = c[i] + f(ses[i], tis[i]); return c; });
  let once = new Float64Array(n + 1).fill(Infinity);
  once[0] = 0;
  const geri = D.map((b) => {
    const c = bedel[b.tur], simdi = new Float64Array(n + 1).fill(Infinity), g = new Int32Array(n + 1);
    if (!b.tur) {                                            // durak: boyu serbest, sıfır da olur
      let en = Infinity, k = 0;
      for (let t = 0; t <= n; t++) {
        if (once[t] - c[t] < en) { en = once[t] - c[t]; k = t; }
        simdi[t] = en + c[t] + b.ceza; g[t] = k;
        if (once[t] < simdi[t]) { simdi[t] = once[t]; g[t] = t; }
      }
    } else {
      const bek = Math.max(2, b.d * birim), uzun = Math.min(40, Math.ceil(bek * 3)), ceza = Array.from({ length: uzun + 1 }, (_, d) => 1.6 * Math.log(Math.max(d, 0.1) / bek) ** 2);
      for (let t = 2; t <= n; t++) for (let d = 2; d <= uzun && d <= t; d++) { const h = once[t - d] + c[t] - c[t - d] + ceza[d]; if (h < simdi[t]) { simdi[t] = h; g[t] = t - d; } }
    }
    once = simdi;
    return g;
  });
  if (once[n] === Infinity) return false;                    // kayıt metne göre fazla kısa
  for (let i = m - 1, t = n; i >= 0; i--) {
    const b = D[i], a = geri[i][t];
    if (b.tur) { b.w.yer ??= []; for (const k of b.i) b.w.yer[k] = [a * adim, t * adim]; }
    t = a;
  }
  for (const w of l) { w.start = w.yer[0][0]; w.end = w.yer[w.yer.length - 1][1]; }
  return true;
}

/** t anındaki ağız: { viseme_aa: 0.8, ... } */
export class DudakIzi {
  constructor(l, ses = null) {
    this.ses = ses;
    this.anlar = l.flatMap((w) => { const o = (w.end - w.start) / w.boy; return w.sekil.map(([v, t, d], i) => [v, ...(w.yer?.[i] ?? [w.start + t * o, w.start + (t + d) * o])]); });
    this.end = l.length ? l[l.length - 1].end + 0.1 : 0;
  }

  at(t) {
    const c = {};
    let kapali = 0, top = 0;
    for (const [v, a, b] of this.anlar) {
      if (a - 0.08 > t) break;
      if (b + 0.1 < t) continue;
      const d = b - a, gir = Math.min(0.07, 0.25 * d + 0.025), cik = Math.min(0.09, 0.25 * d + 0.03);      // kısa seste kısa geçiş: şekiller birbirine karışmaz
      const w = rampa((t - a + gir) / (1.6 * gir)) * rampa((b + cik - t) / (1.6 * cik)) * GUC[v];
      c[v] = Math.max(c[v] ?? 0, w);
      if (v === 'PP' || v === 'FF') kapali = Math.max(kapali, w);
    }
    const g = this.ses ? this.ses[Math.floor(t * 100)] ?? 0 : 0.7, out = {};
    for (const v in c) {
      if (v !== 'PP' && v !== 'FF') c[v] *= 1 - 0.92 * kapali;                                              // p, b, m, f, v: dudak gerçekten kapanır
      if (UNLU.includes(v)) c[v] *= 0.6 + 0.5 * g;
      top += c[v];
    }
    for (const v in c) out[`viseme_${v}`] = Math.min(1, c[v] / Math.max(1, top));
    return out;
  }
}
