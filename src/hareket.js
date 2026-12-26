// Karakterin eşyalarla yaptığı işler: çantayı açar, raftan kitap çeker, küreyi döndürür... Her kare elin gideceği nokta hesaplanır,
// kol oraya uzanır (avatar.js); eşyanın parçası da eliyle birlikte oynar. Hazır animasyon dosyası yok.
import * as THREE from 'three';

const kis = (x, a, b) => Math.min(b, Math.max(a, x));
const yum = (x) => { x = kis(x, 0, 1); return x * x * (3 - 2 * x); };
const ara = (t, a, b) => yum((t - a) / (b - a));
const N = (x, y, z) => new THREE.Vector3(x, y, z);
const { sin, cos, PI } = Math;
/** Parçanın üstünde bir nokta: parça oynadıkça onunla gider. */
const tut = (parca, p) => { parca.updateWorldMatrix(true, false); const y = parca.worldToLocal(p.clone()); return () => { parca.updateWorldMatrix(true, false); return parca.localToWorld(y.clone()); }; };

/** sure: hareketin boyu; an: eşyanın açıldığı saniye; egil: gövdenin öne eğimi (radyan);
 *  aci: kameranın yandan bakışı (radyan);
 *  kare(t): { sag, sol } ellerin yeri ve ne kadar uzandığı { p, g }; birak(): yarıda kalırsa da çağrılır. */
export const HAREKET = {
  /** İki eliyle kapağı kaldırır. */
  briefcase(e) {
    const k = e.d.canta_kapak, sag = tut(k, N(-2.445, 0.685, 0.03)), sol = tut(k, N(-2.445, 0.685, 0.22));
    return { aci: 0, sure: 1.65, an: 1.05, egil: 0.24, birak() { e.el = null; }, kare(t) {
      if (t < this.an) e.el = 0.42 * ara(t, 0.55, 1.05); else e.el = null;
      const g = ara(t, 0.15, 0.5) * (1 - ara(t, 1.05, 1.4));
      return { sag: { p: sag(), g }, sol: { p: sol(), g } };
    } };
  },
  /** Kapağı üstünden tutup aşağı çeker. */
  mailbox(e) {
    const el = tut(e.d.kutu_kapak, N(2.225, 0.785, 0.62));
    return { aci: 0, sure: 1.6, an: 1.05, egil: 0.2, birak() { e.el = null; }, kare(t) {
      if (t < this.an) e.el = 0.6 * ara(t, 0.55, 1.05); else e.el = null;
      return { sag: { p: el(), g: ara(t, 0.15, 0.5) * (1 - ara(t, 1.05, 1.35)) } };
    } };
  },
  /** Klavyede iki elle yazar. */
  desk(e, { sihir }) {
    let son = -1;
    const { perde } = e.d.ekran.userData;
    return { aci: 0.62, sure: 1.75, an: 1.3, egil: 0.16, birak() { e.el = null; perde.visible = false; }, kare(t) {
      e.el = 0;
      if (t >= this.an) e.el = null;
      const a = (t - 0.45) * 15, vur = (f) => 0.632 + 0.045 * Math.max(0, sin(a + f)), n = Math.floor(a / PI);
      perde.visible = t > 0.2 && t < this.an;                                   // ekranda yazdıkça kod belirir
      perde.scale.y = Math.max(0.001, 1 - Math.floor(ara(t, 0.4, 1.3) * 9) / 9);
      if (n !== son && t > 0.5 && t < this.an) { son = n; sihir.sac(N(-0.62 + (n % 2 ? 0.07 : -0.07), 0.66, -1.06), 3, 0.22, 0.07); }
      const g = ara(t, 0.12, 0.42) * (1 - ara(t, 1.35, 1.65)), gez = 0.03 * sin(a * 0.37);
      return { sag: { p: N(-0.6 + gez, vur(0), -1.0), g }, sol: { p: N(-0.7 + gez, vur(PI), -1.09), g } };
    } };
  },
  /** Raftan bir kitap çeker, kendine doğru çevirir; kitap elinden uçar. */
  books(e, { sihir, avatar }) {
    const raf = N(-2.0, 0.5, -1.13), on = N(sin(e.yuz), 0, cos(e.yuz)), bana = avatar.yer.clone().addScaledVector(on, 0.3).add(N(0.07, 0, 0.12)).setY(0.72);
    const { g, kanat } = sihir.kitap(), q0 = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, PI / 2, 0)), q1 = new THREE.Quaternion().setFromEuler(new THREE.Euler(-0.5, e.yuz + PI, 0.12, 'YXZ'));
    kanat[0].rotation.y = 1.5; kanat[1].rotation.y = -1.5;
    g.visible = false;
    e.elde = g;
    return { aci: 0.62, sure: 1.85, an: 1.45, egil: 0.2, birak() { if (e.elde) { g.removeFromParent(); e.elde = null; } }, kare(t) {
      const cek = ara(t, 0.55, 0.95), cevir = ara(t, 0.85, 1.35), p = raf.clone().addScaledVector(on, -0.13 * cek).lerp(bana, cevir);
      if (t < this.an) {
        g.visible = t > 0.5;
        g.position.copy(p);
        g.scale.setScalar(0.85);
        g.quaternion.slerpQuaternions(q0, q1, cevir);
      }
      return { sag: { p: p.addScaledVector(on, -0.02).add(N(0, -0.05 * cevir, 0)), g: ara(t, 0.15, 0.5) * (1 - ara(t, 1.45, 1.75)) } };
    } };
  },
  /** Küreyi iki kez çevirir. */
  globe(e) {
    const c = N(-1.3, 0.79, -0.92), yon = Math.atan2(e.dur.x - c.x, e.dur.z - c.z);
    let once = null;
    return { aci: 0.3, sure: 1.8, an: 1.35, egil: 0.2, birak() { e.el = null; }, kare(t) {
      e.el = t < this.an ? 0 : null;
      const geri = ara(t, 0.8, 1.05), a = t < 0.8 ? -0.6 + 1.2 * ara(t, 0.45, 0.8) : t < 1.05 ? 0.6 - 1.2 * geri : -0.6 + 1.3 * ara(t, 1.05, 1.35);
      const deger = t > 0.45 && (t < 0.8 || t > 1.05) && t < 1.35;
      if (deger && once !== null) e.tur_ = (e.tur_ ?? 1.9) + (a - once) * 1.4; else if (t > 0.8 && t < 1.05) e.tur_ += 0.035;
      once = a;
      const r = 0.2 + (t > 0.8 && t < 1.05 ? 0.07 * sin(PI * geri) : 0);
      return { sag: { p: N(c.x + r * sin(yon + a), c.y, c.z + r * cos(yon + a)), g: ara(t, 0.12, 0.45) * (1 - ara(t, 1.35, 1.65)) } };
    } };
  },
  /** Kupayı iki kulpundan tutup havaya kaldırır. */
  trophy(e) {
    const k = e.d.kupa, sag = tut(k, N(0.585, 0.7, -1.18)), sol = tut(k, N(0.45, 0.58, -1.12));
    return { aci: -0.62, sure: 1.8, an: 1.25, egil: 0.2, birak() { e.el = null; e.tutulu = false; }, kare(t) {
      e.el = t < this.an ? 0 : null;
      e.tutulu = t < this.an;
      if (e.tutulu) e.kaldir = 0.13 * ara(t, 0.55, 1.1);
      const g = ara(t, 0.15, 0.5) * (1 - ara(t, 1.25, 1.55));
      return { sag: { p: sag(), g }, sol: { p: sol(), g } };
    } };
  },
  /** Elini savurup blokları devirir. */
  blocks(e) {
    const on = N(sin(e.yuz), 0, cos(e.yuz)), yan = N(-cos(e.yuz), 0, sin(e.yuz)), orta = N(2.27, 0.78, -0.98).addScaledVector(on, -0.08);
    return { aci: -0.28, sure: 1.95, an: 1.45, egil: 0.2, birak() { e.el = null; e.tutulu = false; }, kare(t) {
      e.el = t < this.an ? 0 : null;
      e.tutulu = t < this.an;
      if (e.tutulu) e.devrik = kis((t - 0.68) / 0.62, 0, 1);
      const s = 0.17 - 0.36 * ara(t, 0.5, 0.88);
      return { sag: { p: orta.clone().addScaledVector(yan, s), g: ara(t, 0.12, 0.45) * (1 - ara(t, 0.9, 1.3)) } };
    } };
  },
};
