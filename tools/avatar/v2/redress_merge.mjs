// redress.py çıktısını (out/clothes.glb, out/clothes_delete.json) avatar GLB'sine katar:
// eski 'Top' kaldırılır, giysilerin örttüğü Body üçgenleri silinir, giysiler aynı iskelete yeni bir skin ile bağlanır.
// Diğer her şey (yüz, saç, şekil anahtarları, iskelet düğümleri) olduğu gibi kalır; iskelet yeniden yazılmadığı için
// fix_skeleton.py gerekmez.
//
// Kurulum (bir kez): npm i --prefix tools/avatar/out/node @gltf-transform/core@4 @gltf-transform/extensions@4 @gltf-transform/functions@4 meshoptimizer
// Çalıştırma: node tools/avatar/v2/redress_merge.mjs <girdi.glb> <çıktı.glb> [tools/avatar/out/hair.glb]
import { createRequire } from 'module';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(HERE, '..', 'out');
const req = createRequire(path.join(OUT, 'node', 'package.json'));
const imp = (m) => import(req.resolve(m));
const { NodeIO } = await imp('@gltf-transform/core');
const { ALL_EXTENSIONS } = await imp('@gltf-transform/extensions');
const { prune, dedup, dequantize } = await imp('@gltf-transform/functions');
const { MeshoptDecoder, MeshoptEncoder } = await imp('meshoptimizer');

const [inp, outp] = process.argv.slice(2);   // ek argümanlar: başka parça GLB'leri
await MeshoptDecoder.ready; await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });

const doc = await io.read(inp);
const parts = [path.join(OUT, 'clothes.glb'), ...process.argv.slice(4)];
await doc.transform(dequantize());
const root = doc.getRoot();
const byName = new Map(root.listNodes().map((n) => [n.getName(), n]));

const mul = (a, b) => { // 4x4 sütun öncelikli
  const o = new Array(16).fill(0);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k];
  return o;
};
const xf = (m, v) => [0, 1, 2].map((r) => m[r] * v[0] + m[4 + r] * v[1] + m[8 + r] * v[2] + m[12 + r]);
const inv = (m) => { // genel 4x4 ters
  const a = m, o = new Array(16);
  const s0 = a[0] * a[5] - a[4] * a[1], s1 = a[0] * a[6] - a[4] * a[2], s2 = a[0] * a[7] - a[4] * a[3];
  const s3 = a[1] * a[6] - a[5] * a[2], s4 = a[1] * a[7] - a[5] * a[3], s5 = a[2] * a[7] - a[6] * a[3];
  const c5 = a[10] * a[15] - a[14] * a[11], c4 = a[9] * a[15] - a[13] * a[11], c3 = a[9] * a[14] - a[13] * a[10];
  const c2 = a[8] * a[15] - a[12] * a[11], c1 = a[8] * a[14] - a[12] * a[10], c0 = a[8] * a[13] - a[12] * a[9];
  const d = 1 / (s0 * c5 - s1 * c4 + s2 * c3 + s3 * c2 - s4 * c1 + s5 * c0);
  o[0] = (a[5] * c5 - a[6] * c4 + a[7] * c3) * d; o[1] = (-a[1] * c5 + a[2] * c4 - a[3] * c3) * d;
  o[2] = (a[13] * s5 - a[14] * s4 + a[15] * s3) * d; o[3] = (-a[9] * s5 + a[10] * s4 - a[11] * s3) * d;
  o[4] = (-a[4] * c5 + a[6] * c2 - a[7] * c1) * d; o[5] = (a[0] * c5 - a[2] * c2 + a[3] * c1) * d;
  o[6] = (-a[12] * s5 + a[14] * s2 - a[15] * s1) * d; o[7] = (a[8] * s5 - a[10] * s2 + a[11] * s1) * d;
  o[8] = (a[4] * c4 - a[5] * c2 + a[7] * c0) * d; o[9] = (-a[0] * c4 + a[1] * c2 - a[3] * c0) * d;
  o[10] = (a[12] * s4 - a[13] * s2 + a[15] * s0) * d; o[11] = (-a[8] * s4 + a[9] * s2 - a[11] * s0) * d;
  o[12] = (-a[4] * c3 + a[5] * c1 - a[6] * c0) * d; o[13] = (a[0] * c3 - a[1] * c1 + a[2] * c0) * d;
  o[14] = (-a[12] * s3 + a[13] * s1 - a[14] * s0) * d; o[15] = (a[8] * s3 - a[9] * s1 + a[10] * s0) * d;
  return o;
};

// ---- 1) eski üstü kaldır
const top = byName.get('Top');
if (top) {
  const m = top.getMesh();
  for (const p of m.listPrimitives()) p.getMaterial()?.dispose();
  m.dispose(); top.getSkin()?.dispose(); top.dispose();
  console.log('Top kaldırıldı');
}

// ---- 2) Body: örtülen üçgenleri sil (dinlenme pozundaki dünya konumuyla eşle)
const body = byName.get('Body');
const bskin = body.getSkin();
const j0 = bskin.listJoints()[0];
const ibm0 = bskin.getInverseBindMatrices().getElement(0, []);
const toWorld = mul(j0.getWorldMatrix(), ibm0);
const kill = JSON.parse(fs.readFileSync(path.join(OUT, 'clothes_delete.json'))).positions;
const key = (p) => p.map((x) => Math.round(x * 2000)).join(',');   // 0,5 mm ızgara
const ks = new Set(); for (const p of kill) for (const dx of [-1, 0, 1]) ks.add(key(p.map((x, i) => x + (i === 0 ? dx * 0.0002 : 0))));
for (const prim of body.getMesh().listPrimitives()) {
  const pos = prim.getAttribute('POSITION'), idx = prim.getIndices();
  const dead = new Uint8Array(pos.getCount());
  let nd = 0;
  for (let i = 0; i < pos.getCount(); i++) {
    const w = xf(toWorld, pos.getElement(i, []));
    if (ks.has(key(w))) { dead[i] = 1; nd++; }
  }
  const src = idx.getArray(), keep = [];
  for (let t = 0; t < src.length; t += 3) {
    if (dead[src[t]] && dead[src[t + 1]] && dead[src[t + 2]]) continue;
    keep.push(src[t], src[t + 1], src[t + 2]);
  }
  idx.setArray(new (src.constructor)(keep));
  console.log(`Body: ${nd}/${kill.length} köşe eşleşti, üçgen ${src.length / 3} -> ${keep.length / 3}`);
}

// ---- 3) eski saç (yeni saç parçası gelmezse kalır): düzeltilmiş renk dokusu (redress_tex.py) + KHR specular 2.0 -> 1.0 (sitede gümüşi parlıyordu)
const hairMat = byName.get('Hair')?.getMesh()?.listPrimitives()[0]?.getMaterial();
const hairTex = path.join(OUT, 'tex_hair_diffuse.png');
if (hairMat && fs.existsSync(hairTex)) {
  hairMat.getBaseColorTexture().setImage(fs.readFileSync(hairTex)).setMimeType('image/png');
  console.log('saç dokusu değişti:', hairMat.getName());
}
const spec = hairMat?.getExtension('KHR_materials_specular');
if (spec) { spec.setSpecularColorFactor([1, 1, 1]); console.log('saç specular 1.0'); }

// ---- 4) parçaları kopyala (out/clothes.glb + komut satırındaki ek GLB'ler, ör. out/hair.glb); aynı adlı eski düğüm silinir
const buf = root.listBuffers()[0];
const texMap = new Map();
const copyTex = (t) => {
  if (!t) return null;
  if (texMap.has(t)) return texMap.get(t);
  const n = doc.createTexture(t.getName()).setImage(t.getImage()).setMimeType(t.getMimeType());
  texMap.set(t, n); return n;
};
const copyMat = (m) => {
  const n = doc.createMaterial(m.getName())
    .setBaseColorFactor(m.getBaseColorFactor()).setRoughnessFactor(m.getRoughnessFactor()).setMetallicFactor(0)
    .setDoubleSided(m.getDoubleSided()).setBaseColorTexture(copyTex(m.getBaseColorTexture()));
  if (m.getNormalTexture()) n.setNormalTexture(copyTex(m.getNormalTexture())).setNormalScale(m.getNormalScale());
  return n;
};
const copyAcc = (a) => doc.createAccessor().setType(a.getType()).setArray(a.getArray().slice()).setNormalized(a.getNormalized()).setBuffer(buf);
const sceneRoot = root.listScenes()[0];
const parent = body.getParentNode();
for (const partPath of parts) {
const cRoot = (await io.read(partPath)).getRoot();
for (const cn of cRoot.listNodes()) {
  const cm = cn.getMesh(); if (!cm) continue;
  const cskin = cn.getSkin();
  const names = cskin.listJoints().map((j) => j.getName());
  const joints = names.map((n) => { const j = byName.get(n); if (!j) throw new Error('eksik kemik ' + n); return j; });
  const ibm = doc.createAccessor().setType('MAT4').setBuffer(buf)
    .setArray(new Float32Array(joints.flatMap((j) => inv(j.getWorldMatrix()))));
  const skin = doc.createSkin(cn.getName()).setInverseBindMatrices(ibm);
  for (const j of joints) skin.addJoint(j);
  const mesh = doc.createMesh(cn.getName());
  for (const p of cm.listPrimitives()) {
    const np = doc.createPrimitive().setMaterial(copyMat(p.getMaterial())).setIndices(copyAcc(p.getIndices()));
    for (const s of p.listSemantics()) np.setAttribute(s, copyAcc(p.getAttribute(s)));
    mesh.addPrimitive(np);
  }
  // Blender çıktısı: giysi düğümü dünya konumunda; skinned mesh düğüm dönüşümü kullanılmaz, köşeler dünya uzayında
  const wm = cn.getWorldMatrix();
  const pos = mesh.listPrimitives()[0].getAttribute('POSITION');
  if (wm.some((v, i) => Math.abs(v - (i % 5 === 0 ? 1 : 0)) > 1e-6)) {
    for (const p of mesh.listPrimitives()) {
      const a = p.getAttribute('POSITION');
      for (let i = 0; i < a.getCount(); i++) a.setElement(i, xf(wm, a.getElement(i, [])));
    }
    console.log(cn.getName(), 'dünya dönüşümü köşelere uygulandı');
  }
  const old = byName.get(cn.getName());
  if (old && old.getMesh()) {
    const om = old.getMesh(); for (const p of om.listPrimitives()) p.getMaterial()?.dispose();
    om.dispose(); old.getSkin()?.dispose(); old.dispose(); console.log('eski', cn.getName(), 'kaldırıldı');
  }
  const node = doc.createNode(cn.getName()).setMesh(mesh).setSkin(skin);
  (parent ?? sceneRoot).addChild(node);
  console.log('eklendi', cn.getName(), pos.getCount(), 'köşe,', joints.length, 'kemik');
}
}
await doc.transform(prune(), dedup());
await io.write(outp, doc);
console.log('yazıldı', outp);
