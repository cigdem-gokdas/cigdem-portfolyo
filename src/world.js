// Sahne: oda, karakter, kamera ve akış. Bir eşya seçilince karakter gider, dokunur, döner ve anlatır.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RENK, odaKur } from './room.js';
import { ACILIS, Sihir } from './magic.js';
import { HAREKET } from './hareket.js';
import { Avatar } from './avatar.js';

const genis = matchMedia('(min-width: 860px), (orientation: landscape) and (max-height: 540px)')   // ikincisi: yan çevrilmiş telefon;
const sakin = matchMedia('(prefers-reduced-motion: reduce)').matches;
const EV = new THREE.Vector3(1.16, 0, 0.36);                // karakterin beklediği yer
const ENGEL = [[-0.1, -0.62], [-1.3, -0.92]];                  // masanın önündeki koltuk ve küre (x, z)
const yaklas = (a, b, hiz, dt) => a + (b - a) * (1 - Math.exp(-hiz * dt));
const kis = (x, a, b) => Math.min(b, Math.max(a, x));

export class Dunya {
  /** yer: DOM öğesi; bolumler: [{ id, object, dugme }]; sec(id): bir eşyaya ya da karaktere basılınca */
  constructor(yer, bolumler, { sec, tik, dene = (is) => is() }) {
    Object.assign(this, { yer, tik, bolumler, dene });
    const r = this.cizer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    r.setPixelRatio(Math.min(devicePixelRatio, 2));
    r.toneMapping = THREE.NeutralToneMapping;
    r.toneMappingExposure = 1.0;
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    yer.append(r.domElement);
    // odanın ışığı hazır pişmiş gelir; bu ışıklar karakter ve hareketli parçalar için
    const s = this.sahne = new THREE.Scene(), pm = new THREE.PMREMGenerator(r);
    s.background = new THREE.Color('#e9c4bd');
    s.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    s.environmentIntensity = 0.6;
    pm.dispose();
    const gunes = this.gunes = new THREE.DirectionalLight('#fff0db', 2.0);
    gunes.castShadow = true;
    gunes.shadow.mapSize.set(1024, 1024);
    gunes.shadow.radius = 5;
    gunes.shadow.normalBias = 0.012;
    Object.assign(gunes.shadow.camera, { left: -0.9, right: 0.9, top: 1.1, bottom: -0.9, near: 1, far: 9 });
    const golge = new THREE.Mesh(new THREE.PlaneGeometry(6, 3.4), new THREE.ShadowMaterial({ color: '#7a3f35', opacity: 0.3 }));
    golge.rotation.x = -Math.PI / 2;
    golge.position.set(0, 0.018, 0.2);
    golge.receiveShadow = true;
    s.add(gunes, gunes.target, golge, new THREE.HemisphereLight('#fff6fb', '#f3b8a4', 0.95));
    this.esyalar = [];
    this.kapi = { acik: 0, hedef: 0 };
    this.kamera = new THREE.PerspectiveCamera(27, 1, 0.4, 40);
    this.k = { x: 0, y: 1.05, h: 3, dx: 0, dy: 0 };
    this.kaydir = 0;
    this.fare = new THREE.Vector2();
    this.isin = new THREE.Raycaster();
    this.efektler = [];
    new ResizeObserver(() => this.boy()).observe(yer);
    this.boy();
    Object.assign(this.k, this.cerceve());
    let basili = null, kaydi = false;
    yer.addEventListener('pointerdown', (e) => { basili = { x: e.clientX, k: this.kaydir, oynadi: false }; });
    addEventListener('pointermove', (e) => {
      this.fare.set((e.clientX / innerWidth) * 2 - 1, 1 - (e.clientY / innerHeight) * 2);
      if (basili && !genis.matches && !this.acik) { const d = (e.clientX - basili.x) / yer.clientWidth; if (Math.abs(d) > 0.02) basili.oynadi = true; if (basili.oynadi) this.kaydir = kis(basili.k - d * this.k.h * this.kamera.aspect, -2, 2); }
      else if (e.target === r.domElement) { const q = this.altinda(e); this.uzerinde(q.karakter ? this.ben : q.esya ?? null); };
    });
    yer.addEventListener('pointerup', () => {
      kaydi = basili?.oynadi;
      basili = null;
    });
    // pointerup değil click: Safari ses iznini click'le verir
    yer.addEventListener('click', (e) => {
      if (kaydi) return;
      const { esya, karakter } = this.altinda(e);
      if (karakter) sec(this.ben.id); else if (esya) sec(esya.id);
    });
    addEventListener('pointercancel', () => { basili = null; });
    let son = performance.now();
    r.setAnimationLoop((an) => { const dt = Math.min(0.05, (an - son) / 1000); son = an; this.kare(dt); });
  }

  /** Oda ve karakter birlikte gelir; ikisi de hazır olmadan çözülmez. */
  async yukle(ilerle) {
    const pay = { oda: 0, avatar: 0 }, say = (ad, toplam) => (e) => { pay[ad] = Math.min(1, e.loaded / (e.total || toplam)); ilerle((pay.oda + pay.avatar) / 2); };
    const [gltf, isik, a] = await Promise.all([
      this.dene(() => new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync('./assets/oda.glb', say('oda', 9e5))),
      this.dene(() => new THREE.TextureLoader().loadAsync('./assets/oda-isik.webp')),
      this.dene(() => Avatar.yukle('./assets/avatar.glb', say('avatar', 1e6)))]);
    const o = this.oda = odaKur(gltf, isik, this.bolumler);
    this.esyalar = o.esyalar;
    const b = this.bolumler.find((x) => x.object === 'avatar');
    this.ben = { id: b.id, dugme: b.dugme, tur: 'avatar', dokun: new THREE.Vector3(), kalk: 0 };            // Hakkımda: karakterin kendisi
    [...o.esyalar, this.ben].forEach((e) => {
      for (const [ne, bu] of [['pointerenter', e], ['pointerleave', null], ['focus', e], ['blur', null]]) e.dugme.addEventListener(ne, () => this.uzerinde(bu));
    });
    this.sihir = new Sihir(this.sahne, o);
    this.sahne.add(o.g);
    this.avatar = a;
    a.kok.position.set(o.bilgi.kapi, 0, -2.75);
    a.kok.rotation.y = a.yon = 0;
    this.sahne.add(a.kok);
    this.kutu = new THREE.Mesh(new THREE.CapsuleGeometry(0.2, 0.85, 4, 12), new THREE.MeshBasicMaterial());
    this.kutu.position.y = 0.62;
    this.kutu.visible = false;
    a.kok.add(this.kutu);
    if (!genis.matches) this.kaydir = EV.x;                  // dar ekranda giriş kapısı görünsün
    Object.assign(this.k, this.cerceve());
    await this.cizer.compileAsync(this.sahne, this.kamera).catch(() => {});
    this.kare(0.016);
  }

  /** İlk açılış: kapı açılır, karakter içeri yürür. Yarıda bir eşyaya basılırsa false. */
  async giris() {
    const sira = this.sira = (this.sira ?? 0) + 1;
    this.avatar.ruh = 'mutlu';
    return await this.yuru(EV, this.onYuz(EV)) && sira === this.sira;
  }

  /** Karakter dışarıdaysa önce kapıdan geçer. */
  async yuru(hedef, yuz) {
    const a = this.avatar, x = this.oda.bilgi.kapi;
    if (a.yer.z < -1.1) {
      if (sakin) a.yer.set(x, 0, -0.95);
      else {
        this.kapi.hedef = 1;
        this.sihir.sac(new THREE.Vector3(x, 1.1, -1.35), 26, 0.7, 0.13, undefined, 1.3);
        const bu = this.sira;
        if (this.kapi.acik < 0.5) await new Promise((r) => { setTimeout(r, 420); });
        if (bu !== this.sira || !await a.git(new THREE.Vector3(x, 0, -0.95))) return false;
      }
      this.kapi.hedef = 0;
    }
    // koltuğun ve kürenin önünden dolanır; içlerinden geçmez
    if (!sakin) {
      const bas = a.yer.clone(), yol = [], boy = bas.distanceToSquared(hedef) || 1;
      for (const [x, z] of ENGEL) {
        const t = kis(((x - bas.x) * (hedef.x - bas.x) + (z - bas.z) * (hedef.z - bas.z)) / boy, 0, 1), p = new THREE.Vector3().lerpVectors(bas, hedef, t);
        if (t > 0.05 && t < 0.95 && Math.hypot(p.x - x, p.z - z) < 0.55) yol.push([t, new THREE.Vector3(x, 0, z + 0.66)]);
      }
      for (const [, p] of yol.sort((m, n) => m[0] - n[0])) if (!await a.git(p)) return false;
    }
    return a.git(hedef, yuz);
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
  async git(id, olay = {}) {
    if (id === this.ben?.id) return this.tanit(olay);
    const e = this.esyalar.find((x) => x.id === id), a = this.avatar, sira = this.sira = (this.sira ?? 0) + 1, sürer = () => sira === this.sira;
    if (!e) return false;
    this.gidilen = e;
    if (!genis.matches) this.kaydir = kis(e.dokun.x * 0.9, -2, 2);   // telefonda oda onunla birlikte kayar
    if (!a) return true;
    this.birak();
    a.sus();
    this.sihir.dagit();
    for (const o of this.esyalar) o.hedef = 0;
    a.ruh = 'mutlu';
    let ucus = null;
    if (!sakin) {
      if (!await this.yuru(e.dur, e.yuz) || !sürer()) return false;
      const h = this.hareket = HAREKET[e.tur](e, this);
      await a.yap(h, () => {
        if (!sürer()) return;
        this.tiklandi(e);
        olay.basildi?.();
        ucus = this.sihir.ucur(e, () => this.popupYeri(), (n, kac, g) => olay.vardi?.(n, kac, g && this.ekranBoyu(g)));
        this.anlatan = e;
      });
      if (!sürer()) return false;
      this.birak();
    } else { this.tiklandi(e); this.anlatan = e; }
    if (!await a.git(e.konus, e.kamera || this.onYuz(e.konus)) || !sürer()) return false;
    await ucus;
    if (!sürer()) return false;
    a.ruh = 'sakin';
    return true;
  }

  /** Yarıda kalan işi bırakır. */
  birak() { if (!this.hareket) return; this.hareket.birak(); this.hareket = null; if (this.avatar.tek?.h) this.avatar.tek.bitir(); }

  /** Karaktere basıldı: olduğu yerde el sallar, çevresinden taç yapraklar savrulur ve kendini anlatır. */
  async tanit(olay = {}) {
    const e = this.ben, a = this.avatar, sira = this.sira = (this.sira ?? 0) + 1, sürer = () => sira === this.sira;
    this.birak();
    a.sus();
    this.sihir.dagit();
    for (const o of this.esyalar) o.hedef = 0;
    a.ruh = 'mutlu';
    this.gidilen = null;
    if (a.yer.distanceTo(EV) > 0.5 && !await this.yuru(EV, 0)) return false;
    this.anlatan = e;
    e.dokun.copy(a.yer).setY(0.62);
    this.tiklandi(e);
    if (!sakin) olay.basildi?.();
    a.git(a.yer.clone(), 0);
    a.oynat('Wave');
    if (!sakin) await this.sihir.ucur(e, () => this.popupYeri(), (n, kac) => olay.vardi?.(n, kac));
    if (!sürer()) return false;
    a.ruh = 'sakin';
    return true;
  }

  x(id) { return this.esyalar.find((e) => e.id === id)?.dur.x ?? this.avatar.yer.x; }

  async evine() {
    const sira = this.sira = (this.sira ?? 0) + 1;
    this.gidilen = this.anlatan = null;
    this.birak();
    this.sihir?.dagit();
    for (const o of this.esyalar) o.hedef = 0;
    if (this.avatar && await this.yuru(EV, this.onYuz(EV)) && sira === this.sira) this.avatar.ruh = 'sakin';
  }

  topla(id) { const e = this.esyalar.find((x) => x.id === id) ?? this.ben; e.zipla = 0; this.sihir.sac(e.dokun, 30, 0.6, 0.11); }

  /** Ekrandaki noktalardan (piksel) pırıltı saçar. */
  piril(noktalar) { for (const h of noktalar) { const eski = this.hedef; this.hedef = h; this.sihir.sac(this.popupYeri(), 5, 0.45, 0.12); this.hedef = eski; } }

  /** Parçanın ekrandaki yarı genişliği (piksel). */
  ekranBoyu(g) {
    const r = new THREE.Box3().setFromObject(g).getSize(new THREE.Vector3()).x / 2, uzak = g.position.distanceTo(this.kamera.position);
    return (r / uzak / Math.tan((this.kamera.fov * Math.PI) / 360)) * this.yer.clientHeight / 2;
  }

  /** Pop-up'ın doğacağı ekran noktası (this.hedef), karakterin biraz önünde bir dünya noktası olarak. */
  popupYeri() {
    const c = this.kamera, b = this.yer.getBoundingClientRect(), h = this.hedef ?? { x: b.left + b.width * 0.7, y: b.top + b.height / 2 };
    const v = new THREE.Vector3(((h.x - b.left) / b.width) * 2 - 1, 1 - ((h.y - b.top) / b.height) * 2, 0.5).unproject(c).sub(c.position).normalize();
    return v.multiplyScalar(c.position.distanceTo(this.avatar.yer) * 0.86).add(c.position);
  }

  /** Eşyanın ekrandaki yeri (piksel); pop-up kapanırken oraya döner. */
  ekranda(id) {
    const e = this.esyalar.find((x) => x.id === id) ?? this.ben, v = e.dokun.clone().project(this.kamera), b = this.yer.getBoundingClientRect();
    return { x: b.left + ((v.x + 1) / 2) * b.width, y: b.top + ((1 - v.y) / 2) * b.height };
  }

  onYuz(p) { return Math.atan2(kis(this.kaydir - p.x, -1, 1) * 0.35, 5); }

  /** Tıklama efekti: parmak ucunda halkalar ve parıltılar, eşya da zıplar. */
  tiklandi(e) {
    e.zipla = 0;
    e.hedef = 1;
    e.saat = 0;
    this.sihir.sac(e.dokun, 40, 0.75, 0.12);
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
      if (!genis.matches) return { x: a.x, y: 1.17, z: a.z, h: 2.45, aci: this.anlatan?.kamera ?? 0 };
      const alcak = this.yer.clientHeight < 541, h = alcak ? 2.05 : 1.75, aci = this.anlatan?.kamera ?? 0, yan = h * oran * 0.24;
      return { x: a.x + yan * Math.cos(aci), y: alcak ? 0.95 : 0.80, z: a.z - yan * Math.sin(aci), h, aci };
    }
    if (this.hareket && this.gidilen) {                     // iş yaparken yaklaşır, eller görünsün diye yandan bakar
      const g = this.gidilen.dokun;
      return { x: (g.x + a.x) / 2, y: 0.84, z: (g.z + a.z) / 2, h: Math.max(genis.matches ? 1.75 : 1.6, 1.15 / oran), aci: this.hareket.aci ?? 0 };
    }
    if (this.anlatan && genis.matches) return { x: a.x * 0.55 + 0.35, y: 1.02, z: 0, h: Math.max(2.45, 4.4 / oran) };   // parçalar uçarken kamera yaklaşır
    if (!genis.matches) return { x: kis(this.kaydir, -2, 2), y: 1.21, z: 0, h: Math.max(2.5, 2.0 / oran) };
    return { x: 0, y: 1.17, z: 0, h: Math.max(3.1, 5.85 / oran) };
  }

  ac(acik) { this.acik = acik; this.uzerinde(null); if (acik) return; this.kaydir = genis.matches ? 0 : EV.x; }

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

    if (!this.oda) return this.cizer.render(this.sahne, kamera);
    this.odaKare(dt);
    for (const e of this.esyalar) {
      e.kalk = yaklas(e.kalk, (e === this.secili && !this.acik) || e === this.anlatan ? 1 : 0, 9, dt);
      e.zipla += dt;
      const z = e.zipla < 0.9 ? Math.sin(e.zipla * 17) * Math.exp(-e.zipla * 5.5) : 0, o = e.oynar;
      if (o && !sakin) { o.position.y = (e.taban ??= o.position.y) + 0.022 * e.kalk + 0.05 * Math.max(0, z); o.scale.set(1 + 0.05 * e.kalk - 0.16 * z, 1 + 0.05 * e.kalk + 0.2 * z, 1 + 0.05 * e.kalk - 0.16 * z); }
      // açılma: yaylı hareket, hafifçe aşar
      e.hiz = (e.hiz ?? 0) + ((e.hedef - e.acik) * 70 - (e.hiz ?? 0) * 11) * dt;
      if (e.el != null) { e.hiz = 0; e.acik = e.el; } else e.acik = sakin ? e.hedef : e.acik + e.hiz * dt;   // el: karakter kendi eliyle açıyor
      e.saat += dt;
      ACILIS[e.tur](e, e.acik, e.saat, sakin ? 0 : dt);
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
    this.gunes.target.position.copy(a.yer).setY(0.5);
    this.gunes.position.set(a.yer.x - 1.3, 4.2, a.yer.z + 3);
    this.sihir.kare(dt, kamera, this.yer.clientHeight);
    this.cizer.render(this.sahne, kamera);
    this.etiketle();
  }

  /** Kapı, lambalar, saat ve taş kemer. */
  odaKare(dt) {
    const { d, bilgi } = this.oda, k = this.kapi, { kamera } = this;
    this.saat = (this.saat ?? 0) + dt;
    if (this.avatar?.yer.z > -1.05) k.hedef = 0;                  // yarıda bir eşyaya basılsa da kapı arkasından kapanır
    k.acik = yaklas(k.acik, k.hedef, k.hedef ? 5 : 3, dt);
    d.kapi_sol.rotation.y = -1.75 * k.acik;
    d.kapi_sag.rotation.y = 1.75 * k.acik;
    for (let i = 0; d[`lamba${i}`]; i++) d[`lamba${i}`].rotation.z = d[`ampul${i}`].rotation.z = sakin ? 0 : 0.022 * Math.sin(this.saat * 0.9 + i * 1.7);
    const an = new Date();
    d.yelkovan.rotation.z = -(an.getMinutes() / 60) * Math.PI * 2;
    d.akrep.rotation.z = -((an.getHours() % 12) / 12 + an.getMinutes() / 720) * Math.PI * 2;
    // kemer ekranın kenarını sarar; yakına gelince açılıp çekilir
    const kemer = d.kemer, acilan = this.kemerAc = yaklas(this.kemerAc ?? 0, this.acik || this.anlatan || this.hareket ? 1 : 0, this.anlatan || this.hareket ? 6 : 3.4, dt), on = kamera.position.z - kemer.position.z, T = Math.tan((kamera.fov * Math.PI) / 360);
    kemer.visible = genis.matches && acilan < 0.9;
    kemer.scale.set((on * T * kamera.aspect * 1.0 / bilgi.kemer) * (1 + acilan), ((kamera.position.y + on * Math.tan(Math.atan(T) - Math.atan(0.115))) * 0.985 / 2.36) * (1 + 0.6 * acilan), 1);
  }

  etiketle() {
    const w = this.yer.clientWidth, h = this.yer.clientHeight, v = this.v ??= new THREE.Vector3();
    if (!this.acik && this.ben) for (const e of [...this.esyalar, this.ben]) {
      if (e === this.ben) v.copy(this.avatar.yer).add(this.yanda ??= new THREE.Vector3(0, 1.34, 0.05)); else v.copy(e.etiket);
      v.y += 0.03 * e.kalk;
      v.project(this.kamera);
      const yari = genis.matches ? (e.en ??= e.dugme.offsetWidth / 2) + 8 : 0;
      e.dugme.style.setProperty('--x', `${kis(((v.x + 1) / 2) * w, yari, w - yari).toFixed(1)}px`);
      e.dugme.style.setProperty('--y', `${(((1 - v.y) / 2) * h).toFixed(1)}px`);
    }
    const b = this.balon;
    this.ben?.dugme.classList.toggle('sakli', !!b && !b.hidden);
    if (b && this.avatar && !b.hidden) {
      v.copy(this.avatar.yer).setY(1.3).project(this.kamera);
      const en = b.offsetWidth / 2 + 14, x = kis(((v.x + 1) / 2) * w, en, w - en), y = Math.max(((1 - v.y) / 2) * h, b.offsetHeight + (genis.matches ? 84 : 70));
      b.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%)`;
    }
  }
}
