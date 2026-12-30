#!/bin/sh
# Yeni ya da metni değişmiş cümleleri bu Mac'te Çiğdem'in sesiyle üretir. Kayıt bilgisayardan çıkmaz.
#   tools/voice/ses.sh                               eksik ve değişmiş olanlar
#   tools/voice/ses.sh --list                        yalnız listeler
#   tools/voice/ses.sh --only tr/yetenekler --seed 8 beğenilmeyen tek cümleyi yeniden dener
# İlk kurulum (bir kez):  tools/voice/ses.sh kur ~/Downloads/kayit.m4a "kayıtta söylenenlerin aynısı"
set -e
V="$HOME/.local/share/portfolyo-ses/venv"
YER="$(cd "$(dirname "$0")" && pwd)"
export PATH="$V/bin:$PATH" HF_HUB_DISABLE_TELEMETRY=1
if [ "$1" = kur ]; then
  [ -x "$V/bin/python" ] || python3 -m venv "$V"
  pip install -q "mlx-audio==0.6.13" imageio-ffmpeg pillow
  pip install -q --no-deps "git+https://github.com/cigdem-gokdas/voice2avatar"
  ln -sf "$(python -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" "$V/bin/ffmpeg"
  python - "$2" "$3" <<'P'
import sys, tempfile
from pathlib import Path
from voice2avatar.recording import prepare
from voice2avatar.voices import VoiceStore
with tempfile.TemporaryDirectory() as t:
    temiz = Path(t) / "temiz.wav"
    for uyari in prepare(Path(sys.argv[1]), temiz): print("Not:", uyari)
    VoiceStore().add("benim-sesim", temiz, consent=True, transcript=sys.argv[2])
print("Ses eklendi: benim-sesim")
P
  exit
fi
exec python "$YER/speak.py" --voice benim-sesim "$@"
