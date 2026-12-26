// Sahne: oda, karakter, kamera ve akış. Bir eşya seçilince karakter gider, dokunur, döner ve anlatır.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { ODA, RENK, oda } from './room.js';
import { Avatar } from './avatar.js';

const genis = matchMedia('(min-width: 860px)');
const sakin = matchMedia('(prefers-reduced-motion: reduce)').matches;
const EV = new THREE.Vector3(-0.3, 0, 0.42);                // karakterin beklediği yer
const yaklas = (a, b, hiz, dt) => a + (b - a) * (1 - Math.exp(-hiz * dt));
const kis = (x, a, b) => Math.min(b, Math.max(a, x));

export class Dunya {
  /** yer: DOM öğesi; bolumler: [{ id, object, dugme }]; sec(id); dokun(): karaktere basılınca */
  constructor(yer, bolumler, { sec, dokun, tik }) {
    Object.assign(this, { yer, tik });
    const r = this.cizer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    r.setPixelRatio(Math.min(devicePixelRatio, 2));
    r.toneMapping = THREE.NeutralToneMapping;
    r.toneMappingExposure = 1.0;
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    yer.append(r.domElement);
    const s = this.sahne = new THREE.Scene(), pm = new THREE.PMREMGenerator(r);
    s.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    s.environmentIntensity = 0.55;
    pm.dispose();
    const gunes = new THREE.DirectionalLight('#fff1de', 2.1);
    gunes.position.set(-1.6, 4.6, 4.4);
    gunes.target.position.set(0, 0.5, -0.4);
    gunes.castShadow = true;
    gunes.shadow.mapSize.set(2048, 2048);
    gunes.shadow.radius = 4;
    gunes.shadow.normalBias = 0.012;
    Object.assign(gunes.shadow.camera, { left: -3.2, right: 3.2, top: 2.6, bottom: -2.6, near: 1, far: 10 });
    s.add(gunes, gunes.target, new THREE.HemisphereLight('#ffffff', '#f7cdbb', 0.85));
    const { g, esyalar } = oda(bolumler);
    s.add(g);
    this.oda = g;
    this.esyalar = esyalar;
    esyalar.forEach((e, i) => {
      e.dugme = bolumler[i].dugme;
      for (const [ne, bu] of [['pointerenter', e], ['pointerleave', null], ['focus', e], ['blur', null]]) e.dugme.addEventListener(ne, () => this.uzerinde(bu));
    });
    this.kamera = new THREE.PerspectiveCamera(27, 1, 0.1, 40);
    this.k = { x: 0, y: 1.05, h: 3, dx: 0, dy: 0 };
    this.kaydir = 0;
    this.fare = new THREE.Vector2();
    this.isin = new THREE.Raycaster();
    this.efektler = [];
    new ResizeObserver(() => this.boy()).observe(yer);
    this.boy();
    Object.assign(this.k, this.cerceve());
    let basili = null;
    yer.addEventListener('pointerdown', (e) => { basili = { x: e.clientX, k: this.kaydir, oynadi: false }; });
    addEventListener('pointermove', (e) => {
      this.fare.set((e.clientX / innerWidth) * 2 - 1, 1 - (e.clientY / innerHeight) * 2);
      if (basili && !genis.matches && !this.acik) { const d = (e.clientX - basili.x) / yer.clientWidth; if (Math.abs(d) > 0.02) basili.oynadi = true; if (basili.oynadi) this.kaydir = kis(basili.k - d * this.k.h * this.kamera.aspect, -2.4, 2.4); }
      else if (e.target === r.domElement) this.uzerinde(this.altinda(e).esya ?? null);
    });
    yer.addEventListener('pointerup', (e) => {
      const oynadi = basili?.oynadi;
      basili = null;
      if (oynadi) return;
      const { esya, karakter } = this.altinda(e);
      if (karakter) dokun(); else if (esya) sec(esya.id);
    });
    addEventListener('pointercancel', () => { basili = null; });
    let son = performance.now();
    r.setAnimationLoop((an) => { const dt = Math.min(0.05, (an - son) / 1000); son = an; this.kare(dt); });
  }

  async yukle(url, ilerle) {
    const a = this.avatar = await Avatar.yukle(url, ilerle);
    a.yer.copy(EV);
    this.sahne.add(a.kok);
    this.kutu = new THREE.Mesh(new THREE.CapsuleGeometry(0.2, 0.85, 4, 12), new THREE.MeshBasicMaterial());
    this.kutu.position.y = 0.62;
    this.kutu.visible = false;
    a.kok.add(this.kutu);
    await this.cizer.compileAsync(this.sahne, this.kamera).catch(() => {});
  }

  boy() {
    const w = this.yer.clientWidth || 1, h = this.yer.clientHeight || 1;
    this.cizer.setSize(w, h);
    this.kamera.aspect = w / h;
    this.kamera.updateProjectionMatrix();
  }

  altinda(e) {
    const b = this.yer.getBoundingClientRect();
    this.isin.setFromCamera(new THREE.Vector2(((e.clientX - b.left) / b.width) * 2 - 1, 1 - ((e.clientY - b.top) / b.height) * 2), this.kamera);
    if (this.kutu) { this.kutu.visible = true; const v = this.isin.intersectObject(this.kutu).length; this.kutu.visible = false; if (v) return { karakter: true }; }
    return { esya: this.esyalar.find((o) => this.isin.intersectObject(o.nesne, true).length) };
  }

  uzerinde(e) {
    if (this.secili === e) return;
    this.secili?.dugme.classList.remove('uzerinde');
    e?.dugme.classList.add('uzerinde');
    this.yer.classList.toggle('uzerinde', !!e);
    this.secili = e;
  }

  /** Karakter eşyaya yürür, sırtı bize dönük dokunur, yana çekilip bize döner. Yarıda kesilirse false. */
  async git(id) {
    const e = this.esyalar.find((x) => x.id === id), a = this.avatar, sira = this.sira = (this.sira ?? 0) + 1, sürer = () => sira === this.sira;
    if (!e) return false;
    this.gidilen = e;
    if (!a) return true;
    a.sus();
    a.ruh = 'mutlu';
    if (!sakin) {
      if (!await a.git(e.dur, e.yuz) || !sürer()) return false;
      a.uzan = e.dokun;
      await a.oynat('Tap', { saniye: 0.6, is: () => { if (sürer()) this.tiklandi(e); } });
      if (!sürer()) return false;
    } else this.tiklandi(e);
    this.anlatan = e;
    if (!await a.git(e.konus, e.kamera || this.onYuz(e.konus)) || !sürer()) return false;
    a.ruh = 'sakin';
    return true;
  }

  async evine() {
    const sira = this.sira = (this.sira ?? 0) + 1;
    this.gidilen = this.anlatan = null;
    if (this.avatar && await this.avatar.git(EV, this.onYuz(EV)) && sira === this.sira) this.avatar.ruh = 'sakin';
  }

  onYuz(p) { return Math.atan2(kis(this.kaydir - p.x, -1, 1) * 0.35, 5); }

  /** Tıklama efekti: parmak ucunda halkalar ve parıltılar, eşya da zıplar. */
  tiklandi(e) {
    e.zipla = 0;
    this.tik?.();
    const g = new THREE.Group(), renk = [RENK.gul, RENK.tereyag, RENK.nane, RENK.gok, RENK.krem];
    g.position.copy(e.dokun);
    const halka = [0, 0.14].map((bekle, i) => { const m = new THREE.Mesh(new THREE.RingGeometry(0.86, 1, 48), new THREE.MeshBasicMaterial({ color: i ? '#ffffff' : RENK.gul, transparent: true, side: THREE.DoubleSide, depthTest: false, depthWrite: false, toneMapped: false })); m.renderOrder = 9; m.userData = { bekle }; g.add(m); return m; });
    const pul = Array.from({ length: 14 }, (_, i) => { const a = (i / 14) * Math.PI * 2, m = new THREE.Mesh(i % 2 ? new THREE.SphereGeometry(0.011, 12, 8) : new THREE.OctahedronGeometry(0.016), new THREE.MeshBasicMaterial({ color: renk[i % 5], transparent: true, depthTest: false, toneMapped: false })); m.renderOrder = 10; m.userData.v = new THREE.Vector3(Math.cos(a), Math.sin(a) + 0.35, 0.3).multiplyScalar(0.42 + 0.3 * ((i * 7) % 5) / 5); g.add(m); return m; });
    this.sahne.add(g);
    this.efektler.push({ g, halka, pul, t: 0 });
  }

  /** Kameranın çerçevesi: x, y ortası; h görünen yükseklik (m). */
  cerceve() {
    const oran = this.kamera.aspect, a = this.avatar?.yer ?? EV;
    if (this.acik) {
      if (!genis.matches) return { x: a.x, y: 0.9, z: a.z, h: 1.95, aci: this.anlatan?.kamera ?? 0 };
      const h = 1.75, aci = this.anlatan?.kamera ?? 0, yan = h * oran * 0.24;
      return { x: a.x + yan * Math.cos(aci), y: 0.80, z: a.z - yan * Math.sin(aci), h, aci };
    }
    if (!genis.matches) return { x: kis(this.kaydir, -1.5, 1.5), y: 1.0, z: 0, h: Math.max(2.5, 2.3 / oran) };
    return { x: 0, y: 1.06, z: 0, h: Math.max(2.95, 5.15 / oran) };
  }

  ac(acik) { this.acik = acik; this.uzerinde(null); if (acik) return; this.kaydir = genis.matches ? 0 : kis(this.avatar?.yer.x ?? 0, -1.5, 1.5); }

  kare(dt) {
    const { k, kamera } = this, c = this.cerceve(), hiz = sakin ? 99 : 3.4;
    for (const n of ['x', 'y', 'z', 'h', 'aci']) k[n] = yaklas(k[n] ?? 0, c[n] ?? 0, hiz, dt);
    const oyna = sakin || !genis.matches ? 0 : 1;
    k.dx = yaklas(k.dx, this.fare.x * 0.42 * oyna, 3, dt);
    k.dy = yaklas(k.dy, this.fare.y * 0.16 * oyna, 3, dt);
    const uzak = k.h / 2 / Math.tan((kamera.fov * Math.PI) / 360);
    kamera.position.set(k.x + k.dx + uzak * Math.sin(k.aci), k.y + uzak * 0.115 + k.dy, k.z + uzak * Math.cos(k.aci));
    kamera.lookAt(k.x, k.y, k.z);
    kamera.updateMatrixWorld();

    for (const e of this.esyalar) {
      e.kalk = yaklas(e.kalk, (e === this.secili && !this.acik) || e === this.anlatan ? 1 : 0, 9, dt);
      e.zipla += dt;
      const z = e.zipla < 0.9 ? Math.sin(e.zipla * 17) * Math.exp(-e.zipla * 5.5) : 0, o = e.oynar;
      if (o && !sakin) { o.position.y = 0.022 * e.kalk + 0.05 * Math.max(0, z); o.scale.set(1 + 0.05 * e.kalk - 0.16 * z, 1 + 0.05 * e.kalk + 0.2 * z, 1 + 0.05 * e.kalk - 0.16 * z); }
      if (e.doner && !sakin) e.doner.rotation.y += dt * (0.25 + 2.2 * Math.exp(-e.zipla * 1.2));
    }
    this.efektler = this.efektler.filter((f) => {
      f.t += dt;
      f.g.quaternion.copy(kamera.quaternion);
      for (const h of f.halka) { const t = kis((f.t - h.userData.bekle) / 0.55, 0, 1); h.scale.setScalar(0.02 + 0.19 * (1 - (1 - t) ** 3)); h.material.opacity = t > 0 ? (1 - t) ** 1.2 : 0; }
      for (const p of f.pul) { const t = kis(f.t / 0.75, 0, 1); p.position.copy(p.userData.v).multiplyScalar(0.55 * (1 - (1 - t) ** 2.4)); p.position.y -= 0.12 * t * t; p.scale.setScalar(1.2 * (1 - t)); p.rotation.z = t * 4; p.material.opacity = 1 - t * t; }
      if (f.t < 0.85) return true;
      this.sahne.remove(f.g);
      f.g.traverse((m) => { m.geometry?.dispose(); m.material?.dispose(); });
      return false;
    });
    const an = new Date(), [saat, dk] = this.oda.userData.saat;
    dk.rotation.z = -(an.getMinutes() / 60) * Math.PI * 2;
    saat.rotation.z = -((an.getHours() % 12) / 12 + an.getMinutes() / 720) * Math.PI * 2;

    const a = this.avatar;
    if (a) {
      let bak = null;
      if (this.gidilen && this.gidilen !== this.anlatan) bak = this.gidilen.dokun;
      else {
        bak = this.bakis ??= new THREE.Vector3();
        bak.copy(kamera.position);
        if (!this.acik && genis.matches && !a.is) { this.isin.setFromCamera(this.fare, kamera); this.isin.ray.at(uzak * 0.72, bak); }   // boştayken imleci izler
      }
      a.kare(dt, bak);
    }
    this.cizer.render(this.sahne, kamera);
    this.etiketle();
  }

  etiketle() {
    const w = this.yer.clientWidth, h = this.yer.clientHeight, v = this.v ??= new THREE.Vector3();
    if (!this.acik) for (const e of this.esyalar) {
      v.copy(e.etiket);
      v.y += 0.03 * e.kalk;
      v.project(this.kamera);
      e.dugme.style.setProperty('--x', `${(((v.x + 1) / 2) * w).toFixed(1)}px`);
      e.dugme.style.setProperty('--y', `${(((1 - v.y) / 2) * h).toFixed(1)}px`);
    }
    const b = this.balon;
    if (b && this.avatar && !b.hidden) {
      v.copy(this.avatar.yer).setY(1.3).project(this.kamera);
      const en = b.offsetWidth / 2 + 14, x = kis(((v.x + 1) / 2) * w, en, w - en), y = Math.max(((1 - v.y) / 2) * h, b.offsetHeight + (genis.matches ? 84 : 70));
      b.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%)`;
    }
  }
}
