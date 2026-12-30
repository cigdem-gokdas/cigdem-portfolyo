"""Karakterin bütün cümlelerini voice2avatar ile seslendirir -> assets/voice/<dil>/<id>.mp3 ve content/voice.json

Apple işlemcili Mac'te: tools/voice/ses.sh (kurulumu da orada).
voice2avatar klasöründen, NVIDIA ekran kartlı bilgisayarda (ffmpeg gerekir):
    uv run python <portfolyo>/tools/voice/speak.py                    # hazır kadın sesi
    uv run python <portfolyo>/tools/voice/speak.py --voice benim-sesim # `voice2avatar clone` ile eklenen ses
Yalnız eksik ya da metni değişmiş cümleler üretilir; --all hepsini yeniler, --list yalnız listeler.
Beğenmediğin tek cümle için: --only tr/yetenekler --seed 8

Aksan: Türkçe cümle kaydın devamı gibi okunur, içindeki İngilizce adlar okunus.json'daki gibi söylenir.
İngilizce cümle Türkçe kayıttan yalnız ses rengini alır; yoksa Türkçe aksanı da taşır.
--voice-en ile İngilizce bir kayıt verilirse İngilizce cümleler onun devamı gibi okunur.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
OKUNUS = json.loads((KOK / "content/okunus.json").read_text("utf-8"))
INGILIZCE = "(native American English accent, natural and friendly)"


def okunan(soz, dil):
    """Ekrandaki yazı aynı kalır; modele kelimelerin okunuşu verilir."""
    for yazi, ses in sorted(OKUNUS[dil].items(), key=lambda x: -len(x[0])):
        soz = re.sub(rf"(?<!\w){re.escape(yazi)}(?!\d)", ses, soz)
    return soz


def konustur(motor, kayit, metin, dil, seed=7, ingilizce_kayit=None):
    from voice2avatar.engines import Reference
    from voice2avatar.text import split

    if dil == "tr" or ingilizce_kayit:
        yield from motor.stream(metin, ingilizce_kayit if dil == "en" else kayit, seed=seed)
        return
    for i, parca in enumerate(split(metin, 150)):                # yönerge her parçanın başında durmalı
        if i:
            yield bytes(2 * int(0.18 * motor.sample_rate))
        yield from motor.stream(INGILIZCE + parca, Reference(kayit.audio), seed=seed)


def cumleler(site):
    yield from site["say"].items()
    for b in site["sections"]:
        yield b["id"], b["say"]
        for o in b.get("items", []):
            if "say" in o:
                yield f"{b['id']}-{o['id']}", o["say"]


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--voice", default="female")
    p.add_argument("--voice-en", help="İngilizce kaydından eklenen ses")
    p.add_argument("--lang", choices=["tr", "en"], action="append")
    p.add_argument("--all", action="store_true")
    p.add_argument("--only", action="append", help="örnek: tr/yetenekler")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    klasor, kayit = KOK / "assets/voice", KOK / "content/voice.json"
    iz_yolu = klasor / "izler.json"
    izler = json.loads(iz_yolu.read_text("utf-8")) if iz_yolu.exists() else {}
    isler, butun = [], {"tr": [], "en": []}
    for ad, soz in cumleler(json.loads((KOK / "content/site.json").read_text("utf-8"))):
        for dil in ("tr", "en"):
            butun[dil].append(ad)
            metin = okunan(soz[dil], dil)
            iz = hashlib.sha256((f"{a.voice_en}|{metin}" if dil == "en" and a.voice_en else f"{a.voice}|{INGILIZCE if dil == 'en' else ''}{metin}").encode()).hexdigest()[:16]
            eski = izler.get(f"{dil}/{ad}") == iz and (klasor / dil / f"{ad}.mp3").exists()
            if dil in (a.lang or ("tr", "en")) and (f"{dil}/{ad}" in a.only if a.only else a.all or not eski):
                isler.append((dil, ad, metin, iz))
    print(f"{len(isler)} cümle seslendirilecek")
    if a.list:
        print("\n".join(f"{d}/{n}: {s}" for d, n, s, _ in isler))
        return
    if isler:
        from voice2avatar.audio import save_wav
        from voice2avatar.voices import VoiceStore

        if sys.platform == "darwin":
            from mac import MacMotor as load_engine
        else:
            from voice2avatar.cli import load_engine

        depo, motor = VoiceStore(), load_engine()
        ses, ses_en = depo.reference(a.voice), depo.reference(a.voice_en) if a.voice_en else None
        with tempfile.TemporaryDirectory() as t:
            wav = Path(t) / "soz.wav"
            for i, (dil, ad, soz, iz) in enumerate(isler, 1):
                sn = save_wav(wav, konustur(motor, ses, soz, dil, a.seed, ses_en), motor.sample_rate)
                hedef = klasor / dil / f"{ad}.mp3"
                hedef.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-af", "loudnorm=I=-17:TP=-1.5", "-ar", "44100", "-b:a", "80k", str(hedef)], check=True)
                izler[f"{dil}/{ad}"] = iz
                iz_yolu.write_text(json.dumps(izler, indent=1, sort_keys=True) + "\n", "utf-8")
                print(f"{i}/{len(isler)}  {dil}/{ad}  {sn:.1f} sn", flush=True)
    var = {d: [n for n in l if (klasor / d / f"{n}.mp3").exists()] for d, l in butun.items()}
    kayit.write_text(json.dumps(var, ensure_ascii=False) + "\n", "utf-8")


if __name__ == "__main__":
    main()
