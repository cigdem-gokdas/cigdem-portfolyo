// 3B sahne: masanın arkasında avatar, sağında eşyaların durduğu raflar. Çizimi photo2avatar'ın oynatıcısı yapar.
import * as THREE from 'three';
import { Player } from './vendor/photo2avatar/player.js';
import { ESYA, RENK, kutu, mat, parca } from './objects.js';

const RAF_X = 0.9, RAF_Y = [1.52, 1.15], ARA = 0.35;         // rafların ortası, yükseklikleri, eşyaların arası (m)
const MASA_Y = 1.05;
const YAKIN = 6;                                              // hareketlerin yumuşaklığı (1/s)
const sakin = matchMedia('(prefers-reduced-motion: reduce)').matches;
const genis = matchMedia('(min-width: 860px)');

export class Stage {
  /** bolumler: [{ id, type, dugme }]; sec(id): bir eşyaya basılınca */
  constructor(yer, bolumler, sec) {
    this.yer = yer;
    this.player = new Player(yer, { controls: false, background: '#fbe6ec', pixelRatio: Math.min(devicePixelRatio, 2), light: { key: 1.5, fill: 0.9, rim: 0.4, room: 0.9, exposure: 1.08 } });
    this.oda(bolumler);
    this.golge();
    this.bak(0);
    const p = this.player, adim = p.tick.bind(p);
    let son = performance.now();
    p.renderer.setAnimationLoop((an) => { const dt = Math.min(0.1, (an - son) / 1000); son = an; this.kare(dt); adim(dt); });
    p.view = (_, sure) => this.bak(sure);                     // pencere boyu değişince de bizim çerçevemiz
    yer.addEventListener('pointermove', (e) => this.uzerinde(this.altinda(e)));
    yer.addEventListener('pointerleave', () => this.uzerinde(null));
    yer.addEventListener('click', (e) => { const o = this.altinda(e); if (o) sec(o.id); });
  }

  oda(bolumler) {
    const s = this.player.scene, oda = this.odasi = new THREE.Group(), ekle = (...a) => oda.add(parca(...a));
    s.add(oda);
    const duvar = new THREE.Mesh(new THREE.PlaneGeometry(14, 8), mat('#fbdbe4', 0.95));
    duvar.position.set(0, 2, -0.5);
    duvar.receiveShadow = true;
    s.add(duvar);
    s.add(this.masa = new THREE.Group().add(parca(kutu(1.02, 0.045, 0.5, 0.02), RENK.krem, 0, MASA_Y, 0.42), parca(kutu(0.96, 1, 0.42, 0.02), '#f6bccb', 0, MASA_Y - 0.52, 0.4)));
    const ust = Math.ceil(bolumler.length / 2);
    RAF_Y.forEach((y) => ekle(kutu(ust * ARA + 0.08, 0.035, 0.3, 0.015), RENK.krem, RAF_X, y - 0.0175, -0.33));
    this.esyalar = bolumler.map(({ id, type, dugme }, i) => {
      const raf = i < ust ? 0 : 1, sira = raf ? i - ust : i, kac = raf ? bolumler.length - ust : ust;
      const o = ESYA[type]();
      o.position.set(RAF_X + (sira - (kac - 1) / 2) * ARA, RAF_Y[raf], -0.29);
      oda.add(o);
      dugme.addEventListener('pointerenter', () => this.uzerinde(e));
      dugme.addEventListener('pointerleave', () => this.uzerinde(null));
      dugme.addEventListener('focus', () => this.uzerinde(e));
      dugme.addEventListener('blur', () => this.uzerinde(null));
      const e = { id, o, dugme, y: RAF_Y[raf], x: o.position.x, kalk: 0 };
      return e;
    });
  }

  golge() {
    const p = this.player, isik = p.scene.children.find((c) => c.isDirectionalLight);
    p.renderer.shadowMap.enabled = true;
    p.renderer.shadowMap.type = THREE.PCFShadowMap;
    isik.position.set(1.7, 2.7, 3.8);
    isik.target.position.set(0.5, 1.3, 0);
    p.scene.add(isik.target);
    isik.castShadow = true;
    isik.shadow.mapSize.set(2048, 2048);
    isik.shadow.radius = 5;
    isik.shadow.normalBias = 0.01;
    Object.assign(isik.shadow.camera, { left: -1.8, right: 1.8, top: 1.2, bottom: -1.2, near: 1, far: 8 });
  }

  async yukle(url) {
    await this.player.load(url);
    const { avatar } = this.player;
    avatar.traverse((m) => { if (m.isMesh) m.castShadow = m.receiveShadow = true; });
    this.masa.position.x = this.player.size.eyes.x;
    this.bak(0);
  }

  /** Kamera: rafların tamamı, bir bölüm açıkken yalnızca avatar. */
  bak(sure = 0.9) {
    const p = this.player, oran = p.camera.aspect, tan = Math.tan((p.camera.fov * Math.PI) / 360);
    const goz = p.size?.eyes ?? new THREE.Vector3(0, 1.45, 0);
    let x, y, h;
    if (!genis.matches) [x, y, h] = [goz.x, goz.y - 0.1, 0.72];
    else if (this.acik) { h = 0.95; x = goz.x + h * oran * 0.23; y = goz.y - 0.09; }
    else { h = Math.max(1.08, 2.24 / oran); x = 0.56; y = 1.36; }
    const uzak = h / 2 / tan, hedef = new THREE.Vector3(x, y, 0);
    p.move = { t: 0, seconds: sakin ? 0 : sure, target: hedef, position: new THREE.Vector3(x, y + 0.06, uzak), target0: (p.aim ?? hedef).clone(), position0: p.camera.position.clone() };
    if (!p.move.seconds) p.moveCamera(0);
  }

  ac(acik) {
    this.acik = acik;
    this.uzerinde(null);
    this.bak();
  }

  altinda(e) {
    if (this.acik || !genis.matches) return null;
    const b = this.yer.getBoundingClientRect(), isin = this.isin ??= new THREE.Raycaster();
    isin.setFromCamera(new THREE.Vector2(((e.clientX - b.left) / b.width) * 2 - 1, 1 - ((e.clientY - b.top) / b.height) * 2), this.player.camera);
    return this.esyalar.find((o) => isin.intersectObject(o.o, true).length) ?? null;
  }

  uzerinde(e) {
    if (this.secili === e) return;
    this.secili?.dugme.classList.remove('uzerinde');
    e?.dugme.classList.add('uzerinde');
    this.yer.classList.toggle('uzerinde', !!e);
    this.secili = e;
  }

  kare(dt) {
    const k = sakin ? 1 : 1 - Math.exp(-dt * YAKIN), v = this.nokta ??= new THREE.Vector3(), { camera } = this.player;
    const w = this.yer.clientWidth, h = this.yer.clientHeight;
    this.kenar = (this.kenar ?? 0) + ((this.acik ? 2.4 : 0) - (this.kenar ?? 0)) * k;     // bölüm açılınca raflar yana çekilir
    this.odasi.position.x = this.kenar;
    this.odasi.visible = genis.matches && this.kenar < 2.3;
    for (const e of this.esyalar) {
      e.kalk += ((e === this.secili && !this.acik ? 1 : 0) - e.kalk) * k;
      e.o.position.y = e.y + 0.035 * e.kalk;
      e.o.rotation.y = -0.18 + (sakin ? 0 : 0.5 * e.kalk);
      if (!genis.matches) continue;
      v.set(e.x, e.y - 0.055, -0.17).project(camera);
      e.dugme.style.transform = `translate(${((v.x + 1) / 2) * w}px, ${((1 - v.y) / 2) * h}px) translate(-50%, -50%)`;
    }
  }
}
