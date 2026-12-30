// Karakterin sesi. Sıra: voice2avatar kaydı (assets/voice/<dil>/<id>.mp3), yoksa tarayıcının sesi, o da yoksa sessiz dudaklar.
import { okunan } from './dudak.js';

const KARAKTER = 62, EN_AZ = 1800;                           // ms: ses yokken bir cümlenin süresi

/** okur: ekranda görünmeyen, ekran okuyucuya cümleyi veren satır. */
export function sesli(okur, kayitlar, okunus = {}) {
  let sira = 0, dokunuldu = false;
  const depo = new Map();
  const v = {
    acik: localStorage.getItem('ses') !== 'kapali',
    avatar: null,
    /** Tarayıcı ses çalmaya izin veriyor mu? Çoğu, sayfaya bir kez dokunulmadan vermez. */
    izinli: () => dokunuldu || !!navigator.userActivation?.hasBeenActive || v.avatar?.ses.state === 'running',
    ac(acik) { v.acik = acik; localStorage.setItem('ses', acik ? 'acik' : 'kapali'); if (!acik) v.sus(); },
    sus() { sira++; okur.textContent = ''; v.avatar?.sus(); },
    /** Tıklama sesi: iki kısa, yumuşak nota. */
    tik() {
      if (!v.acik || !v.avatar || !navigator.userActivation?.hasBeenActive) return;
      const c = v.avatar.ses, t = c.currentTime;
      c.resume();
      [[880, 0], [1320, 0.06]].forEach(([f, d]) => { const o = c.createOscillator(), g = c.createGain(); o.type = 'sine'; o.frequency.value = f; g.gain.setValueAtTime(0, t + d); g.gain.linearRampToValueAtTime(0.09, t + d + 0.008); g.gain.exponentialRampToValueAtTime(0.0001, t + d + 0.2); o.connect(g).connect(c.destination); o.start(t + d); o.stop(t + d + 0.22); });
    },
    async soyle(id, metin, dil) {
      v.sus();
      const benim = ++sira, ad = `${dil}/${id}`, izin = v.acik && v.izinli();
      if (!v.acik) okur.textContent = metin;                 // ses açıkken okuyucuyla üst üste konuşmasın
      let ses = null;
      if (izin && v.avatar && kayitlar[dil]?.includes(id)) {
        if (!depo.has(ad)) depo.set(ad, fetch(`./assets/voice/${ad}.mp3`).then((r) => r.arrayBuffer()).then((b) => v.avatar.ses.decodeAudioData(b)).catch(() => null));
        ses = await depo.get(ad);
        if (benim !== sira) return;
      }
      const sure = new Promise((r) => { setTimeout(r, Math.max(EN_AZ, metin.length * KARAKTER)); });
      if (v.avatar) { const s = v.avatar.soyle(metin, { dil, ses, sessiz: !izin, okunan: okunan(metin, okunus[dil]) }); await (izin ? s : Promise.all([s, sure])); } else await sure;
      if (benim !== sira) return false;
      return true;                                            // sonuna kadar söyledi
    },
  };
  // Telefonlar sesi ancak dokunuşun içinde açtırır; arka plandan dönünce de yeniden ister. 'playback': iPhone'un sessiz tuşu kısmaz.
  for (const ne of ['touchend', 'click', 'keydown']) addEventListener(ne, () => {
    dokunuldu = true;
    const c = v.avatar?.ses;
    if (!c || !v.acik) return;
    if (navigator.audioSession) navigator.audioSession.type = 'playback';
    if (c.state === 'running') return;
    c.resume();
    const k = c.createBufferSource();
    k.buffer = c.createBuffer(1, 1, 22050);
    k.connect(c.destination);
    k.start();
  }, true);
  return v;
}
