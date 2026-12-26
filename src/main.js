import { getLines, getSite, lineFor, loadContent } from './content.js';
import { voice } from './voice.js';

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), attrs);
  e.append(...kids.flat().filter((k) => k != null && k !== false));
  return e;
};
const { body } = document;

/** İletişim, site.json'daki adreslerden bir bölüm olur. */
const iletisim = ({ github, linkedin, email }) => ({
  id: 'iletisim', type: 'contact', title: 'İletişim', line: 'iletisim',
  items: [['GitHub', github, github], ['LinkedIn', linkedin, linkedin], ['E-posta', email && `mailto:${email}`, email]]
    .filter(([, url]) => url).map(([title, url, yazi]) => ({ title, url, yazi: decodeURI(yazi).replace(/^https:\/\/(www\.)?|\/$/g, '') })),
});

const etiketler = (adlar) => adlar?.length ? el('ul', { className: 'etiketler' }, adlar.map((t) => el('li', {}, t))) : null;

function oge(o, bolum, soyle) {
  if (bolum.type === 'contact') {
    return el('article', { className: 'oge grup' }, el('h2', {}, o.title), el('p', { style: 'padding-bottom:12px' }, el('a', { className: 'bag', href: o.url }, o.yazi)));
  }
  const detay = el('div', { className: 'detay', hidden: true },
    o.bullets?.length ? el('ul', {}, o.bullets.map((b) => el('li', {}, b))) : null,
    etiketler(o.tech), o.url && el('a', { className: 'bag', href: o.url, target: '_blank', rel: 'noopener' }, 'Projeye git'));
  const dugme = detay.childElementCount ? el('button', { type: 'button' }, o.title) : null;
  const bas = el('div', { className: 'bas' }, el('h2', {}, dugme ?? o.title), el('p', { className: 'meta' }, o.meta ?? ''), el('p', {}, o.summary ?? ''));
  if (!dugme) return el('article', { className: 'oge' }, bas);
  dugme.setAttribute('aria-expanded', 'false');
  dugme.addEventListener('click', () => {
    detay.hidden = !detay.hidden;
    dugme.setAttribute('aria-expanded', String(!detay.hidden));
    if (!detay.hidden) soyle(lineFor(o, null, getLines()));
  });
  return el('article', { className: 'oge acilir' }, bas, detay);
}

function icerik(bolum, kapat, soyle) {
  const geri = el('button', { className: 'geri', type: 'button' }, 'Geri');
  geri.addEventListener('click', kapat);
  const liste = bolum.type === 'skills'
    ? bolum.groups.map((g) => el('article', { className: 'oge grup' }, el('h2', {}, g.name), etiketler(g.items.map((i) => i.name))))
    : bolum.items.map((o) => oge(o, bolum, soyle));
  return [el('div', { className: 'ust' }, el('h1', {}, bolum.title), geri), el('div', { className: 'liste' }, liste)];
}

async function main() {
  await loadContent();
  const site = getSite(), bolumler = [...site.sections, iletisim(site.contact)];
  $('ad').textContent = site.name;
  const ses = voice($('altyazi'), $('ses'));
  const soyle = (satir) => ses.say(satir);
  let sahne = null, geldigi = null, icerden = false;
  const ac = (id) => { icerden = true; location.hash = id; };
  const kapat = () => { if (icerden) history.back(); else location.hash = ''; };   // tarayıcının Geri düğmesiyle aynı yol

  const goster = (id) => {
    const bolum = bolumler.find((b) => b.id === id);
    body.classList.toggle('acik', !!bolum);
    $('icerik').hidden = !bolum;
    $('icerik').replaceChildren(...(bolum ? icerik(bolum, kapat, soyle) : []));
    document.title = bolum ? `${bolum.title} · ${site.name}` : site.name;
    sahne?.ac(!!bolum);
    if (bolum) {
      geldigi = bolum;
      $('icerik').scrollTop = 0;
      $('icerik').focus({ preventScroll: true });
      soyle(lineFor(null, bolum, getLines()));
    } else {
      icerden = false;
      geldigi?.dugme.focus({ preventScroll: true });
      ses.hush();
    }
  };
  for (const b of bolumler) {
    b.dugme = el('button', { type: 'button' }, b.title);
    b.dugme.addEventListener('click', () => ac(b.id));
    $('bolumler').append(b.dugme);
  }
  $('ad').addEventListener('click', () => { if (location.hash) kapat(); });
  addEventListener('hashchange', () => goster(location.hash.slice(1)));
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && location.hash) kapat(); });

  try {                                                      // 3B açılamazsa site düğmelerle yine çalışır
    const { Stage } = await import('./stage.js');
    sahne = new Stage($('sahne'), bolumler, ac);
    body.classList.add('raflar');
    if (location.hash) goster(location.hash.slice(1));
    await sahne.yukle('./assets/avatar.glb');
    ses.speaker = sahne.player;
    if (!location.hash) soyle(getLines().find((l) => l.id === 'karsilama'));
  } catch (e) {
    console.warn('3B sahne açılamadı', e);
    if (!sahne && location.hash) goster(location.hash.slice(1));
  }
}

main().catch((e) => {
  console.error(e);
  $('icerik').hidden = false;
  $('icerik').textContent = 'İçerik yüklenemedi. Sayfayı yenilemeyi dene.';
});
