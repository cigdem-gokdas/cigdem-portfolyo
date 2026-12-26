// Sayfa: içerik, düğmeler, pop-up ve dil. 3B açılamazsa aynı içerik düğmelerle yine gezilir.
import { sesli } from './voice.js';

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), attrs);
  e.append(...kids.flat().filter((k) => k != null && k !== false));
  return e;
};
const ARAYUZ = {
  tr: { geri: 'Listeye dön', kapat: 'Kapat', dinle: 'Tekrar anlat', git: 'Projeye git', onceki: 'Önceki', sonraki: 'Sonraki', acik: 'Ses açık', kapali: 'Ses kapalı', bolumler: 'Bölümler', yuk: 'Oda hazırlanıyor', dil: 'Switch to English' },
  en: { geri: 'Back to the list', kapat: 'Close', dinle: 'Tell me again', git: 'Open project', onceki: 'Previous', sonraki: 'Next', acik: 'Sound on', kapali: 'Sound off', bolumler: 'Sections', yuk: 'Getting the room ready', dil: 'Türkçeye geç' },
};
const { body } = document;

async function main() {
  const [site, kayitlar] = await Promise.all(['site', 'voice'].map((f) => fetch(`./content/${f}.json`).then((r) => r.json())));
  let dil = localStorage.getItem('dil') ?? (navigator.language?.startsWith('tr') ? 'tr' : 'en');
  const c = (x) => (x == null ? '' : typeof x === 'object' && !Array.isArray(x) ? x[dil] ?? '' : x), u = (k) => ARAYUZ[dil][k];
  const ses = sesli($('balon'), kayitlar);
  let dunya = null, acikBolum = null, acikOge = null, icerden = false;

  // --- pop-up ---------------------------------------------------------------------------------------------
  const etiketler = (l) => l?.length ? el('ul', { className: 'etiketler' }, l.map((t) => el('li', {}, c(t)))) : null;
  const rozet = (o) => o.badge ? el('span', { className: 'rozet' }, c(o.badge)) : null;
  const dugme = (ad, cls, is) => { const b = el('button', { type: 'button', className: cls }, ad); b.addEventListener('click', is); return b; };
  const anlat = () => acikOge ? ses.soyle(`${acikBolum.id}-${acikOge.id}`, c(acikOge.say), dil) : ses.soyle(acikBolum.id, c(acikBolum.say), dil);

  function kart(b, o, i) {
    const k = dugme('', 'kart', () => git(b.id, o.id));
    k.style.setProperty('--i', i);
    k.append(el('span', { className: 'kart-bas' }, el('strong', {}, c(o.title)), rozet(o) ?? ''), el('span', { className: 'meta' }, c(o.meta)));
    return k;
  }
  function icerik(b, o) {
    if (o) {
      const n = b.items.indexOf(o), git2 = (d) => () => git(b.id, b.items[(n + d + b.items.length) % b.items.length].id, true);
      return [
        el('header', { className: 'ust' }, dugme(`‹ ${c(b.title)}`, 'geri', () => git(b.id)), kapatici()),
        el('h2', {}, c(o.title), ' ', rozet(o)), el('p', { className: 'meta' }, c(o.meta)),
        o.text && el('p', { className: 'metin' }, c(o.text)),
        o.bullets && el('ul', { className: 'maddeler' }, c(o.bullets).map((m) => el('li', {}, m))),
        etiketler(o.tech),
        el('div', { className: 'alt' }, o.url && el('a', { className: 'ana', href: o.url, target: '_blank', rel: 'noopener' }, u('git')), dugme(u('dinle'), 'yan', anlat)),
        el('nav', { className: 'gezin' }, dugme(`‹ ${u('onceki')}`, '', git2(-1)), el('span', {}, `${n + 1} / ${b.items.length}`), dugme(`${u('sonraki')} ›`, '', git2(1))),
      ];
    }
    return [
      el('header', { className: 'ust' }, el('h2', {}, c(b.title)), kapatici()),
      b.text && el('p', { className: 'metin' }, c(b.text)),
      b.facts && el('dl', { className: 'bilgi' }, b.facts.map((f) => el('div', {}, el('dt', {}, c(f.k)), el('dd', {}, c(f.v))))),
      b.items && el('div', { className: 'kartlar' }, b.items.map((x, i) => kart(b, x, i))),
      b.groups && el('div', { className: 'gruplar' }, b.groups.map((g) => el('section', {}, el('h3', {}, c(g.name)), etiketler(g.items)))),
      b.links && el('div', { className: 'kartlar' }, b.links.map((l, i) => { const a = el('a', { className: 'kart', href: l.url, target: l.url.startsWith('http') ? '_blank' : '', rel: 'noopener' }, el('span', { className: 'kart-bas' }, el('strong', {}, c(l.k))), el('span', { className: 'meta' }, l.v)); a.style.setProperty('--i', i); return a; })),
      el('div', { className: 'alt' }, dugme(u('dinle'), 'yan', anlat)),
    ];
  }
  function kapatici() { const k = dugme('×', 'kapat', kapat); k.setAttribute('aria-label', u('kapat')); return k; }
  function ciz(odakla = true) {
    const p = $('popup');
    p.hidden = !acikBolum;
    if (!acikBolum) return;
    p.replaceChildren(...icerik(acikBolum, acikOge).filter(Boolean));
    p.setAttribute('aria-label', c(acikOge?.title ?? acikBolum.title));
    p.scrollTop = 0;
    p.style.animation = 'none'; void p.offsetWidth; p.style.animation = '';
    if (odakla) p.focus({ preventScroll: true });
  }

  // --- gezinme: adres çubuğu #bolum veya #bolum/oge ---------------------------------------------------------
  function git(b, o, yerine) {
    const h = `#${b}${o ? `/${o}` : ''}`;
    icerden = true;
    if (yerine) { history.replaceState(null, '', h); goster(); } else if (location.hash === h) goster(); else location.hash = h;
  }
  function kapat() { if (location.hash) history.pushState(null, '', location.pathname + location.search); goster(); }

  async function goster() {
    const [bid, oid] = location.hash.slice(1).split('/'), bolum = site.sections.find((x) => x.id === bid) ?? null, oge = bolum?.items?.find((x) => x.id === oid) ?? null;
    const ayni = bolum && bolum === acikBolum;
    document.title = bolum ? `${c(oge?.title ?? bolum.title)} · ${site.name}` : site.name;
    ses.sus();
    if (!bolum) {
      const eski = acikBolum;
      acikBolum = acikOge = null;
      ciz();
      body.classList.remove('acik', 'yolda');
      dunya?.ac(false);
      dunya?.evine();
      if (eski && icerden) eski.dugme.focus({ preventScroll: true });
      return;
    }
    if (ayni) {
      acikOge = oge;
      ciz();
      dunya?.avatar?.oynat(oge ? 'Present' : 'Nod');
      anlat();
      return;
    }
    acikBolum = acikOge = null;
    ciz();
    body.classList.remove('acik');
    body.classList.add('yolda');
    dunya?.ac(false);
    if (dunya) { dunya.kaydir = dunya.esyalar.find((e) => e.id === bolum.id).dur.x; if (!await dunya.git(bolum.id)) return; }
    body.classList.remove('yolda');
    body.classList.add('acik');
    acikBolum = bolum;
    acikOge = oge;
    dunya?.ac(true);
    ciz();
    anlat();
  }

  // --- düğmeler ve dil ---------------------------------------------------------------------------------------
  for (const b of site.sections) { b.dugme = dugme('', 'bolum', () => git(b.id)); $('bolumler').append(b.dugme); }
  function yaz() {
    document.documentElement.lang = dil;
    $('ad').textContent = site.name;
    $('rol').textContent = c(site.role);
    for (const b of site.sections) b.dugme.textContent = c(b.title);
    $('bolumler').setAttribute('aria-label', u('bolumler'));
    $('ses').textContent = ses.acik ? u('acik') : u('kapali');
    $('ses').setAttribute('aria-pressed', ses.acik);
    $('dil').textContent = dil === 'tr' ? 'EN' : 'TR';
    $('dil').setAttribute('aria-label', u('dil'));
    $('yukleniyor-yazi').textContent = u('yuk');
  }
  $('ses').addEventListener('click', () => { ses.ac(!ses.acik); yaz(); });
  $('dil').addEventListener('click', () => {
    dil = dil === 'tr' ? 'en' : 'tr';
    localStorage.setItem('dil', dil);
    yaz();
    ses.sus();
    if (acikBolum) { ciz(false); anlat(); } else if (!body.classList.contains('yolda')) ses.soyle('karsilama', c(site.say.karsilama), dil);
  });
  $('ad').addEventListener('click', () => { if (location.hash) kapat(); });
  addEventListener('hashchange', goster);
  addEventListener('popstate', () => { if (!location.hash) goster(); });
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && acikBolum) { if (acikOge) git(acikBolum.id); else kapat(); } });
  yaz();

  try {
    const { Dunya } = await import('./world.js');
    await document.fonts.load('700 50px "Gabarito Variable"').catch(() => {});
    const d = new Dunya($('sahne'), site.sections, {
      sec: (id) => git(id), tik: () => ses.tik(),
      dokun: () => { if (acikBolum) return; d.avatar.ruh = 'mutlu'; d.avatar.oynat(Math.random() < 0.5 ? 'Cheer' : 'Wave').then(() => { d.avatar.ruh = 'sakin'; }); ses.soyle('dokun', c(site.say.dokun), dil); },
    });
    d.balon = $('balon');
    body.classList.add('oda');
    await d.yukle('./assets/avatar.glb', (e) => { if (e.total) $('yuzde').style.transform = `scaleX(${e.loaded / e.total})`; });
    dunya = d;
    ses.avatar = d.avatar;
    if (/[?&]test/.test(location.search)) window.dunya = d;
  } catch (e) { console.warn('3B oda açılamadı', e); }
  $('yukleniyor').classList.add('bitti');
  if (location.hash) goster();
  else if (dunya) {
    dunya.avatar.ruh = 'mutlu';
    dunya.avatar.oynat('Wave').then(() => { dunya.avatar.ruh = 'sakin'; });
    ses.soyle('karsilama', c(site.say.karsilama), dil);
  }
}

main().catch((e) => {
  console.error(e);
  $('yukleniyor').classList.add('bitti');
  $('popup').hidden = false;
  $('popup').textContent = 'İçerik yüklenemedi. Sayfayı yenilemeyi dene. / The page could not be loaded. Please refresh.';
});
