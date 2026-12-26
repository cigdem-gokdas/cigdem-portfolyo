// Karakter: hareketler, yürüme, bakış, yüz ve dudaklar. Dosyayı tools/avatar yapar.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { DudakIzi, dinle, hizala, kelimeler, yerlestir } from './dudak.js';

const HIZ = 0.59;                                            // m/s: Walk klibinin kendi hızı (tools/avatar/motions.py, STEP)
const KOSAR = 2.05;                                          // klip bu kadar hızlı oynar
const DEG = Math.PI / 180;
const kis = (x, a, b) => Math.min(b, Math.max(a, x));
const yumusa = (x) => { x = kis(x, 0, 1); return x * x * (3 - 2 * x); };
const fark = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const yaklas = (a, b, hiz, dt) => a + (b - a) * (1 - Math.exp(-hiz * dt));
const RUH = {
  sakin: { mouthSmile: 0.28, eyeSquint: 0.05 },
  mutlu: { mouthSmile: 0.85, eyeSquint: 0.3, browInnerUp: 0.2 },
  meraki: { mouthSmile: 0.25, browInnerUp: 0.5, browOuterUp: 0.4 },
};

/** Kalkan kolun geniş ağzında, içinden geçen saç çizilmez, gövdenin kumaşı da astar renginde görünür.
 *  is: bilek çevresindeki her nokta için GLSL; t kol boyunca, u kolun ortasından uzaklık (m). */
function koldaGizle(m, u, is) {
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vYer;').replace('#include <project_vertex>', '#include <project_vertex>\nvYer = (modelMatrix * vec4(transformed, 1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vYer; uniform vec3 bilek[2]; uniform vec3 kolYonu[2];')
      .replace('#include <color_fragment>', `#include <color_fragment>\nfor (int i = 0; i < 2; i++) { vec3 p = vYer - bilek[i]; float t = dot(p, kolYonu[i]), u = length(p - t * kolYonu[i]); ${is} }`);
  };
  m.customProgramCacheKey = () => is;
}

export class Avatar {
  static async yukle(url, ilerle) {
    const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(url, ilerle);
    return new Avatar(gltf);
  }

  constructor(gltf) {
    this.kok = new THREE.Group();
    this.kok.add(gltf.scene);
    this.kemik = {};
    this.yuzler = [];
    const kolda = this.kolda = { bilek: { value: [0, 1].map(() => new THREE.Vector3(0, -9, 0)) }, kolYonu: { value: [0, 1].map(() => new THREE.Vector3(0, 1, 0)) } };
    gltf.scene.traverse((o) => {
      if (o.isBone) this.kemik[o.name] = o;
      if (!o.isMesh) return;
      o.frustumCulled = false;
      o.castShadow = o.receiveShadow = true;
      const ad = o.material.name;
      if (ad.startsWith('Skin')) { o.material.roughness = 0.62; o.material.envMapIntensity = 0.75; }
      if (ad === 'Hair') { o.material.roughness = 0.5; o.material.envMapIntensity = 0.8; koldaGizle(o.material, kolda, 'if (t > -.066 && t < .035 && u < .0585) discard;'); }
      if (ad === 'Wool') koldaGizle(o.material, kolda, 'if (t > -.05 && t < -.004 && u < .048) diffuseColor.rgb = vec3(.503, .631, .823);');
      if (ad === 'Eye') { o.receiveShadow = false; o.material.envMapIntensity = 0.5; }
      if (ad === 'Lash' || ad === 'Eye' || o.name.startsWith('Lid')) o.castShadow = false;
      if (o.morphTargetDictionary) this.yuzler.push(o);
    });
    this.anahtar = [...new Set(this.yuzler.flatMap((m) => Object.keys(m.morphTargetDictionary)))];
    this.karistir = new THREE.AnimationMixer(gltf.scene);
    this.klip = Object.fromEntries(gltf.animations.map((c) => [c.name, this.karistir.clipAction(c)]));
    for (const ad of ['Idle', 'Walk', 'Talk1', 'Talk2']) { const k = this.klip[ad]; k.play(); k.setEffectiveWeight(ad === 'Idle' ? 1 : 0); }
    this.agirlik = { Idle: 1, Walk: 0, Talk1: 0, Talk2: 0 };
    this.tek = null;                                         // üstte bir kez oynayan hareket
    this.tekAgirlik = 0;
    this.yuz = {};
    this.ruh = 'sakin';
    this.hiz = 0;
    this.yon = 0;
    this.saat = 0;
    this.kirp = 1.5;
    this.bas = { x: 0, y: 0 };
    this.goz = { x: 0, y: 0, hx: 0, hy: 0, sonra: 0 };
    this.sakinMi = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.hedefler = [];
    this.v = new THREE.Vector3();
  }

  get yer() { return this.kok.position; }

  /** Bir kez oynat; bitince çözülür. ani: { saniye, is } o anda çağrılır. */
  oynat(ad, ani) {
    const k = this.klip[ad];
    this.tek?.bitir();
    k.reset().setLoop(THREE.LoopOnce, 1).play();
    k.clampWhenFinished = true;
    return new Promise((bitir) => {
      const t = this.tek = { k, ani, sure: k.getClip().duration, bitir: () => { if (this.tek === t) this.tek = null; this.sonTek = k; bitir(); } };
    });
  }

  /** Bir eşyayla iş yapar (hareket.js); is: h.an saniyesinde çağrılır. */
  yap(h, is) {
    const bitti = this.oynat('Tap');
    Object.assign(this.tek, { h, t: 0, an: is });
    this.tek.k.paused = true;
    return bitti;
  }

  /** Yürü; varınca çözülür. yuz: varınca bakılacak yön (radyan). */
  git(hedef, yuz = null) {
    this.varis?.(false);
    if (this.sakinMi) { this.yer.copy(hedef); if (yuz !== null) this.yon = yuz; return Promise.resolve(true); }
    return new Promise((r) => { this.yol = { hedef: hedef.clone(), yuz }; this.varis = (oldu) => { this.varis = null; this.yol = null; r(oldu); }; });
  }

  dur() { this.varis?.(false); this.sus(); }

  // --- konuşma -------------------------------------------------------------------------------------------
  get ses() { return this.sesBaglami ??= new AudioContext(); }

  /** ses: AudioBuffer, okunan: kayıtta söylenen metin; yoksa tarayıcının sesi; sessiz: yalnız dudaklar. */
  soyle(metin, { dil, ses = null, sessiz = false, okunan = metin }) {
    this.sus();
    const liste = kelimeler(ses ? okunan : metin, dil);
    let duyulan = null;
    yerlestir(liste);
    if (ses) { duyulan = dinle(ses.getChannelData(0), ses.sampleRate); hizala(liste, duyulan); }
    const is = this.is = { iz: new DudakIzi(liste, duyulan?.ses), liste, t: 0, calis: false, kay: 0, vurgu: this.vurgular(liste), el: Math.random() < 0.5 ? 'Talk1' : 'Talk2' };
    const bitti = new Promise((r) => { is.bitti = r; });
    if (ses) {
      const c = this.ses, k = is.kaynak = c.createBufferSource();
      c.resume();
      k.buffer = ses;
      k.connect(c.destination);
      k.start();
      const t0 = c.currentTime;
      is.zaman = () => c.currentTime - t0 - (c.outputLatency || 0);
      is.calis = true;
    } else if (sessiz || !('speechSynthesis' in window)) is.calis = true;
    else this.tarayiciSesi(is, metin, dil);
    return bitti;
  }

  sus() {
    const is = this.is;
    if (!is) return;
    this.is = null;
    try { is.kaynak?.stop(); } catch { /* zaten bitmiş */ }
    if (is.soz) speechSynthesis.cancel();
    is.bitti();
  }

  async tarayiciSesi(is, metin, dil) {
    const s = speechSynthesis;
    if (!s.getVoices().length) await new Promise((r) => { s.addEventListener('voiceschanged', r, { once: true }); setTimeout(r, 1200); });
    if (this.is !== is) return;
    const uygun = s.getVoices().filter((v) => v.lang.toLowerCase().startsWith(dil));
    const kadin = /yelda|emel|filiz|seda|samantha|ava|allison|zira|jenny|aria|google (türkçe|us english)/i;
    const ses = uygun.find((v) => kadin.test(v.name)) ?? uygun[0];
    if (!ses) { is.calis = true; return; }
    const u = is.soz = new SpeechSynthesisUtterance(metin);
    Object.assign(u, { lang: ses.lang, voice: ses, pitch: 1.12, rate: 1.02 });
    const basla = () => { if (this.is === is) is.calis = true; };
    u.onstart = u.onerror = basla;
    u.onboundary = (e) => {                                  // ses hangi kelimedeyse dudaklar oraya
      if (this.is !== is || (e.name && e.name !== 'word')) return;
      const w = is.liste.find((x) => x.at + x.text.length > e.charIndex);
      if (w) { is.calis = true; is.kay = w.start - is.t; }
    };
    const t0 = performance.now();
    u.onend = () => {                                        // ses hiç çıkmadan bittiyse dudaklar ve balon yine sürer
      if (this.is !== is) return;
      if (performance.now() - t0 < is.iz.end * 350) is.calis = true; else is.t = Math.max(is.t, is.iz.end);
    };
    setTimeout(basla, 1500);
    s.speak(u);
  }

  vurgular(liste) {
    const out = [];
    let son = -1;
    for (const w of liste) {
      if (w.start - son < 0.8 || w.sekil.length < 3 || Math.random() < 0.3) continue;
      out.push([w.start, (w.end - w.start) * 0.5 + 0.28, 4 + 4 * Math.random(), (Math.random() - 0.5) * 7]);
      son = w.start;
    }
    return out;
  }

  // --- her kare --------------------------------------------------------------------------------------------
  kare(dt, bakilan) {
    this.saat += dt;
    this.yuru(dt);
    this.hareket(dt);
    this.kok.rotation.y = this.yon;
    this.kok.updateMatrixWorld(true);
    this.elUzat(dt);
    ['Left', 'Right'].forEach((s, i) => { const b = this.kolda.bilek.value[i].setFromMatrixPosition(this.kemik[`${s}Hand`].matrixWorld); this.kolda.kolYonu.value[i].setFromMatrixPosition(this.kemik[`${s}ForeArm`].matrixWorld).sub(b).negate().normalize(); });
    this.ifade(dt, bakilan);
  }

  yuru(dt) {
    const y = this.yol;
    let istenen = 0;
    if (y) {
      const d = this.v.subVectors(y.hedef, this.yer).setY(0), uzak = d.length();
      if (uzak > 0.02 && !y.vardi) {
        const a = fark(Math.atan2(d.x, d.z) - this.yon);
        this.yon += a * (1 - Math.exp(-9 * dt));
        istenen = HIZ * KOSAR * Math.max(0, Math.cos(a)) ** 2 * kis(uzak / 0.22, 0.35, 1);
        this.yer.addScaledVector(d.normalize(), Math.min(uzak, this.hiz * dt));
        this.doner = Math.abs(a) > 0.5;
      } else {
        y.vardi = true;
        const a = y.yuz === null ? 0 : fark(y.yuz - this.yon);
        this.yon += Math.sign(a) * Math.min(Math.abs(a), Math.max(0.6, Math.min(5.2, Math.abs(a) * 6)) * dt);
        this.doner = Math.abs(a) > 0.35;
        if (Math.abs(a) < 0.03) this.varis(true);
      }
    } else this.doner = false;
    this.hiz = yaklas(this.hiz, istenen, 9, dt);
  }

  hareket(dt) {
    const w = this.agirlik, yuruyor = kis(Math.max(this.hiz / (HIZ * KOSAR), this.doner ? 0.55 : 0), 0, 1), konusur = this.is?.calis ? 1 : 0;
    w.Walk = yaklas(w.Walk, yuruyor, 12, dt);
    for (const k of ['Talk1', 'Talk2']) w[k] = yaklas(w[k], konusur && this.is.el === k ? 1 : 0, 5, dt);
    const t = this.tek;
    this.tekAgirlik = yaklas(this.tekAgirlik, t ? 1 : 0, 14, dt);
    if (t) {
      if (t.h) {                                             // kol önde bekler, iş bitince iner
        t.t += dt;
        t.k.time = Math.min(t.t, 0.62) + Math.max(0, t.t - t.h.sure + 0.6);
        t.eller = t.h.kare(t.t);
        if (t.an && t.t >= t.h.an) { const is = t.an; t.an = null; is(); }
      }
      if (t.ani && t.k.time >= t.ani.saniye) { t.ani.is(); t.ani = null; }
      if (t.k.time >= t.sure - 0.12) t.bitir();
    }
    const alt = 1 - this.tekAgirlik, konus = (w.Talk1 + w.Talk2) * (1 - w.Walk);
    this.klip.Walk.setEffectiveWeight(alt * w.Walk);
    this.klip.Walk.setEffectiveTimeScale(Math.max(0.9, KOSAR * kis(this.hiz / (HIZ * KOSAR), 0.5, 1)));
    this.klip.Talk1.setEffectiveWeight(alt * (1 - w.Walk) * w.Talk1);
    this.klip.Talk2.setEffectiveWeight(alt * (1 - w.Walk) * w.Talk2);
    this.klip.Idle.setEffectiveWeight(Math.max(0, alt * (1 - w.Walk) - alt * konus) + 1e-4);
    for (const ad of ['Wave', 'Nod', 'Shake', 'Tap', 'Cheer', 'Present']) {
      const k = this.klip[ad], bu = t?.k === k || (!t && this.sonTek === k);
      if (bu) k.setEffectiveWeight(this.tekAgirlik); else if (k.isRunning() || k.getEffectiveWeight() > 0) k.setEffectiveWeight(0);
    }
    this.karistir.update(dt);
  }

  /** İş yaparken gövdeyi eğer, parmak uçlarını hedeflere taşır (her kol için kısa bir CCD). */
  elUzat() {
    const t = this.tek, e = t?.h && t.eller;
    if (!e) return;
    this.cevir(this.kemik.Spine1, t.h.egil * Math.max(e.sag?.g ?? 0, e.sol?.g ?? 0), 0, 0);
    for (const [ad, u] of [['Right', e.sag], ['Left', e.sol]]) {
      if (!u?.g) continue;
      const kol = this.kemik[`${ad}Arm`], on = this.kemik[`${ad}ForeArm`], uc = this.kemik[`${ad}HandIndex2`];
      const parmak = () => uc.localToWorld(new THREE.Vector3(0, 0.021, 0)), hedef = parmak().lerp(u.p, u.g);
      for (let i = 0; i < 7; i++) for (const b of [on, kol]) {
        const o = b.getWorldPosition(new THREE.Vector3()), a = parmak().sub(o).normalize(), c = hedef.clone().sub(o).normalize();
        const q = new THREE.Quaternion().setFromUnitVectors(a, c), ust = b.parent.getWorldQuaternion(new THREE.Quaternion());
        b.quaternion.premultiply(ust.clone().invert().multiply(q).multiply(ust));
        b.updateMatrixWorld(true);
      }
    }
  }

  ifade(dt, bakilan) {
    const ist = { ...RUH[this.ruh] };
    let egik = 0, yan = 0;
    const is = this.is;
    if (is?.calis) {
      if (is.zaman) is.t = is.zaman(); else { const s = kis(is.kay, -0.6 * dt, 2 * dt); is.t += dt + s; is.kay -= s; }
      ist.mouthSmile *= 0.55;
      Object.assign(ist, is.iz.at(is.t + 0.03));                  // yüzün yumuşatması kadar önden
      for (const [b, u, d, y] of is.vurgu) { const x = (is.t - b) / u; if (x > 0 && x < 1) { const k = Math.sin(Math.PI * x) ** 2; egik += d * k; yan += y * k; ist.browInnerUp = (ist.browInnerUp ?? 0) + k * 0.3; } }
      if (is.t > is.iz.end) this.sus();
    }
    // göz kırpma
    if (this.saat > this.kirp) { this.kirpti = this.saat; this.kirp = this.saat + (Math.random() < 0.15 ? 0.35 : 2 + 3 * Math.random()); }
    const k = this.saat - (this.kirpti ?? -9), kapak = k < 0.07 ? yumusa(k / 0.07) : k < 0.11 ? 1 : 1 - yumusa((k - 0.11) / 0.15);
    // bakış
    const { Head: bas, Neck: boyun, LeftEye, RightEye } = this.kemik;
    let hx = 0, hy = 0;
    if (bakilan) {
      const p = this.v.copy(bakilan).sub(bas.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 0.16, 0)));
      hy = fark(Math.atan2(p.x, p.z) - this.yon);
      hx = -Math.atan2(p.y, Math.hypot(p.x, p.z));
      if (Math.abs(hy) > 1.9) hx = hy = 0;
    }
    const b = this.bas;
    b.y = yaklas(b.y, kis(hy * 0.75, -0.75, 0.75), 5, dt);
    b.x = yaklas(b.x, kis(hx * 0.6, -0.3, 0.3), 5, dt);
    for (const [o, p] of [[boyun, 0.35], [bas, 0.65]]) this.cevir(o, (b.x + egik * DEG) * p, (b.y + yan * DEG * 0.4) * p, yan * DEG * 0.35 * p);
    const g = this.goz;
    if (this.saat > g.sonra) { const uzaga = Math.random() < 0.14; g.hy = (Math.random() - 0.5) * (uzaga ? 0.28 : 0.04); g.hx = (Math.random() - 0.5) * (uzaga ? 0.12 : 0.03); g.sonra = this.saat + (uzaga ? 0.6 : 0.9 + 2.2 * Math.random()); }
    g.y = yaklas(g.y, kis(hy - b.y, -0.36, 0.36) + g.hy, 30, dt);
    g.x = yaklas(g.x, kis(hx - b.x, -0.2, 0.2) + g.hx, 30, dt);
    for (const e of [LeftEye, RightEye]) this.cevir(e, g.x, g.y, 0, true);
    for (const ad of this.anahtar) {
      const v = kis(ist[ad] ?? 0, 0, 1), eski = this.yuz[ad] ?? 0;
      this.yuz[ad] = ad.startsWith('eyeBlink') ? kapak * (1 - 0.18 * (this.yuz.eyeSquint ?? 0)) : yaklas(eski, v, ad.startsWith('viseme') ? 38 : 9, dt);
    }
    for (const m of this.yuzler) for (const ad in m.morphTargetDictionary) m.morphTargetInfluences[m.morphTargetDictionary[ad]] = this.yuz[ad];
  }

  /** Kemiği karakterin eksenlerinde çevirir: x öne eğilme, y sağa sola, z yana yatma. */
  cevir(o, x, y, z, sifirla) {
    if (sifirla) { this.dinlen ??= new Map(); if (!this.dinlen.has(o)) this.dinlen.set(o, o.quaternion.clone()); o.quaternion.copy(this.dinlen.get(o)); }
    const ust = o.parent.getWorldQuaternion(new THREE.Quaternion()), kok = this.kok.getWorldQuaternion(new THREE.Quaternion());
    const q = kok.clone().multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z, 'YXZ'))).multiply(kok.clone().invert());
    o.quaternion.premultiply(ust.clone().invert().multiply(q).multiply(ust));
    o.updateMatrixWorld(true);
  }
}
