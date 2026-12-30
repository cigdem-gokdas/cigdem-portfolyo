// Sayfa: içerik, düğmeler, pop-up ve dil. 3B açılamazsa aynı içerik düğmelerle yine gezilir.
import { sesli } from './voice.js';
import { Kabuk } from './morph.js';

const sakin = matchMedia('(prefers-reduced-motion: reduce)').matches;

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), attrs);
  e.append(...kids.flat().filter((k) => k != null && k !== false));
  return e;
};
const ARAYUZ = {
  tr: { geri: 'Listeye dön', kapat: 'Kapat', dinle: 'Tekrar anlat', ekran: 'ekran görüntüsü', git: 'Projeyi incele', onceki: 'Önceki', sonraki: 'Sonraki', acik: 'Ses açık', kapali: 'Ses kapalı', bolumler: 'Bölümler', dil: 'Switch to English' },
  en: { geri: 'Back to the list', kapat: 'Close', dinle: 'Tell me again', ekran: 'screenshot', git: 'View project', onceki: 'Previous', sonraki: 'Next', acik: 'Sound on', kapali: 'Sound off', bolumler: 'Sections', dil: 'Türkçeye geç' },
};
const { body } = document;
/** Bağlantı koparsa iki kez daha dener. */
const dene = async (is, kalan = 2) => { try { return await is(kalan); } catch (e) { if (!kalan) throw e; await new Promise((r) => { setTimeout(r, 350); }); return dene(is, kalan - 1); } };
const dunyaModulu = dene((kalan) => import(kalan === 2 ? './world.js' : `./world.js?${kalan}`));
dunyaModulu.catch(() => {});

async function main() {
  const [site, kayitlar, okunus] = await Promise.all(['site', 'voice', 'okunus'].map((f) => dene(() => fetch(`./content/${f}.json`).then((r) => r.json()))));
  let dil = localStorage.getItem('dil') ?? (navigator.language?.startsWith('tr') ? 'tr' : 'en');
  const c = (x) => (x == null ? '' : typeof x === 'object' && !Array.isArray(x) ? x[dil] ?? '' : x), u = (k) => ARAYUZ[dil][k];
  const ses = sesli($('okur'), kayitlar, okunus);
  let selamladi = false;
  let dunya = null, acikBolum = null, acikOge = null, icerden = false;

  let kabuk = null;                                          // pencerenin doğduğu şekil

  // --- pop-up ---------------------------------------------------------------------------------------------
  const etiketler = (l) => l?.length ? el('ul', { className: 'etiketler' }, l.map((t) => el('li', {}, c(t)))) : null;
  const rozet = (o) => o.badge ? el('span', { className: 'rozet' }, c(o.badge)) : null;
  const dugme = (ad, cls, is) => { const b = el('button', { type: 'button', className: cls }, ad); b.addEventListener('click', is); return b; };
  const anlat = () => (acikOge ?? acikBolum).say && (acikOge ? ses.soyle(`${acikBolum.id}-${acikOge.id}`, c(acikOge.say), dil) : ses.soyle(acikBolum.id, c(acikBolum.say), dil));

  function kart(b, o, i) {
    const k = dugme('', 'kart', () => git(b.id, o.id));
    k.style.setProperty('--i', i);
    k.append(kucuk(o) ?? '', el('span', { className: 'kart-yazi' }, el('span', { className: 'kart-bas' }, el('strong', {}, c(o.title)), rozet(o) ?? ''), el('span', { className: 'meta' }, c(o.meta))));
    return k;
  }
  const resim = (ad, alt) => el('img', { src: `./assets/proje/${ad}.webp`, alt, decoding: 'async' });
  const kucuk = (o) => o.foto && el('span', { className: 'kucuk' }, resim(o.foto, ''));
  /** Projenin gerçek ekranı; telefon ekranı dik durur. */
  function foto(o) {
    if (!o.foto) return null;
    const r = resim(o.foto, `${c(o.title)}: ${u('ekran')}`), dik = () => r.classList.toggle('dik', r.naturalHeight > r.naturalWidth);
    if (r.complete) dik(); else r.addEventListener('load', dik);
    return el('div', { className: 'foto' }, r);
  }
  function icerik(b, o) {
    if (o) {
      const n = b.items.indexOf(o), git2 = (d) => () => git(b.id, b.items[(n + d + b.items.length) % b.items.length].id, true);
      return [
        el('header', { className: 'ust' }, dugme(`‹ ${c(b.title)}`, 'geri', () => git(b.id)), kapatici()),
        el('div', { className: 'proje' }, foto(o) ?? '', el('div', { className: 'anlatim' },
          el('h2', {}, c(o.title)), el('p', { className: 'meta' }, rozet(o) ?? '', c(o.meta)),
          o.text ? el('p', { className: 'metin' }, c(o.text)) : '',
          o.bullets ? el('ul', { className: 'maddeler' }, c(o.bullets).map((m) => el('li', {}, m))) : '',
          etiketler(o.tech) ?? '',
          el('div', { className: 'alt' }, (o.repos ?? (o.url ? [{ k: u('git'), url: o.url }] : [])).map((l, i) => el('a', { className: i ? 'yan' : 'ana', href: l.url, target: '_blank', rel: 'noopener' }, c(l.k))), o.say ? dugme(u('dinle'), 'tekrar', anlat) : ''))),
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
  function ciz(odakla = true, sayfa = false) {
    const p = $('popup');
    kabuk?.bitir();
    kabuk = null;
    p.classList.remove('tohum', 'buyuyor');
    p.hidden = !acikBolum;
    if (!acikBolum) return;
    p.dataset.tur = acikBolum.object;
    p.classList.toggle('sayfa', sayfa);
    p.classList.toggle('fotolu', !!acikOge?.foto);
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

  const merkez = (p) => { const alttan = p.offsetWidth >= innerWidth - 2; return [p.offsetWidth / 2, alttan ? 84 : p.offsetHeight / 2]; };

  /** Eşyaya dokunuldu: pencere yerine kurulur ama yalnız uçan parçaların toplandığı şekil kadarı görünür. */
  function tohumla(b, o) {
    const p = $('popup');
    acikBolum = b;
    acikOge = o;
    ciz(false);
    p.classList.add('tohum');
    kabuk = new Kabuk(p, b.object, ...merkez(p));
    kabuk.boy(0, 0);
    const k = p.getBoundingClientRect();
    dunya.hedef = { x: k.left + kabuk.x, y: k.top + kabuk.y };
    body.classList.add('acik');
    dunya.ac(true);
  }
  async function vardi(n, kac, boy) {
    const p = $('popup'), k = kabuk;
    if (!k || !p.classList.contains('tohum')) return;
    const tam = Math.min(92, k.w * 0.2);
    k.boy(boy ?? tam * (0.35 + 0.65 * (n / kac)), boy ? 0 : 190);
    if (n < kac) return;
    p.classList.replace('tohum', 'buyuyor');
    const h = dunya.hedef, r = Math.min(k.w, k.h);
    [0.3, 0.45, 0.62].forEach((q, i) => setTimeout(() => { if (kabuk === k) dunya.piril(Array.from({ length: 10 }, (_, m) => ({ x: h.x + q * r * Math.cos(m * 0.628 + i), y: h.y + q * r * Math.sin(m * 0.628 + i) }))); }, 200 + i * 190));
    await k.buyu();
    if (kabuk !== k) return;
    k.bitir();
    kabuk = null;
    p.style.animation = 'none';                              // açılış bitti, bir daha oynamasın
    p.classList.remove('buyuyor');
    p.focus({ preventScroll: true });
  }

  /** Pencere yine şekle dönüp çıktığı eşyaya uçar. */
  async function kapanis(b) {
    const p = $('popup');
    if (dunya && !sakin && !p.hidden && !kabuk) {
      p.scrollTop = 0;
      p.classList.add('buyuyor');
      const k = kabuk = new Kabuk(p, b.object, ...merkez(p)), r = p.getBoundingClientRect(), h = dunya.ekranda(b.id);
      await k.kucul(h.x - r.left - k.x, h.y - r.top - k.y);
      if (acikBolum || kabuk !== k) return;
      dunya.topla(b.id);
    }
    ciz();
  }

  async function goster() {
    const [bid, oid] = location.hash.slice(1).split('/'), bolum = site.sections.find((x) => x.id === bid) ?? null, oge = bolum?.items?.find((x) => x.id === oid) ?? null;
    const ayni = bolum && bolum === acikBolum;
    document.title = bolum ? `${c(oge?.title ?? bolum.title)} · ${site.name}` : site.name;
    ses.sus();
    if (!bolum) {
      const eski = acikBolum;
      acikBolum = acikOge = null;
      if (eski) await kapanis(eski); else ciz();
      if (acikBolum || location.hash) return;
      body.classList.remove('acik', 'yolda');
      dunya?.ac(false);
      dunya?.evine();
      if (eski && icerden) eski.dugme.focus({ preventScroll: true });
      return;
    }
    if (ayni) {
      acikOge = oge;
      ciz(true, true);
      dunya?.avatar?.oynat(oge ? 'Present' : 'Nod');
      anlat();
      return;
    }
    acikBolum = acikOge = null;
    ciz();
    body.classList.remove('acik');
    body.classList.add('yolda');
    dunya?.ac(false);
    if (dunya) { dunya.kaydir = dunya.x(bolum.id); if (!await dunya.git(bolum.id, { basildi: () => tohumla(bolum, oge), vardi })) return; }
    body.classList.remove('yolda');
    body.classList.add('acik');
    if (!acikBolum) {                                        // 3B yok ya da hareket azaltılmış: pencere doğrudan açılır
      acikBolum = bolum;
      acikOge = oge;
      dunya?.ac(true);
      ciz();
    }
    anlat();
  }

  // --- düğmeler ve dil ---------------------------------------------------------------------------------------
  for (const b of site.sections) { b.dugme = dugme('', 'bolum', () => git(b.id)); $('bolumler').append(b.dugme); }
  function yaz() {
    document.documentElement.lang = dil;
    $('ad').textContent = site.name;
    $('rol').textContent = c(site.role);
    $('giris').textContent = c(site.giris);
    dunya?.oda?.tahtaYaz(site.name, c(site.role).split(' · '));
    for (const b of site.sections) { b.dugme.textContent = c(b.note); const e = dunya && [...dunya.esyalar, dunya.ben].find((x) => x.id === b.id); if (e) e.en = undefined; }
    $('bolumler').setAttribute('aria-label', u('bolumler'));
    $('ses').textContent = ses.acik ? u('acik') : u('kapali');
    $('ses').setAttribute('aria-pressed', ses.acik);
    $('dil').textContent = dil === 'tr' ? 'EN' : 'TR';
    $('dil').setAttribute('aria-label', u('dil'));
  }
  // İçeri sessizce girer; ona ilk basışta selam verip kendini tanıtır, sonraki basış Hakkımda'yı açar.
  async function selam() {
    selamladi = true;
    if (ses.acik) dunya.avatar.ses.resume();
    dunya.avatar.oynat('Wave').then(() => { dunya.avatar.ruh = 'sakin'; });
    if (!await ses.soyle('karsilama', c(site.say.karsilama), dil)) return;
    const b = site.sections.find((x) => x.object === 'avatar');
    ses.soyle(b.id, c(b.say), dil);
  }
  $('ses').addEventListener('click', () => { ses.ac(!ses.acik); yaz(); });
  $('dil').addEventListener('click', () => {
    dil = dil === 'tr' ? 'en' : 'tr';
    localStorage.setItem('dil', dil);
    yaz();
    ses.sus();
    if (acikBolum) { ciz(false); anlat(); }
  });
  addEventListener('hashchange', goster);
  addEventListener('popstate', () => { if (!location.hash) goster(); });
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && acikBolum) { if (acikOge) git(acikBolum.id); else kapat(); } });
  yaz();

  try {
    const { Dunya } = await dunyaModulu;
    await Promise.all(['700 50px "Gabarito Variable"', '600 16px "Playpen Sans Variable"'].map((f) => document.fonts.load(f, 'Çğış'))).catch(() => {});
    const d = new Dunya($('sahne'), site.sections, {
      dene,
      sec: (id) => (id === d.ben.id && !selamladi && ses.acik && !acikBolum && !body.classList.contains('yolda') ? selam() : git(id)), tik: () => ses.tik(),
    });
    body.classList.add('oda');
    await d.yukle((oran) => $('yukleniyor').style.setProperty('--p', oran.toFixed(3)));
    dunya = d;
    yaz();                                                     // adı kara tahtaya da yazar
    ses.avatar = d.avatar;
    if (/[?&]test/.test(location.search)) window.dunya = d;
  } catch (e) { body.classList.remove('oda'); console.warn('3B oda açılamadı', e); }
  $('yukleniyor').classList.add('bitti');
  if (location.hash) goster();
  else if (dunya) {
    if (await dunya.giris()) dunya.avatar.ruh = 'sakin';
  }
}

main().catch((e) => {
  console.error(e);
  $('yukleniyor').classList.add('bitti');
  $('popup').hidden = false;
  $('popup').textContent = 'İçerik yüklenemedi. Sayfayı yenilemeyi dene. / The page could not be loaded. Please refresh.';
});
