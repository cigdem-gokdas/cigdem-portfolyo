// Oda: duvarlar, zemin, süs eşyaları ve her bölüm için bir eşya. Birim metre; karakter 1,25 m boyunda.
// Her eşya { nesne, dokun, dur, yuz, konus } verir: nereye dokunulur, karakter nerede durur, nereye bakar, nerede anlatır.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const { PI } = Math;
export const RENK = {
  duvar: '#f9d3dd', duvar2: '#fde6ea', krem: '#fff6ef', pembe: '#f3a6bb', gul: '#d9708f', nane: '#a9dcc6', tereyag: '#f9da8f', gok: '#a9d2f1', mavi: '#7fb2de',
  seftali: '#f9c3a0', ahsap: '#e9c19c', ahsap2: '#d9a87e', koyu: '#6b4a55', yaprak: '#8cc7a1', cigdem: '#9b7fe0', beyaz: '#ffffff',
};
export const ODA = { en: 4.7, boy: 2.8, arka: -1.4, on: 1.35 };

const boya = new Map();
export function mat(renk, puruz = 0.62, ek) {
  const ad = renk + puruz + JSON.stringify(ek ?? '');
  if (!boya.has(ad)) boya.set(ad, new THREE.MeshStandardMaterial({ color: renk, roughness: puruz, ...ek }));
  return boya.get(ad);
}
function parca(geo, renk, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
  const m = new THREE.Mesh(geo, renk.isMaterial ? renk : mat(renk));
  m.position.set(x, y, z);
  m.rotation.set(rx, ry, rz);
  m.castShadow = m.receiveShadow = true;
  return m;
}
const kutu = (w, h, d, r = 0.018) => new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01));
const silindir = (a, b, h, n = 40) => new THREE.CylinderGeometry(a, b, h, n);
const kure = (r) => new THREE.SphereGeometry(r, 32, 22);
const halka = (r, t, yay = PI * 2) => new THREE.TorusGeometry(r, t, 14, 48, yay);
const grup = (...p) => { const g = new THREE.Group(), l = p.flat(); if (l.length) g.add(...l); return g; };
const torna = (noktalar) => new THREE.LatheGeometry(noktalar.map(([x, y]) => new THREE.Vector2(x, y)), 48);
const yer = (g, x, y, z, ry = 0) => { g.position.set(x, y, z); g.rotation.y = ry; return g; };

function resim(w, h, ciz) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  ciz(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

// --- bölüm eşyaları: taban y = 0, önü +z ---------------------------------------------------------------
const ESYA = {
  /** Projeler: çalışma masası, dizüstü, lamba, kupa */
  desk() {
    const ekran = resim(512, 320, (g, w, h) => {
      g.fillStyle = '#4b3a48'; g.fillRect(0, 0, w, h);
      const renk = ['#f3a6bb', '#a9dcc6', '#f9da8f', '#a9d2f1', '#fff6ef'];
      let i = 0;
      for (let y = 40; y < h - 26; y += 30) { let x = 36 + [0, 34, 34, 68, 68, 34, 0, 34, 0][i % 9]; for (let k = 0; k < 2 + (i * 7) % 3; k++) { const b = 46 + ((i * 37 + k * 53) % 90); g.fillStyle = renk[(i + k * 2) % 5]; g.beginPath(); g.roundRect(x, y, b, 13, 6); g.fill(); x += b + 14; } i++; }
    });
    const kapak = grup(parca(kutu(0.42, 0.28, 0.016), RENK.gul, 0, 0.14, 0), parca(new THREE.PlaneGeometry(0.385, 0.24), new THREE.MeshStandardMaterial({ map: ekran, emissiveMap: ekran, emissive: '#ffffff', emissiveIntensity: 0.55, roughness: 0.4 }), 0, 0.142, 0.0095));
    yer(kapak, 0, 0.612, -0.03);
    kapak.rotation.x = -0.2;
    const laptop = grup(kapak, parca(kutu(0.42, 0.018, 0.25), RENK.pembe, 0, 0.602, 0.09), parca(kutu(0.36, 0.006, 0.11, 0.003), RENK.krem, 0, 0.612, 0.06), parca(kutu(0.12, 0.005, 0.06, 0.002), RENK.krem, 0, 0.612, 0.165));
    laptop.name = 'oynar';
    const ayak = [-0.47, 0.47].flatMap((x) => [-0.17, 0.17].map((z) => parca(silindir(0.024, 0.016, 0.56), RENK.ahsap2, x, 0.28, z, z * 0.4, 0, -x * 0.12)));
    const lamba = grup(parca(silindir(0.06, 0.07, 0.02), RENK.tereyag, 0, 0.6, 0), parca(silindir(0.008, 0.008, 0.24), RENK.koyu, 0.03, 0.71, 0, 0, 0, -0.25), parca(silindir(0.008, 0.008, 0.2), RENK.koyu, 0.0, 0.89, 0, 0, 0, 0.65),
      parca(torna([[0.02, 0.07], [0.035, 0.065], [0.075, 0], [0.07, 0], [0.03, 0.055]]), mat(RENK.tereyag, 0.5, { side: THREE.DoubleSide }), -0.07, 0.9, 0, 0, 0, -0.5), parca(kure(0.024), mat('#fff3c9', 0.4, { emissive: '#ffe9a3', emissiveIntensity: 1.6 }), -0.065, 0.905, 0));
    return { nesne: grup(parca(kutu(1.06, 0.045, 0.46), RENK.krem, 0, 0.57, 0), parca(kutu(0.3, 0.13, 0.36), RENK.gok, 0.33, 0.48, 0), parca(kure(0.014), RENK.tereyag, 0.33, 0.48, 0.19), ayak, laptop, yer(lamba, 0.4, 0, -0.08),
      yer(grup(parca(torna([[0, 0], [0.036, 0.002], [0.04, 0.02], [0.04, 0.085], [0.034, 0.085], [0.034, 0.012], [0, 0.01]]), RENK.nane), parca(halka(0.022, 0.006), RENK.nane, 0.045, 0.045, 0)), -0.38, 0.593, 0.08, -0.6),
      parca(kutu(0.17, 0.02, 0.12, 0.004), RENK.tereyag, -0.36, 0.603, -0.1, 0, 0.3), parca(kutu(0.16, 0.02, 0.115, 0.004), RENK.gok, -0.355, 0.623, -0.1, 0, 0.1)), dokun: [0, 0.76, 0.01], etiket: 1.04 };
  },
  /** Eğitim: kitaplık ve kep */
  books() {
    const g = grup(), W = 0.78, H = 1.42, D = 0.27, renk = [RENK.gul, RENK.nane, RENK.tereyag, RENK.gok, RENK.seftali, RENK.krem, RENK.pembe, RENK.mavi];
    g.add(parca(kutu(W, H, 0.02), RENK.duvar2, 0, H / 2, -D / 2 + 0.01), parca(kutu(0.03, H, D), RENK.krem, -W / 2, H / 2), parca(kutu(0.03, H, D), RENK.krem, W / 2, H / 2));
    const raf = [0.04, 0.32, 0.6, 0.98, H];
    raf.forEach((y) => g.add(parca(kutu(W, 0.03, D), RENK.krem, 0, y - 0.015)));
    let n = 3;
    const diz = (y, x0, x1, en) => { for (let x = x0; x < x1 - 0.03;) { const w = 0.024 + (n * 7 % 5) * 0.006, h = en * (0.72 + (n * 11 % 7) * 0.04); g.add(parca(kutu(w - 0.002, h, 0.17, 0.005), renk[n % 8], x + w / 2, y + h / 2, 0.0, 0, 0, n % 9 === 0 ? 0.1 : 0)); x += w + (n % 9 === 0 ? 0.03 : 0); n++; } };
    diz(0.04, -0.36, 0.36, 0.23); diz(0.32, -0.36, 0.16, 0.23); diz(0.98, -0.36, 0.0, 0.3);
    g.add(parca(kutu(0.13, 0.13, 0.13, 0.02), RENK.gok, 0.27, 0.385, 0.02), yer(saksi(0.055, RENK.pembe, 6), 0.2, 0.98, 0));
    const kep = grup(parca(silindir(0.085, 0.095, 0.08), RENK.mavi, 0, 0.055), parca(kutu(0.25, 0.016, 0.25, 0.006), RENK.mavi, 0, 0.105, 0, 0, PI / 4), parca(kure(0.012), RENK.tereyag, 0, 0.118),
      parca(silindir(0.0045, 0.0045, 0.15), RENK.tereyag, 0.07, 0.116, 0.03, 0, -0.42, PI / 2), parca(silindir(0.0045, 0.0045, 0.07), RENK.tereyag, 0.14, 0.082, 0.062), parca(silindir(0.008, 0.015, 0.045), RENK.tereyag, 0.14, 0.032, 0.062));
    kep.name = 'oynar';
    kep.rotation.x = 0.16;
    g.add(yer(grup(kep), 0, 0.605, 0.03));
    g.add(parca(kutu(0.12, 0.17, 0.012, 0.004), RENK.tereyag, -0.27, 0.69, -0.06, -0.12, 0.2), parca(kutu(0.1, 0.03, 0.15, 0.005), RENK.gul, 0.28, 0.616, 0.0, 0, 0.2), parca(kutu(0.1, 0.026, 0.14, 0.005), RENK.nane, 0.28, 0.644, 0.0, 0, -0.1));
    return { nesne: g, dokun: [0, 0.72, 0.14], etiket: 1.56 };
  },
  /** Hackathonlar: vitrin ve kupalar */
  trophy() {
    const kupa = (renk, s) => {
      const k = grup(parca(kutu(0.13, 0.045, 0.13), RENK.koyu, 0, 0.0225), parca(silindir(0.036, 0.05, 0.016), renk, 0, 0.052), parca(silindir(0.014, 0.022, 0.06), renk, 0, 0.085),
        parca(torna([[0, 0.105], [0.022, 0.108], [0.055, 0.13], [0.072, 0.17], [0.078, 0.245], [0.084, 0.25], [0.074, 0.25], [0.066, 0.175], [0.04, 0.135], [0, 0.128]]), mat(renk, 0.28, { metalness: 0.35 })),
        parca(halka(0.034, 0.008), renk, -0.086, 0.2, 0), parca(halka(0.034, 0.008), renk, 0.086, 0.2, 0));
      k.scale.setScalar(s);
      return k;
    };
    const buyuk = kupa('#f7c95c', 1.1);
    const yildiz = new THREE.Shape(Array.from({ length: 10 }, (_, i) => { const a = i * PI / 5 + PI / 2, r = i % 2 ? 0.011 : 0.025; return new THREE.Vector2(Math.cos(a) * r, Math.sin(a) * r); }));
    buyuk.add(parca(new THREE.ExtrudeGeometry(yildiz, { depth: 0.006, bevelSize: 0.002, bevelThickness: 0.002 }), RENK.krem, 0, 0.198, 0.068));
    buyuk.name = 'oynar';
    const madalya = (x, renk) => grup(parca(kutu(0.022, 0.13, 0.004, 0.001), RENK.gul, x - 0.012, 0.37, 0.152, 0, 0, 0.12), parca(kutu(0.022, 0.13, 0.004, 0.001), RENK.gok, x + 0.012, 0.37, 0.154, 0, 0, -0.12), parca(silindir(0.034, 0.034, 0.01), renk, x, 0.295, 0.158, PI / 2));
    return { nesne: grup(parca(kutu(0.7, 0.5, 0.3), RENK.nane, 0, 0.25), parca(kutu(0.74, 0.04, 0.34), RENK.krem, 0, 0.515), parca(kutu(0.31, 0.4, 0.012), '#c4e9d9', -0.165, 0.25, 0.15), parca(kutu(0.31, 0.4, 0.012), '#c4e9d9', 0.165, 0.25, 0.15),
      madalya(-0.165, '#f7c95c'), madalya(0.165, '#d9dde6'), yer(grup(buyuk), 0, 0.535, 0.05), yer(kupa('#dfe3ec', 0.72), -0.24, 0.535, -0.02, 0.2), yer(kupa('#eab38c', 0.66), 0.245, 0.535, -0.02, -0.2)), dokun: [0, 0.75, 0.14], etiket: 0.98 };
  },
  /** Açık kaynak: ayaklı dünya küresi */
  globe() {
    const harita = resim(1024, 512, (g, w, h) => {
      g.fillStyle = '#a9d2f1'; g.fillRect(0, 0, w, h);
      const kara = [[[90, 90], [250, 70], [300, 130], [240, 200], [210, 240], [150, 180]], [[230, 260], [310, 270], [330, 330], [280, 430], [250, 360]], [[470, 90], [560, 80], [580, 150], [500, 180], [460, 150]], [[470, 200], [600, 200], [630, 270], [570, 390], [530, 330], [480, 270]], [[590, 80], [880, 70], [920, 150], [820, 230], [760, 260], [700, 210], [620, 190]], [[800, 330], [900, 320], [920, 390], [830, 400]]];
      g.lineJoin = 'round';
      kara.forEach((k, i) => { g.fillStyle = g.strokeStyle = ['#a9dcc6', '#f9da8f', '#a9dcc6', '#f9c3a0', '#a9dcc6', '#f9da8f'][i]; g.lineWidth = 34; g.beginPath(); k.forEach(([x, y]) => g.lineTo(x, y)); g.closePath(); g.fill(); g.stroke(); });
      g.fillStyle = '#d9708f'; g.beginPath(); g.arc(585, 142, 13, 0, 7); g.fill();
    });
    const top = parca(kure(0.2), new THREE.MeshStandardMaterial({ map: harita, roughness: 0.45 }));
    top.rotation.y = -2.2;
    const eksen = grup(top);
    eksen.rotation.z = -0.32;
    eksen.name = 'doner';
    eksen.userData.top = top;
    const oynar = grup(eksen, parca(halka(0.232, 0.011, PI), RENK.tereyag, 0, 0, 0, 0, 0, -PI / 2 - 0.32));
    oynar.name = 'oynar';
    const bacak = [0, 1, 2].map((i) => { const b = grup(parca(silindir(0.016, 0.011, 0.44), RENK.ahsap2, 0, 0.2, 0.09, 0.42)); b.rotation.y = i * 2 * PI / 3; return b; });
    return { nesne: grup(bacak, parca(silindir(0.045, 0.045, 0.03), RENK.ahsap2, 0, 0.4), parca(silindir(0.018, 0.018, 0.13), RENK.tereyag, 0, 0.47), yer(grup(oynar), 0, 0.745, 0)), dokun: [0, 0.75, 0.2], etiket: 1.1 };
  },
  /** Yetenekler: yapı taşları */
  blocks() {
    const yazi = (ad, renk) => new THREE.MeshStandardMaterial({ roughness: 0.6, map: resim(128, 128, (g) => { g.fillStyle = renk; g.fillRect(0, 0, 128, 128); g.fillStyle = '#fffaf6'; g.beginPath(); g.roundRect(14, 14, 100, 100, 16); g.fill(); g.fillStyle = '#6b4a55'; g.font = '700 50px "Gabarito Variable", sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(ad, 64, 68); }) });
    const tas = (ad, renk, x, y, a, z = 0, s = 0.15) => parca(kutu(s, s, s, 0.014), yazi(ad, renk), x, y + s / 2, z, 0, a);
    const kule = grup(tas('Py', RENK.gok, -0.11, 0, 0.12), tas('TS', RENK.mavi, 0.07, 0, -0.1), tas('Go', RENK.nane, -0.03, 0.15, 0.3), tas('C', RENK.tereyag, 0.0, 0.3, -0.18, 0, 0.125));
    kule.name = 'oynar';
    return { nesne: grup(parca(silindir(0.27, 0.27, 0.035, 56), RENK.krem, 0, 0.45), parca(silindir(0.03, 0.03, 0.42), RENK.ahsap2, 0, 0.23), parca(silindir(0.15, 0.17, 0.03), RENK.ahsap2, 0, 0.015), yer(grup(kule), 0, 0.468, 0.02), tas('{ }', RENK.pembe, 0.17, 0.468, 0.5, 0.13, 0.095)), dokun: [0, 0.72, 0.1], etiket: 1.05 };
  },
  /** Deneyim: bank üstünde iş çantası */
  briefcase() {
    const canta = grup(parca(kutu(0.4, 0.27, 0.13, 0.035), RENK.gok, 0, 0.135), parca(kutu(0.408, 0.026, 0.137, 0.008), RENK.krem, 0, 0.16), parca(kutu(0.055, 0.062, 0.02, 0.007), RENK.tereyag, 0, 0.155, 0.068),
      parca(halka(0.058, 0.012, PI), RENK.koyu, 0, 0.265), parca(kutu(0.03, 0.27, 0.136, 0.008), RENK.mavi, -0.13, 0.135), parca(kutu(0.03, 0.27, 0.136, 0.008), RENK.mavi, 0.13, 0.135));
    canta.name = 'oynar';
    const ayak = [-0.3, 0.3].flatMap((x) => [-0.1, 0.1].map((z) => parca(silindir(0.02, 0.014, 0.4), RENK.ahsap2, x, 0.2, z)));
    return { nesne: grup(ayak, parca(kutu(0.76, 0.05, 0.32), RENK.ahsap, 0, 0.41), parca(kutu(0.72, 0.06, 0.29, 0.028), RENK.pembe, 0, 0.46), yer(grup(canta), 0, 0.49, 0.0)), dokun: [0, 0.68, 0.07], etiket: 0.95 };
  },
  /** Hakkımda: saksıda çiğdemler */
  crocus() {
    const cicekler = grup(), yap = new THREE.SphereGeometry(1, 20, 16);
    [[0, 0, 0.21, 0, 1], [-0.07, 0.03, 0.16, 0.22, 0.85], [0.075, 0.025, 0.17, -0.24, 0.9], [0.02, -0.06, 0.14, -0.05, 0.75], [-0.05, -0.05, 0.19, 0.12, 0.8]].forEach(([x, z, h, egik, s], n) => {
      const c = grup(parca(silindir(0.006, 0.007, h), '#e8efd9', 0, h / 2));
      for (let i = 0; i < 6; i++) {
        const y = grup(parca(yap, mat(i % 2 ? RENK.cigdem : '#b8a2f0', 0.5)));
        y.children[0].scale.set(0.021 * s, 0.05 * s, 0.008);
        y.children[0].position.set(0, 0.044 * s, (i % 2 ? 0.021 : 0.017) * s);
        y.children[0].rotation.x = 0.26;
        y.position.y = h;
        y.rotation.y = i * PI / 3 + n;
        c.add(y);
      }
      c.add(parca(silindir(0.0045, 0.003, 0.05 * s), '#f59b3d', 0, h + 0.042 * s), parca(kure(0.009 * s), '#f59b3d', 0, h + 0.07 * s));
      c.position.set(x, 0, z);
      c.rotation.z = egik;
      cicekler.add(c);
    });
    for (let i = 0; i < 12; i++) { const y = grup(parca(yap, RENK.yaprak, 0, 0.075, 0.0)); y.children[0].scale.set(0.007, 0.09, 0.003); y.rotation.set(0.42 + (i % 3) * 0.14, i * 0.53, 0, 'YXZ'); cicekler.add(y); }
    cicekler.name = 'oynar';
    return { nesne: grup(parca(silindir(0.22, 0.22, 0.03, 56), RENK.krem, 0, 0.44), [0, 1, 2].map((i) => { const b = grup(parca(silindir(0.017, 0.012, 0.45), RENK.ahsap2, 0, 0.22, 0.1, 0.2)); b.rotation.y = i * 2 * PI / 3; return b; }),
      yer(grup(parca(torna([[0, 0], [0.075, 0], [0.085, 0.01], [0.115, 0.115], [0.122, 0.118], [0.122, 0.145], [0.105, 0.145], [0.1, 0.12], [0, 0.12]]), RENK.tereyag), parca(silindir(0.1, 0.1, 0.01), '#8a6456', 0, 0.128)), 0, 0.455, 0), yer(grup(cicekler), 0, 0.585, 0)), dokun: [0, 0.76, 0.05], etiket: 1.02 };
  },
  /** İletişim: posta kutusu */
  mailbox() {
    const s = new THREE.Shape();
    s.moveTo(-0.1, 0); s.lineTo(0.1, 0); s.lineTo(0.1, 0.11); s.absarc(0, 0.11, 0.1, 0, PI); s.lineTo(-0.1, 0);
    const govde = new THREE.ExtrudeGeometry(s, { depth: 0.32, bevelSize: 0.008, bevelThickness: 0.008, bevelSegments: 4, curveSegments: 24 });
    const kapak = new THREE.ExtrudeGeometry(s, { depth: 0.008, bevelSize: 0.012, bevelThickness: 0.005, bevelSegments: 4, curveSegments: 24 });
    const zarf = grup(parca(kutu(0.13, 0.085, 0.008, 0.003), RENK.krem), parca(new THREE.CircleGeometry(0.014, 24), RENK.gul, 0, 0.0, 0.005));
    const kutusu = grup(parca(govde, RENK.gul, 0, 0, -0.18), parca(kapak, RENK.pembe, 0, 0, 0.15), parca(kure(0.012), RENK.tereyag, 0, 0.155, 0.175), yer(zarf, 0, 0.075, 0.168), parca(kutu(0.01, 0.15, 0.02, 0.004), RENK.tereyag, 0.118, 0.16, 0), parca(kutu(0.01, 0.05, 0.07, 0.004), RENK.tereyag, 0.118, 0.215, 0.025));
    kutusu.name = 'oynar';
    return { nesne: grup(parca(kutu(0.07, 0.6, 0.07), RENK.ahsap, 0, 0.3), parca(silindir(0.15, 0.17, 0.03), RENK.nane, 0, 0.015), yer(grup(kutusu), 0, 0.6, 0)), dokun: [0, 0.7, 0.17], etiket: 1.0 };
  },
};

function saksi(r, renk, n = 8) {
  const g = grup(parca(torna([[0, 0], [r * 0.75, 0], [r, r * 1.5], [r * 0.9, r * 1.5], [0, r * 1.3]]), renk));
  for (let i = 0; i < n; i++) { const y = grup(parca(new THREE.SphereGeometry(1, 16, 12), i % 2 ? RENK.yaprak : '#a5d8b4', 0, r * 1.5, 0)); y.children[0].scale.set(r * 0.32, r * 1.5, r * 0.12); y.position.y = r * 1.35; y.rotation.set(0.25 + (i % 3) * 0.28, i * 2.4, 0, 'YXZ'); g.add(y); }
  return g;
}

// eşyaların yerleri: x, z ve yönleri (0: arka duvarda, ±90: yan duvarlarda)
const YER = {
  books: [-1.74, -1.24, 0], desk: [-0.74, -1.13, 0], trophy: [0.17, -1.2, 0], globe: [0.93, -1.12, 0], blocks: [1.6, -1.08, 0],
  briefcase: [-2.1, 0.02, 90], crocus: [2.0, -0.42, -90], mailbox: [1.98, 0.66, -90],
};

export function oda(bolumler) {
  const g = new THREE.Group(), { en, boy, arka, on } = ODA, derin = on - arka, orta = (on + arka) / 2;
  const ekle = (...a) => { const p = parca(...a); g.add(p); return p; };
  // zemin tahtaları, duvarlar, süpürgelik
  ekle(kutu(en + 0.16, 0.12, derin + 0.1, 0.03), RENK.krem, 0, -0.085, orta + 0.02);
  const sira = 11, dz = derin / sira;
  for (let i = 0; i < sira; i++) { const kay = (i * 0.83) % 1.5; for (let x = -en / 2 - kay; x < en / 2; x += 1.5) { const a = Math.max(x, -en / 2), b = Math.min(x + 1.5, en / 2); if (b - a > 0.02) { const t = ekle(kutu(b - a - 0.006, 0.03, dz - 0.006, 0.004), ['#f3d6ba', '#efcfb0', '#f6dcc3'][(i * 2 + Math.round(x * 3) + 90) % 3], (a + b) / 2, -0.015, arka + dz * (i + 0.5)); t.castShadow = false; } } }
  const duvar = (w, x, z, ry) => {
    const d = yer(grup(parca(kutu(w, boy, 0.08, 0.02), RENK.duvar, 0, boy / 2 - 0.03, -0.04), parca(kutu(w, 0.62, 0.02, 0.004), RENK.duvar2, 0, 0.31, 0.006), parca(kutu(w, 0.03, 0.035, 0.01), RENK.krem, 0, 0.63, 0.012), parca(kutu(w, 0.09, 0.03, 0.01), RENK.krem, 0, 0.045, 0.014)), x, 0, z, ry);
    for (let x0 = -w / 2 + 0.12; x0 < w / 2; x0 += 0.24) d.add(parca(kutu(0.012, 0.52, 0.006, 0.002), '#f7d9e0', x0, 0.35, 0.017));
    g.add(d);
  };
  duvar(en + 0.12, 0, arka, 0);
  duvar(derin + 0.06, -en / 2, orta, PI / 2);
  duvar(derin + 0.06, en / 2, orta, -PI / 2);
  // halı
  const hali = resim(512, 512, (c, w) => { c.fillStyle = '#fdeef1'; c.fillRect(0, 0, w, w); [['#fdeef1', 252], ['#f3a6bb', 236], ['#fff6ef', 214], ['#f9da8f', 150], ['#fff6ef', 134], ['#a9dcc6', 76], ['#fff6ef', 60]].forEach(([r, y]) => { c.fillStyle = r; c.beginPath(); c.arc(w / 2, w / 2, y, 0, 7); c.fill(); }); c.fillStyle = '#d9708f'; for (let i = 0; i < 24; i++) { const a = i * PI / 12; c.beginPath(); c.arc(w / 2 + 182 * Math.cos(a), w / 2 + 182 * Math.sin(a), 9, 0, 7); c.fill(); } });
  const h = ekle(silindir(0.86, 0.87, 0.016, 80), RENK.krem, -0.2, 0.006, 0.3);
  h.material = [mat(RENK.krem, 0.95), new THREE.MeshStandardMaterial({ map: hali, roughness: 0.95 }), mat(RENK.krem)];
  h.castShadow = false;
  // pencere
  const gok = resim(512, 400, (c, w, y) => { const d = c.createLinearGradient(0, 0, 0, y); d.addColorStop(0, '#a9d8f5'); d.addColorStop(1, '#fdeef0'); c.fillStyle = d; c.fillRect(0, 0, w, y); c.fillStyle = '#fff7d8'; c.beginPath(); c.arc(390, 95, 38, 0, 7); c.fill(); c.fillStyle = '#ffffffee'; [[110, 120, 1], [270, 200, 0.8]].forEach(([x, z, s]) => [[0, 0, 34], [36, -12, 42], [76, 0, 32], [38, 12, 34]].forEach(([a, b, r]) => { c.beginPath(); c.arc(x + a * s, z + b * s, r * s, 0, 7); c.fill(); })); c.fillStyle = '#bfe3cb'; c.beginPath(); c.moveTo(0, y); c.lineTo(0, 330); c.bezierCurveTo(140, 270, 230, 350, 330, 310); c.bezierCurveTo(420, 280, 470, 310, w, 300); c.lineTo(w, y); c.fill(); });
  const pw = 0.96, ph = 0.76, pen = grup(parca(new THREE.PlaneGeometry(pw, ph), new THREE.MeshBasicMaterial({ map: gok, toneMapped: false }), 0, 0, 0.004), parca(kutu(pw + 0.1, 0.05, 0.05), RENK.krem, 0, ph / 2), parca(kutu(pw + 0.18, 0.045, 0.12), RENK.krem, 0, -ph / 2, 0.03), parca(kutu(0.05, ph, 0.05), RENK.krem, -pw / 2), parca(kutu(0.05, ph, 0.05), RENK.krem, pw / 2), parca(kutu(0.028, ph, 0.03), RENK.krem), parca(kutu(pw, 0.028, 0.03), RENK.krem, 0, 0.08),
    parca(silindir(0.012, 0.012, pw + 0.42), RENK.ahsap2, 0, ph / 2 + 0.09, 0.07, 0, 0, PI / 2));
  pen.children[0].castShadow = false;
  for (const s of [-1, 1]) {
    const p = new THREE.PlaneGeometry(0.27, ph + 0.2, 40, 12), a = p.attributes.position;
    for (let i = 0; i < a.count; i++) { const x = a.getX(i), y = a.getY(i), k = 1 - 0.45 * Math.exp(-(((y + 0.12) / 0.2) ** 2)); a.setZ(i, 0.018 * Math.sin((x / 0.27) * PI * 9)); a.setX(i, s * 0.135 + (x - s * 0.135) * k); }
    p.computeVertexNormals();
    pen.add(parca(p, mat('#fbe1a9', 0.9, { side: THREE.DoubleSide }), s * (pw / 2 + 0.05), -0.02, 0.07));
  }
  g.add(yer(pen, -0.74, 1.62, arka + 0.01));
  // kara tahta: matematik
  const tahta = resim(640, 420, (c, w, y) => { c.fillStyle = '#7fb9a0'; c.fillRect(0, 0, w, y); c.strokeStyle = c.fillStyle = '#fffaf2'; c.lineWidth = 4; c.lineCap = 'round'; c.font = 'italic 600 58px Georgia, serif'; c.fillText('e', 60, 100); c.font = 'italic 600 34px Georgia, serif'; c.fillText('iπ', 90, 72); c.font = '600 54px Georgia, serif'; c.fillText('+ 1 = 0', 140, 100); c.beginPath(); c.moveTo(60, 270); c.lineTo(400, 270); c.moveTo(80, 370); c.lineTo(80, 170); c.stroke(); c.strokeStyle = '#ffe3a6'; c.lineWidth = 6; c.beginPath(); for (let x = 0; x <= 300; x += 4) c.lineTo(80 + x, 270 - 70 * Math.sin(x / 300 * 4 * PI)); c.stroke(); c.strokeStyle = '#ffd0db'; c.beginPath(); c.moveTo(450, 350); c.lineTo(590, 350); c.lineTo(590, 190); c.closePath(); c.stroke(); c.font = 'italic 600 34px Georgia, serif'; c.fillText('a² + b² = c²', 400, 150); });
  g.add(yer(grup(parca(kutu(0.96, 0.66, 0.035), RENK.ahsap, 0, 0, 0), parca(new THREE.PlaneGeometry(0.88, 0.58), new THREE.MeshStandardMaterial({ map: tahta, roughness: 0.9 }), 0, 0, 0.019), parca(kutu(0.5, 0.02, 0.05), RENK.ahsap2, 0, -0.34, 0.03), parca(silindir(0.007, 0.007, 0.06), RENK.krem, -0.1, -0.322, 0.035, 0, 0, PI / 2), parca(silindir(0.007, 0.007, 0.05), RENK.pembe, 0.05, -0.322, 0.035, 0, 0.3, PI / 2)), 0.62, 1.62, arka + 0.02));
  // duvar saati
  const saat = yer(grup(parca(silindir(0.17, 0.17, 0.035, 56), RENK.gok, 0, 0, 0, PI / 2), parca(silindir(0.145, 0.145, 0.037, 56), RENK.krem, 0, 0, 0.002, PI / 2), ...Array.from({ length: 12 }, (_, i) => parca(kure(i % 3 ? 0.005 : 0.009), RENK.koyu, 0.118 * Math.sin(i * PI / 6), 0.118 * Math.cos(i * PI / 6), 0.021))), 1.72, 1.72, arka + 0.02);
  const ibre = (u, k) => { const i = grup(parca(kutu(k, u, 0.006, 0.002), RENK.koyu, 0, u / 2 - 0.01, 0.026)); saat.add(i); return i; };
  g.userData.saat = [ibre(0.075, 0.012), ibre(0.11, 0.008)];
  g.add(saat);
  // yan duvar resimleri, bayraklar, bitki, minder, top
  const tablo = (ciz, x, y, z, ry, w = 0.34, b = 0.42) => g.add(yer(grup(parca(kutu(w + 0.05, b + 0.05, 0.025), RENK.krem), parca(new THREE.PlaneGeometry(w, b), new THREE.MeshStandardMaterial({ map: resim(256, 316, ciz), roughness: 0.9 }), 0, 0, 0.014)), x, y, z, ry));
  tablo((c, w, y) => { c.fillStyle = '#fdf0dc'; c.fillRect(0, 0, w, y); [['#a9dcc6', 90, 200, 70], ['#f3a6bb', 160, 150, 58], ['#f9da8f', 120, 90, 34]].forEach(([r, a, b, d]) => { c.fillStyle = r; c.beginPath(); c.arc(a, b, d, 0, 7); c.fill(); }); }, -en / 2 + 0.02, 1.5, -0.28, PI / 2);
  tablo((c, w, y) => { c.fillStyle = '#e4f1fb'; c.fillRect(0, 0, w, y); c.fillStyle = '#f9c3a0'; c.beginPath(); c.moveTo(30, 260); c.lineTo(110, 110); c.lineTo(190, 260); c.fill(); c.fillStyle = '#7fb2de'; c.beginPath(); c.moveTo(110, 260); c.lineTo(180, 150); c.lineTo(240, 260); c.fill(); c.fillStyle = '#f9da8f'; c.beginPath(); c.arc(190, 80, 26, 0, 7); c.fill(); }, -en / 2 + 0.02, 1.42, 0.34, PI / 2, 0.3, 0.37);
  tablo((c, w, y) => { c.fillStyle = '#fff6ef'; c.fillRect(0, 0, w, y); c.strokeStyle = '#d9708f'; c.lineWidth = 9; c.lineCap = 'round'; c.beginPath(); for (let t = 0; t < 22; t += 0.1) c.lineTo(w / 2 + 4.6 * t * Math.cos(t), y / 2 + 4.6 * t * Math.sin(t)); c.stroke(); }, en / 2 - 0.02, 1.5, 0.12, -PI / 2);
  const ip = new THREE.CatmullRomCurve3([[-2.33, 2.28, -0.9], [-1.5, 2.13, arka + 0.06], [-0.1, 2.2, arka + 0.05], [1.2, 2.12, arka + 0.06], [2.33, 2.28, -0.9]].map((p) => new THREE.Vector3(...p)));
  g.add(parca(new THREE.TubeGeometry(ip, 80, 0.004, 6), RENK.krem));
  for (let i = 1; i < 24; i++) { const p = ip.getPoint(i / 24), u = new THREE.Shape([[-0.055, 0], [0.055, 0], [0, -0.11]].map(([x, y]) => new THREE.Vector2(x, y))), t = ip.getTangent(i / 24); g.add(yer(grup(parca(new THREE.ExtrudeGeometry(u, { depth: 0.004, bevelEnabled: false }), [RENK.pembe, RENK.tereyag, RENK.nane, RENK.gok, RENK.krem][i % 5])), p.x, p.y, p.z, Math.atan2(-t.z, t.x))); }
  g.add(yer(saksi(0.13, RENK.gok, 14), 2.14, 0, -1.18));
  g.add(yer(grup(parca(new THREE.SphereGeometry(0.24, 40, 24), RENK.seftali)), -1.72, 0.1, 0.92));
  g.children.at(-1).scale.set(1, 0.42, 1);
  g.add(parca(kure(0.02), RENK.gul, -1.72, 0.2, 0.92), yer(grup(parca(kutu(0.2, 0.03, 0.15, 0.006), RENK.gul, 0, 0.015), parca(kutu(0.19, 0.028, 0.14, 0.006), RENK.tereyag, 0.01, 0.045, 0, 0, 0.3)), -1.36, 0, 1.0, 0.4));

  // bölümlerin eşyaları
  const esyalar = bolumler.map((b) => {
    const [x, z, aci] = YER[b.object], a = aci * PI / 180, e = ESYA[b.object](), yon = new THREE.Vector3(Math.sin(a), 0, Math.cos(a));
    yer(e.nesne, x, 0, z, a);
    g.add(e.nesne);
    e.nesne.updateMatrixWorld(true);
    const dokun = e.nesne.localToWorld(new THREE.Vector3(...e.dokun));
    // arkadan bakınca eli görünsün diye arka duvardakilere biraz soldan yaklaşır
    const yan = aci === 0 ? 0.62 : 0, gel = yon.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), -yan);
    const dur = dokun.clone().addScaledVector(gel, 0.37).addScaledVector(new THREE.Vector3(gel.z, 0, -gel.x), -0.04).setY(0);
    const konus = aci === 0 ? new THREE.Vector3(x + (x < -1.5 ? 0.6 : -0.5), 0, dur.z + 0.14) : new THREE.Vector3(dur.x - (x > 0 ? 0.22 : 0), 0, dur.z + (x > 0 ? 0.1 : 0.42));
    return { id: b.id, nesne: e.nesne, oynar: e.nesne.getObjectByName('oynar'), doner: e.nesne.getObjectByName('doner')?.userData.top, dokun, dur, yuz: Math.atan2(-gel.x, -gel.z), konus, kamera: aci === -90 ? -0.72 : 0, etiket: new THREE.Vector3(x, e.etiket, z), kalk: 0, zipla: 9 };
  });
  return { g, esyalar };
}
