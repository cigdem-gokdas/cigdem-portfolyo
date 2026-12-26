// Avatarın konuşması: assets/voice/<id>.mp3 varsa o ses, yoksa altyazı ve sessiz dudaklar.
const KARAKTER = 65, EN_AZ = 1800;                           // ms: seslendirilmeyen satırın ekranda kalma süresi

export function voice(altyazi, dugme) {
  let acik = true, sira = 0;
  const yaz = () => { dugme.textContent = acik ? 'Ses açık' : 'Ses kapalı'; };
  yaz();
  dugme.addEventListener('click', () => { acik = !acik; yaz(); if (!acik) v.speaker?.hush(); });

  const v = {
    speaker: null,                                           // photo2avatar Player
    hush() { sira++; altyazi.textContent = ''; v.speaker?.hush(); },
    async say(satir) {
      v.hush();
      if (!satir) return;
      const benim = ++sira;
      altyazi.textContent = satir.text;
      let audio = null;
      // tarayıcılar ilk tıklamadan önce ses çalmaz
      if (acik && satir.voice && v.speaker && navigator.userActivation?.hasBeenActive) {
        audio = await fetch(`./assets/voice/${satir.id}.mp3`).then((r) => r.arrayBuffer()).then((b) => v.speaker.audio.decodeAudioData(b)).catch(() => null);
        if (benim !== sira) return;
      }
      const bitti = v.speaker?.say(satir.text, { lang: 'tr', audio, mute: !audio });
      const sure = new Promise((r) => { setTimeout(r, Math.max(EN_AZ, satir.text.length * KARAKTER)); });
      await (audio ? bitti : sure);
      if (benim === sira) altyazi.textContent = '';
    },
  };
  return v;
}
