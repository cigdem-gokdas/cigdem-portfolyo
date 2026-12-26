// Raflardaki eşyalar: her bölüm için bir 3B model, yuvarlatılmış basit parçalardan. Birim metre, taban y = 0.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

export const RENK = {
  pembe: '#f29bb3', koyu: '#c9527b', krem: '#fff4ee', nane: '#a9dcc6', tereyag: '#f7d583', leylak: '#c3b0ea', gok: '#a5cff0', murekkep: '#5a3f4c',
};
const boya = new Map();
export function mat(renk, puruz = 0.55) {
  const ad = renk + puruz;
  if (!boya.has(ad)) boya.set(ad, new THREE.MeshStandardMaterial({ color: renk, roughness: puruz }));
  return boya.get(ad);
}

export function parca(geo, renk, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
  const m = new THREE.Mesh(geo, mat(renk));
  m.position.set(x, y, z);
  m.rotation.set(rx, ry, rz);
  m.castShadow = m.receiveShadow = true;
  return m;
}
export const kutu = (w, h, d, r = 0.012) => new RoundedBoxGeometry(w, h, d, 4, Math.min(r, w / 2.01, h / 2.01, d / 2.01));
const silindir = (a, b, h) => new THREE.CylinderGeometry(a, b, h, 48);
const halka = (r, t, yay = Math.PI * 2) => new THREE.TorusGeometry(r, t, 16, 48, yay);
const grup = (...parcalar) => new THREE.Group().add(...parcalar);

const { PI } = Math;
export const ESYA = {
  // dizüstü bilgisayar
  project() {
    const ekran = grup(
      parca(kutu(0.27, 0.18, 0.014), RENK.pembe, 0, 0.09, 0),
      parca(kutu(0.245, 0.155, 0.006, 0.003), RENK.krem, 0, 0.092, 0.006),
      ...[[-0.062, 0.7], [-0.062, -0.7, -0.026], [0.062, -0.7], [0.062, 0.7, -0.026]].map(([x, a, dy = 0]) =>
        parca(kutu(0.012, 0.042, 0.008, 0.004), RENK.koyu, x, 0.107 + dy, 0.011, 0, 0, -a)),
      parca(kutu(0.012, 0.075, 0.008, 0.004), RENK.koyu, 0, 0.094, 0.011, 0, 0, -0.3));
    ekran.position.set(0, 0.014, -0.075);
    ekran.rotation.x = -0.24;
    return grup(parca(kutu(0.27, 0.016, 0.18), RENK.pembe, 0, 0.008, 0.015), parca(kutu(0.22, 0.004, 0.08, 0.002), RENK.krem, 0, 0.017, -0.005),
      parca(kutu(0.07, 0.004, 0.04, 0.002), RENK.krem, 0, 0.017, 0.07), ekran);
  },
  // kupa
  hackathon() {
    const govde = new THREE.LatheGeometry([[0, 0.085], [0.02, 0.087], [0.05, 0.105], [0.066, 0.14], [0.07, 0.2], [0.075, 0.205], [0.066, 0.203], [0.06, 0.145], [0.04, 0.115], [0, 0.108]]
      .map(([x, y]) => new THREE.Vector2(x, y)), 56);
    return grup(parca(kutu(0.12, 0.035, 0.12), RENK.koyu, 0, 0.0175), parca(silindir(0.032, 0.045, 0.014), RENK.tereyag, 0, 0.042),
      parca(silindir(0.013, 0.02, 0.045), RENK.tereyag, 0, 0.068), parca(govde, RENK.tereyag),
      parca(halka(0.03, 0.007), RENK.tereyag, -0.077, 0.163), parca(halka(0.03, 0.007), RENK.tereyag, 0.077, 0.163));
  },
  // çanta
  experience() {
    return grup(parca(kutu(0.25, 0.165, 0.085, 0.022), RENK.gok, 0, 0.0825), parca(kutu(0.256, 0.018, 0.09, 0.006), RENK.krem, 0, 0.095),
      parca(kutu(0.036, 0.04, 0.012, 0.005), RENK.tereyag, 0, 0.092, 0.044), parca(halka(0.036, 0.008, PI), RENK.koyu, 0, 0.163));
  },
  // kep
  education() {
    const ust = parca(kutu(0.2, 0.014, 0.2, 0.005), RENK.leylak, 0, 0.105, 0, 0, PI / 4, 0);
    const kep = grup(parca(silindir(0.07, 0.078, 0.075), RENK.leylak, 0, 0.06), ust, parca(new THREE.SphereGeometry(0.01, 20, 14), RENK.tereyag, 0, 0.115),
      parca(silindir(0.0035, 0.0035, 0.135), RENK.tereyag, 0.06, 0.1135, 0.028, 0, -0.44, PI / 2), parca(silindir(0.0035, 0.0035, 0.07), RENK.tereyag, 0.121, 0.08, 0.056),
      parca(silindir(0.007, 0.012, 0.035), RENK.tereyag, 0.121, 0.034, 0.056));
    kep.rotation.set(0.12, 0, 0);
    return grup(kep);
  },
  // yapı taşları
  skills() {
    const tas = (renk, x, y, a, s = 0.09) => parca(kutu(s, s, s, 0.014), renk, x, y + s / 2, 0, 0, a, 0);
    return grup(tas(RENK.nane, -0.055, 0, 0.15), tas(RENK.pembe, 0.052, 0, -0.12), tas(RENK.tereyag, 0, 0.09, 0.4));
  },
  // konuşma balonları
  other() {
    const balon = (renk, w, h, s) => {
      const uc = parca(new THREE.ConeGeometry(0.02, 0.05, 4), renk, s * w * 0.25, -h / 2 - 0.012, 0, PI, 0, s * 0.35);
      return grup(parca(kutu(w, h, 0.045, 0.02), renk), uc);
    };
    const a = balon(RENK.nane, 0.17, 0.095, -1), b = balon(RENK.koyu, 0.13, 0.075, 1);
    a.position.set(-0.03, 0.155, -0.02);
    b.position.set(0.055, 0.075, 0.04);
    a.add(...[-0.04, 0, 0.04].map((x) => parca(new THREE.SphereGeometry(0.0095, 18, 12), RENK.krem, x, 0, 0.022)));
    return grup(a, b);
  },
  // zarf
  contact() {
    const kapak = new THREE.Shape([[-0.118, 0], [0.118, 0], [0.012, -0.083], [-0.012, -0.083]].map(([x, y]) => new THREE.Vector2(x, y)));
    const zarf = grup(parca(kutu(0.25, 0.165, 0.022, 0.009), RENK.krem, 0, 0.0825),
      parca(new THREE.ExtrudeGeometry(kapak, { depth: 0.004, bevelSize: 0.004, bevelThickness: 0.002, bevelSegments: 3 }), RENK.pembe, 0, 0.156, 0.011),
      parca(silindir(0.02, 0.02, 0.009), RENK.koyu, 0, 0.078, 0.02, PI / 2));
    zarf.rotation.x = -0.16;
    return grup(zarf);
  },
};
