// Sihir: eşyaların kendi açılışı, içlerinden uçup pop-up'a dönüşen parçalar ve pırıltılar.
import * as THREE from 'three';
import { RENK } from './room.js';

const kis = (x, a, b) => Math.min(b, Math.max(a, x));
const yumusa = (x) => { x = kis(x, 0, 1); return x * x * (3 - 2 * x); };
const { sin, cos, PI } = Math;
const Q = new THREE.Quaternion(), V = new THREE.Vector3(), X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0);
const don = (n, eksen, aci) => n.quaternion.copy(n.userData.q0).multiply(Q.setFromAxisAngle(eksen, aci));

/** Devrilen blok: nereye düşer (odanın eksenlerinde), kaç çeyrek döner, ne zaman kopar. */
const DUS = [[-0.03, 0, -0.03, 0, 0.1], [0.03, 0, -0.04, 0, 0.1], [0.03, -0.15, 0.2, 1, 0.12], [-0.18, -0.3, 0.16, 2, 0], [0.05, 0, 0.02, 0, 0.3]];
const SEK = (x) => (x < 0.6 ? (x / 0.6) ** 2 : 1 - 0.16 * sin((PI * (x - 0.6)) / 0.4));      // düşer, bir kez seker
function dus(e, k, i, q) {
  const [x, y, z, ceyrek, bas] = DUS[i], s = kis((q - bas) / (1 - bas), 0, 1), u = 1 - (1 - s) ** 2;
  V.set(x * u, y * SEK(s) + (ceyrek ? 0.05 * sin(PI * Math.min(1, s * 2)) : 0), z * u);
  k.position.add(V.applyQuaternion(e.ters ??= k.parent.getWorldQuaternion(new THREE.Quaternion()).invert()));
  if (ceyrek) k.quaternion.multiply(Q.setFromAxisAngle(X, (ceyrek * u * PI) / 2));
}

/** p: 0 kapalı, 1 açık (biraz aşabilir); t: açık kaldığı süre. Her eşya kendi işini yapar. */
export const ACILIS = {
  desk({ d }, p, t) { don(d.ekran, X, -0.14 * p); d.ekran.userData.isik.color.setScalar(1 + p * (0.35 + 0.08 * sin(t * 5))); },
  books({ d }, p, t) { const k = d.kep; k.position.copy(k.userData.p0).y += p * (0.05 + 0.012 * sin(t * 2.4)); don(k, Y, p * 2 * PI); },
  globe(e, p, t, dt) {
    const { d } = e;
    e.tur_ = (e.tur_ ?? 1.9) + dt * (0.22 + 1.1 * kis(p, 0, 1) + 9 * Math.exp(-e.zipla * 1.6));
    for (const [n, s] of [[d.kure_ust, 1], [d.kure_alt, -1]]) { don(n, Y, e.tur_); n.position.copy(n.userData.p0).addScaledVector(V.copy(Y).applyQuaternion(n.userData.q0), s * 0.085 * p); }
    d.kure_ic.scale.setScalar(0.6 + 0.62 * p + 0.04 * p * sin(t * 4));
  },
  briefcase({ d }, p, t) { don(d.canta_kapak, X, -1.75 * p + 0.03 * p * sin(t * 2)); },
  trophy(e, p, t, dt) { const k = e.d.kupa; if (!e.tutulu) e.kaldir = (e.kaldir ?? 0) * Math.exp(-2.5 * dt); k.position.copy(k.userData.p0).y += (e.kaldir ?? 0) + p * (0.06 + 0.012 * sin(t * 2.6)); don(k, Y, p * 2 * PI + 0.5 * p * sin(t * 0.9)); },
  blocks(e, p, t, dt) {
    const { d } = e;
    if (!e.tutulu) e.devrik = Math.max(0, (e.devrik ?? 0) - 2.2 * dt);
    for (let i = 0; i < 5; i++) { const k = d[`kup${i}`], a = i * 1.257 + t * 0.5 * p; k.position.copy(k.userData.p0); k.position.x += p * 0.05 * cos(a); k.position.z += p * 0.05 * sin(a); k.position.y += p * (0.035 + 0.03 * i + 0.014 * sin(t * 2.2 + i)); don(k, Y, p * (0.5 * sin(t * 0.7 + i) + (i % 2 ? PI / 2 : -PI / 2))); if (e.devrik) dus(e, k, i, e.devrik); }
  },
  mailbox({ d }, p) { don(d.kutu_kapak, X, 1.95 * p); },
};

// Uçan parçalar: hangi model, kaç tane, büyüklük
const UCAN = {
  desk: { ne: 'kagit', kac: 6, boy: 1.7, renk: [RENK.gok, RENK.pembe, RENK.nane, RENK.tereyag, RENK.krem, RENK.gul] }, books: { ne: 'kitap', kac: 1, boy: 2.1 }, globe: { ne: 'top', kac: 9, boy: 1.5 }, briefcase: { ne: 'kagit', kac: 6, boy: 1.7 },
  trophy: { ne: 'yildiz', kac: 9, boy: 1.6 }, blocks: { ne: 'kup', kac: 5, boy: 1.6 }, avatar: { ne: 'tac', kac: 13, boy: 1.6 }, mailbox: { ne: 'zarf', kac: 1, boy: 2 },
};
const RENKLER = [RENK.gul, RENK.tereyag, RENK.nane, RENK.gok, RENK.krem];

const NOKTA_V = `attribute vec4 a; attribute vec3 renk; varying vec3 r; varying float o; uniform float zaman, olcek;
void main() { r = renk; vec3 p = position; float isik = .5 + .5 * sin(zaman * a.y + a.x);
  if (a.w > .5) { p += vec3(sin(zaman * .21 * a.y + a.x), .6 * sin(zaman * .17 * a.y + a.x * 2.), sin(zaman * .13 * a.y + a.x * 3.)) * .28; o = isik * isik; } else o = .45 + .4 * isik;
  vec4 m = modelViewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * m; gl_PointSize = olcek * a.z / -m.z; }`;
const NOKTA_F = `varying vec3 r; varying float o; void main() { float u = length(gl_PointCoord - .5) * 2.; float k = pow(max(0., 1. - u), 2.4); gl_FragColor = vec4(r, k * o); }`;
const PUL_V = `attribute vec4 a; attribute vec3 renk; varying vec3 r; varying float o; uniform float olcek;
void main() { r = renk; o = a.x; vec4 m = modelViewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * m; gl_PointSize = olcek * a.y * (.35 + .65 * a.x) / -m.z; }`;
const PUL_F = `varying vec3 r; varying float o; void main() { vec2 p = abs(gl_PointCoord - .5) * 2.; float y = max(0., 1. - pow(pow(p.x, .5) + pow(p.y, .5), 1.)); float c = max(0., 1. - length(p) * 1.25);
  float k = smoothstep(0., .16, y) + c * c * .7; if (k < .01) discard; gl_FragColor = vec4(mix(r, vec3(1.), smoothstep(.1, .5, y) * .8), min(1., k) * min(1., o * 1.6)); }`;
const PULSAYI = 520;

export class Sihir {
  constructor(sahne, oda) {
    Object.assign(this, { sahne, oda });
    this.model = {};
    for (const ad of ['kitap_sol', 'kitap_sag', 'zarf', 'kagit', 'tac']) { const n = this.model[ad] = oda.d[`ucan_${ad}`]; n.removeFromParent(); n.position.set(0, 0, 0); }
    const m = (g, r) => new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: r, roughness: 0.5, emissive: r, emissiveIntensity: 0.35 }));
    this.model.top = m(new THREE.SphereGeometry(0.028, 16, 12), '#ffffff');
    this.model.kup = m(new THREE.BoxGeometry(0.07, 0.07, 0.07), '#ffffff');
    const y = new THREE.Shape(Array.from({ length: 10 }, (_, i) => { const a = i * PI / 5 + PI / 2, r = i % 2 ? 0.016 : 0.037; return new THREE.Vector2(cos(a) * r, sin(a) * r); }));
    this.model.yildiz = m(new THREE.ExtrudeGeometry(y, { depth: 0.008, bevelSize: 0.003, bevelThickness: 0.003, bevelSegments: 2 }), '#ffffff');
    this.ucanlar = [];
    this.ortam(oda.bilgi.ampul);
    const g = this.pg = new THREE.BufferGeometry();
    for (const [ad, n] of [['position', 3], ['a', 4], ['renk', 3]]) g.setAttribute(ad, new THREE.BufferAttribute(new Float32Array(PULSAYI * n), n).setUsage(THREE.DynamicDrawUsage));
    this.pul = Array.from({ length: PULSAYI }, () => ({ o: 0, v: new THREE.Vector3(), p: new THREE.Vector3(), sure: 1, boy: 1 }));
    this.sira = 0;
    this.pm = new THREE.ShaderMaterial({ vertexShader: PUL_V, fragmentShader: PUL_F, transparent: true, depthTest: false, depthWrite: false, uniforms: { olcek: { value: 1 } } });
    const n = new THREE.Points(g, this.pm);
    n.frustumCulled = false;
    n.renderOrder = 12;
    sahne.add(n);
  }

  /** Ampullerin parıltısı ve havada süzülen ışıklı polenler. */
  ortam(ampul) {
    const l = [...ampul.map((p) => [p, 0.3, '#ffe9a0', 0]), ...Array.from({ length: 34 }, () => [[(Math.random() - 0.5) * 5.4, 0.3 + Math.random() * 1.9, -1.2 + Math.random() * 2.4], 0.055 + Math.random() * 0.06, Math.random() < 0.5 ? '#fff6c4' : '#ffffff', 1])];
    const g = new THREE.BufferGeometry(), c = new THREE.Color();
    g.setAttribute('position', new THREE.Float32BufferAttribute(l.flatMap((q) => q[0]), 3));
    g.setAttribute('a', new THREE.Float32BufferAttribute(l.flatMap((q) => [Math.random() * 6.28, 0.7 + Math.random() * 1.8, q[1], q[3]]), 4));
    g.setAttribute('renk', new THREE.Float32BufferAttribute(l.flatMap((q) => c.set(q[2]).convertLinearToSRGB().toArray()), 3));
    this.om = new THREE.ShaderMaterial({ vertexShader: NOKTA_V, fragmentShader: NOKTA_F, transparent: true, depthWrite: false, uniforms: { zaman: { value: 0 }, olcek: { value: 1 } } });
    const n = new THREE.Points(g, this.om);
    n.frustumCulled = false;
    n.renderOrder = 5;
    this.sahne.add(n);
  }

  sac(p, kac, hiz = 0.3, boy = 0.09, renkler = RENKLER, sure = 0.9) {
    const c = new THREE.Color();
    for (let i = 0; i < kac; i++) {
      const q = this.pul[this.sira = (this.sira + 1) % PULSAYI];
      q.p.copy(p);
      q.v.set(Math.random() - 0.5, Math.random() - 0.35, Math.random() - 0.5).normalize().multiplyScalar(hiz * (0.3 + 0.9 * Math.random()));
      Object.assign(q, { o: 1, sure: sure * (0.6 + 0.8 * Math.random()), boy: boy * (0.5 + 0.9 * Math.random()) });
      c.set(renkler[(Math.random() * renkler.length) | 0]).convertLinearToSRGB().toArray(this.pg.attributes.renk.array, this.sira * 3);
      this.pg.attributes.renk.needsUpdate = true;
    }
  }

  /** Elde tutulan kapalı kitap. */
  kitap() { const g = new THREE.Group(), kanat = [this.model.kitap_sol.clone(), this.model.kitap_sag.clone()]; g.add(...kanat); this.sahne.add(g); return { g, kanat }; }

  /** Eşyanın içinden parçalar çıkar, kıvrılarak hedefe uçar. hedef(): dünya noktası (kamera oynadıkça değişir).
   *  vardi(kaçıncı, toplam, parça): her parça varınca; tek parça küçülmeden, olduğu boyda teslim edilir. */
  ucur(e, hedef, vardi, sure = 1.45) {
    const u = UCAN[e.tur], kap = [];
    for (let i = 0; i < u.kac; i++) {
      const elde = e.elde, g = elde ?? new THREE.Group();
      let kanat;
      if (elde) { kanat = [...elde.children]; e.elde = null; } else if (u.ne === 'kitap') { kanat = [this.model.kitap_sol.clone(), this.model.kitap_sag.clone()]; g.add(...kanat); } else {
        const m = this.model[u.ne].clone();
        const r = u.ne === 'kagit' ? u.renk?.[i] : u.ne === 'yildiz' ? [RENK.tereyag, '#f7c95c'][i % 2] : u.ne === 'tac' ? null : RENKLER[i % 4];
        if (r) m.traverse((o) => { if (o.isMesh) { o.material = o.material.clone(); o.material.color.set(r); if (u.ne !== 'kagit') o.material.emissive.set(r); } });
        g.add(m);
      }
      if (!elde) g.scale.setScalar(0);
      this.sahne.add(g);
      const f = u.kac > 1 ? i / (u.kac - 1) : 0;
      kap.push({ g, kanat, q0: elde?.quaternion.clone(), s0: elde ? elde.scale.x / u.boy : 0, bas: f * 0.38, sure: sure - 0.38 * (u.kac > 1 ? 1 : 0), boy: u.boy, ne: u.ne, a: i * 2.4, sag: (i % 2 ? 1 : -1) * (0.1 + 0.16 * f), yuk: 0.3 + 0.25 * ((i * 7) % 5) / 5 });
    }
    return new Promise((bitti) => { this.ucanlar.push({ kap, bas: kap[0].q0 ? kap[0].g.position.clone() : e.dokun.clone(), hedef, vardi, varan: 0, t: 0, son: sure, bitti }); });
  }

  dagit() { for (const u of this.ucanlar) { u.kap.forEach((k) => k.g.removeFromParent()); u.bitti(); } this.ucanlar = []; }

  kare(dt, kamera, yukseklik) {
    const olcek = yukseklik / 2 / Math.tan((kamera.fov * PI) / 360);
    this.om.uniforms.zaman.value += dt;
    this.om.uniforms.olcek.value = this.pm.uniforms.olcek.value = olcek;
    this.ucanlar = this.ucanlar.filter((u) => {
      u.t += dt;
      const son = u.hedef(), n = V;
      for (const k of u.kap) {
        const s = kis((u.t - k.bas) / k.sure, 0, 1), e = yumusa(s);
        const orta = new THREE.Vector3().lerpVectors(u.bas, son, 0.4).add(new THREE.Vector3(k.sag, k.yuk, 0.18));
        n.copy(u.bas).multiplyScalar((1 - e) ** 2).addScaledVector(orta, 2 * e * (1 - e)).addScaledVector(son, e * e);
        const y = 0.13 * sin(PI * s) * (u.kap.length > 1 ? 1 : 0.25), a = k.a + s * 7;                  // yol boyunca sarmal
        k.g.position.set(n.x + y * cos(a), n.y + y * sin(a), n.z);
        k.g.quaternion.copy(kamera.quaternion).multiply(Q.setFromEuler(new THREE.Euler(k.ne === 'zarf' || k.ne === 'kitap' ? 0.3 * sin(s * 6) : s * 5 + k.a, (1 - e) * (k.kanat ? 3.2 : 6.3), (1 - e) * 1.2 * sin(k.a + 1))));
        k.g.scale.setScalar(k.boy * (k.s0 + (1 - k.s0) * yumusa(s * 5)) * (k.kanat || k.ne === 'zarf' ? 1 + 0.5 * e : 1) * (s > 0.9 && u.kap.length > 1 ? 1 - (s - 0.9) * 9 : 1));
        if (s > 0.93 && u.kap.length > 1 && !k.vardi) { k.vardi = true; u.vardi?.(++u.varan, u.kap.length); }
        if (k.q0) k.g.quaternion.copy(k.q0.clone().slerp(k.g.quaternion, yumusa(s / 0.35)));          // eldeki duruşundan başlar
        if (k.kanat) { const c = 1.5 * (1 - yumusa((s - 0.45) / 0.4)) + 0.12; k.kanat[0].rotation.y = c; k.kanat[1].rotation.y = -c; }
        if (s > 0.02 && s < 0.97 && Math.random() < (u.kap.length > 1 ? 0.35 : 0.95)) this.sac(k.g.position, 1, 0.08, 0.1);
      }
      if (u.t < u.son) return true;
      this.sac(son, 34, 0.9, 0.13);
      if (u.kap.length === 1) u.vardi?.(1, 1, u.kap[0].g);
      u.kap.forEach((k) => k.g.removeFromParent());
      u.bitti();
      return false;
    });
    const { position: p, a } = this.pg.attributes;
    this.pul.forEach((q, i) => {
      if (q.o > 0) { q.o = Math.max(0, q.o - dt / q.sure); q.v.multiplyScalar(1 - 1.6 * dt); q.v.y -= 0.14 * dt; q.p.addScaledVector(q.v, dt); }
      p.setXYZ(i, q.p.x, q.p.y, q.p.z);
      a.setXYZW(i, q.o, q.o > 0 ? q.boy : 0, 0, 0);
    });
    p.needsUpdate = a.needsUpdate = true;
  }
}
