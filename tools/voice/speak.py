"""Karakterin bütün cümlelerini voice2avatar ile seslendirir -> assets/voice/<dil>/<id>.mp3 ve content/voice.json

voice2avatar klasöründen, NVIDIA ekran kartlı bilgisayarda (ffmpeg gerekir):
    uv run python <portfolyo>/tools/voice/speak.py                    # hazır kadın sesi
    uv run python <portfolyo>/tools/voice/speak.py --voice benim-sesim # `voice2avatar clone` ile eklenen ses
Yalnız eksik ya da metni değişmiş cümleler üretilir; --all hepsini yeniler, --list yalnız listeler.
"""
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]


def cumleler(site):
    yield from site["say"].items()
    for b in site["sections"]:
        yield b["id"], b["say"]
        for o in b.get("items", []):
            yield f"{b['id']}-{o['id']}", o["say"]


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--voice", default="female")
    p.add_argument("--lang", choices=["tr", "en"], action="append")
    p.add_argument("--all", action="store_true")
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    klasor, kayit = KOK / "assets/voice", KOK / "content/voice.json"
    iz_yolu = klasor / "izler.json"
    izler = json.loads(iz_yolu.read_text("utf-8")) if iz_yolu.exists() else {}
    isler, butun = [], {"tr": [], "en": []}
    for ad, soz in cumleler(json.loads((KOK / "content/site.json").read_text("utf-8"))):
        for dil in ("tr", "en"):
            butun[dil].append(ad)
            iz = hashlib.sha256(f"{a.voice}|{soz[dil]}".encode()).hexdigest()[:16]
            eski = izler.get(f"{dil}/{ad}") == iz and (klasor / dil / f"{ad}.mp3").exists()
            if dil in (a.lang or ("tr", "en")) and (a.all or not eski):
                isler.append((dil, ad, soz[dil], iz))
    print(f"{len(isler)} cümle seslendirilecek")
    if a.list:
        print("\n".join(f"{d}/{n}: {s}" for d, n, s, _ in isler))
        return
    if isler:
        from voice2avatar.audio import save_wav
        from voice2avatar.cli import load_engine
        from voice2avatar.voices import VoiceStore

        ses, motor = VoiceStore().reference(a.voice), load_engine()
        with tempfile.TemporaryDirectory() as t:
            wav = Path(t) / "soz.wav"
            for i, (dil, ad, soz, iz) in enumerate(isler, 1):
                sn = save_wav(wav, motor.stream(soz, ses, seed=7), motor.sample_rate)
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
