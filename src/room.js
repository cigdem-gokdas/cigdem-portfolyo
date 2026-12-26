// Oda: Blender'da modellenip ışığı pişirilmiş sahne (tools/room). Burada malzemeler, ekrandaki yazılar ve bölümlerin eşyaları bağlanır.
import * as THREE from 'three';

const { PI } = Math;
export const RENK = { gul: '#d9708f', pembe: '#f3a6bb', tereyag: '#f9da8f', nane: '#a9dcc6', gok: '#a9d2f1', krem: '#fff6ef', cigdem: '#9b7fe0' };

// Her eşya: elin değdiği nokta, etiketin yüksekliği, tıklama kutusunun yarı ölçüleri (eşyanın kendi eksenlerinde)
const ESYA = {
  desk: { dokun: [0, 0.76, 0.01], etiket: 1.24, kutu: [0.56, 0.5, 0.26] },
  books: { dokun: [0, 0.74, 0.14], etiket: 1.62, kutu: [0.44, 0.76, 0.2] },
  trophy: { dokun: [0, 0.75, 0.14], etiket: 1.0, kutu: [0.4, 0.44, 0.2] },
  globe: { dokun: [0, 0.75, 0.2], etiket: 1.03, kutu: [0.25, 0.5, 0.25] },
  blocks: { dokun: [0, 0.72, 0.1], etiket: 1.06, kutu: [0.3, 0.48, 0.3] },
  briefcase: { dokun: [0, 0.68, 0.07], etiket: 0.97, kutu: [0.4, 0.42, 0.2] },
  mailbox: { dokun: [0, 0.7, 0.17], etiket: 1.0, kutu: [0.17, 0.46, 0.22] },
};

function resim(w, h, ciz) {
  const c = Object.assign(document.createElement('canvas'), { width: w, height: h });
  ciz(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}
const DUVAR = '#f8bcbb';
const pano = (w, h, doku) => new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: doku, transparent: true, toneMapped: false }));

const EKRAN = (g, w, h) => {
  g.fillStyle = '#4b3a48'; g.fillRect(0, 0, w, h);
  const renk = ['#f3a6bb', '#a9dcc6', '#f9da8f', '#a9d2f1', '#fff6ef'];
  let i = 0;
  for (let y = 40; y < h - 26; y += 30) { let x = 36 + [0, 34, 34, 68, 68, 34, 0, 34, 0][i % 9]; for (let k = 0; k < 2 + (i * 7) % 3; k++) { const b = 46 + ((i * 37 + k * 53) % 90); g.fillStyle = renk[(i + k * 2) % 5]; g.beginPath(); g.roundRect(x, y, b, 13, 6); g.fill(); x += b + 14; } i++; }
};
/** Kara tahta: adı, ne yaptığı ve altında formüller; hepsi aynı tebeşirle. */
const TAHTA = (c, ad, satirlar) => {
  const yaz = (y, boy, x, stil = '600') => { c.font = `${stil} ${boy}px Georgia, serif`; const w = c.measureText(x).width; if (w > 500) c.font = `${stil} ${(boy * 500) / w}px Georgia, serif`; c.fillText(x, 354, y); };                       // solunu pencere pervazı örter
  c.clearRect(0, 0, 640, 420);
  c.strokeStyle = c.fillStyle = '#fffaf2'; c.lineCap = 'round'; c.lineJoin = 'round';
  c.textAlign = 'center';
  yaz(92, 78, ad);
  satirlar.forEach((x, i) => yaz(150 + i * 50, 40, x, 'italic 600'));
  c.textAlign = 'left'; c.lineWidth = 3.5;
  c.font = 'italic 600 44px Georgia, serif'; c.fillText('e', 104, 330); c.font = 'italic 600 26px Georgia, serif'; c.fillText('iπ', 127, 309); c.font = '600 40px Georgia, serif'; c.fillText('+ 1 = 0', 160, 330);
  c.beginPath(); c.moveTo(330, 316); c.lineTo(484, 316); c.moveTo(338, 372); c.lineTo(338, 260); c.stroke();
  c.strokeStyle = '#ffe3a6'; c.lineWidth = 5; c.beginPath(); for (let x = 0; x <= 136; x += 2) c.lineTo(338 + x, 316 - 38 * Math.sin((x / 136) * 4 * PI)); c.stroke();
  c.strokeStyle = '#ffd0db'; c.beginPath(); c.moveTo(518, 372); c.lineTo(602, 372); c.lineTo(602, 262); c.closePath(); c.stroke();
  c.font = 'italic 600 28px Georgia, serif'; c.fillText('a² + b² = c²', 112, 378);
};

// eşyanın önü kapalıysa karakterin duracağı yer
// Eşyanın yanında durur: yarı profilden elleri ve yaptığı iş görünür.
const DUR = { desk: [-0.87, 0, -0.8], briefcase: [-2.17, 0, 0.125], trophy: [0.73, 0, -0.88], blocks: [1.9, 0, -0.88], books: [-2.27, 0, -0.9], globe: [-1.64, 0, -0.66] };
const KONUS = { desk: [-1.0, 0, -0.18], books: [-1.42, 0, -0.18], globe: [-1.86, 0, -0.42], trophy: [1.08, 0, -0.55], blocks: [1.52, 0, 0.2] };

export function odaKur(gltf, isik, bolumler) {
  const g = gltf.scene, bilgi = g.userData, V = THREE.DoubleSide, d = {};
  isik.flipY = false;
  isik.colorSpace = THREE.SRGBColorSpace;
  const boya = (ek) => new THREE.MeshBasicMaterial({ vertexColors: true, side: V, toneMapped: false, ...ek });
  const mat = {
    kabuk: boya({ map: isik, color: new THREE.Color(1.15, 1.15, 1.15) }), pismis: boya(), parlak: boya(), dis: boya(),
    cam: boya({ transparent: true, opacity: 0.26, depthWrite: false }), canli: new THREE.MeshStandardMaterial({ vertexColors: true, side: V, roughness: 0.55 }),
  };
  for (const n of g.children) {
    d[n.name] = n;
    n.userData.p0 = n.position.clone();
    n.userData.q0 = n.quaternion.clone();
    n.traverse((m) => { if (m.isMesh) { m.material = mat[n.userData.tur]; if (n.userData.tur === 'canli') m.geometry.computeVertexNormals(); } });
  }
  for (const y of ['sol', 'sag']) d[`kapi_${y}`].attach(d[`cam_${y}`]);

  // ekranın, kara tahtanın ve küplerin yazıları
  const ekran = pano(0.385, 0.24, resim(512, 320, EKRAN)), egik = new THREE.Group();
  ekran.position.set(0, 0.142, 0.0095);
  egik.rotation.x = -0.2;
  const perde = new THREE.Mesh(new THREE.PlaneGeometry(0.385, 0.24).translate(0, 0.12, 0), new THREE.MeshBasicMaterial({ color: '#4b3a48', toneMapped: false }));
  perde.position.set(0, 0.022, 0.0115);
  perde.visible = false;                                      // yazarken satırları sırayla açar (hareket.js)
  egik.add(ekran, perde);
  d.ekran.add(egik);
  d.ekran.userData.isik = ekran.material;
  d.ekran.userData.perde = perde;
  const tahta = pano(0.88, 0.58, resim(1280, 840, (c) => c.scale(2, 2)));
  const tahtaYaz = (ad, satirlar) => { const t = tahta.material.map; TAHTA(t.image.getContext('2d'), ad, satirlar); t.needsUpdate = true; };
  tahta.position.set(...bilgi.tahta);
  g.add(tahta);
  ['Py', 'TS', 'Go', 'C', '{ }'].forEach((ad, i) => {
    const k = d[`kup${i}`], s = k.userData.boy, t = resim(96, 96, (c) => { c.fillStyle = '#6b4a55'; c.font = '700 52px "Gabarito Variable", sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(ad, 48, 52); });
    for (let a = 0; a < 4; a++) { const p = pano(s * 0.78, s * 0.78, t), y = new THREE.Group(); p.position.z = s / 2 + 0.0025; y.rotation.y = a * PI / 2; y.add(p); k.add(y); }
  });

  // yan duvarlar kameranın arkasına kadar sürer; yakın planda odanın dışı görünmez
  for (const s of [-1, 1]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 3.4), new THREE.MeshBasicMaterial({ color: DUVAR, toneMapped: false }));
    m.position.set(s * 2.996, 1.7, 3.08);
    m.rotation.y = -s * PI / 2;
    g.add(m);
  }

  // kupa havalanınca altında gölge izi kalmasın diye küçük bir örtü
  const ortu = new THREE.Mesh(new THREE.CircleGeometry(0.105, 40), new THREE.MeshBasicMaterial({ color: '#ffe9d9', toneMapped: false }));
  ortu.rotation.x = -PI / 2;
  ortu.position.copy(d.kupa.position).y += 0.002;
  g.add(ortu);

  const kutuMat = new THREE.MeshBasicMaterial(), Y = new THREE.Vector3(0, 1, 0);
  const esyalar = bolumler.filter((b) => ESYA[b.object]).map((b) => {
    const [x, z, aci] = bilgi.yer[b.object], a = aci * PI / 180, o = ESYA[b.object], yon = new THREE.Vector3(Math.sin(a), 0, Math.cos(a));
    const nesne = new THREE.Mesh(new THREE.BoxGeometry(...o.kutu.map((q) => q * 2)), kutuMat);          // yalnız tıklama için, görünmez
    nesne.position.set(x, o.kutu[1], z);
    nesne.rotation.y = a;
    nesne.visible = false;
    g.add(nesne);
    const parca = Object.values(d).filter((n) => n.userData.esya === b.object);
    const oynar = new THREE.Group();
    oynar.position.copy(parca[0].position);
    oynar.rotation.y = a;
    g.add(oynar);
    for (const p of parca) { oynar.attach(p); p.userData.p0.copy(p.position); p.userData.q0.copy(p.quaternion); }
    const dokun = new THREE.Vector3(...o.dokun).applyAxisAngle(Y, a).add(new THREE.Vector3(x, 0, z));
    // arkadan bakınca eli görünsün diye arka duvardakilere biraz soldan yaklaşır
    const gel = yon.clone().applyAxisAngle(Y, aci !== 0 ? 0 : b.object === 'trophy' ? 0.55 : b.object === 'desk' ? -0.12 : -0.62);
    const dur = dokun.clone().addScaledVector(gel, 0.37).addScaledVector(new THREE.Vector3(gel.z, 0, -gel.x), -0.04).setY(0);
    const bak = b.object === 'desk' ? new THREE.Vector3(-0.64, 0, -1.03) : b.object === 'books' ? new THREE.Vector3(-1.98, 0, -1.13) : new THREE.Vector3(x, 0, z);
    if (DUR[b.object]) dur.set(...DUR[b.object]);
    const yuz = DUR[b.object] ? Math.atan2(bak.x - dur.x, bak.z - dur.z) : Math.atan2(-gel.x, -gel.z);
    const konus = KONUS[b.object] ? new THREE.Vector3(...KONUS[b.object]) : aci === 0 ? new THREE.Vector3(x + (x < -1.5 ? 0.62 : -0.5), 0, dur.z + 0.16) : new THREE.Vector3(dur.x - (x > 0 ? 0.22 : 0), 0, dur.z + (x > 0 ? 0.1 : 0.42));
    return { id: b.id, dugme: b.dugme, tur: b.object, nesne, oynar, d, dokun, dur, yuz, konus, kamera: aci === -90 ? -0.42 : 0, etiket: new THREE.Vector3(x, o.etiket, z), kalk: 0, zipla: 9, acik: 0, hedef: 0, saat: 0 };
  });
  return { g, d, esyalar, bilgi, tahtaYaz };
}
