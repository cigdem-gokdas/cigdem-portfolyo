"""VoxCPM2'yi Apple işlemcili Mac'te çalıştırır (MLX, 4 bit). speak.py kartı olmayan Mac'te bunu kendisi seçer."""
import numpy as np

MODEL = "mlx-community/VoxCPM2-4bit"
PARCA, ONCE = 8, 24                                          # ses kaç adımlık parçalarla işlensin, önünden kaç adım görsün (1 adım 40 ms)
ARA = 0.18                                                   # cümle parçaları arasındaki sessizlik (sn)


def parcali(islev, x, eksen, adim, cikti_adim):
    """Uzun sesi tek seferde işlemek saniyede 0,35 GB bellek ister. Ağ yalnız geçmişe baktığı için parçalar aynı sonucu verir."""
    import mlx.core as mx

    parcalar, n = [], x.shape[eksen] // adim
    for bas in range(0, n, PARCA):
        once = min(ONCE, bas)
        dilim = mx.take(x, mx.arange((bas - once) * adim, min(bas + PARCA, n) * adim), axis=eksen)
        y = islev(dilim)[:, once * cikti_adim:min(PARCA, n - bas) * cikti_adim + once * cikti_adim]
        y = mx.contiguous(y)
        mx.eval(y)
        parcalar.append(y)
        mx.clear_cache()
    return mx.concatenate(parcalar, axis=1)


class MacMotor:
    def __init__(self):
        import mlx.core as mx
        from mlx_audio.tts.utils import load_model

        mx.set_cache_limit(64 * 2**20)
        self.model = load_model(MODEL)
        vae = self.model.audio_vae
        kodla, coz, adim = vae.encode, vae.decode, vae.chunk_size
        cikti = adim * vae.out_sample_rate // vae.sample_rate
        vae.encode = lambda x, sr=None: parcali(lambda d: kodla(d, sr), x, 2, adim, 1)
        vae.decode = lambda z, sr_cond=None: parcali(lambda d: coz(d, sr_cond), z, 1, 1, cikti)
        self.sample_rate = self.model.sample_rate

    def stream(self, metin, ses, seed=None):
        import mlx.core as mx
        from voice2avatar.text import split

        if seed is not None:
            mx.random.seed(seed)
        kopya = {"ref_audio": str(ses.audio)}
        if ses.transcript:
            kopya |= {"prompt_audio": str(ses.audio), "prompt_text": ses.transcript}
        for i, parca in enumerate(split(metin)):
            if i:
                yield bytes(2 * int(ARA * self.sample_rate))
            # üst sınır: model bitişi kaçırırsa cümle uzayıp gitmesin (bir adım 0,16 sn)
            for s in self.model.generate(text=parca, inference_timesteps=10, max_tokens=30 + len(parca), **kopya):
                yield (np.clip(np.array(s.audio, dtype=np.float32), -1, 1) * 32767).astype("<i2").tobytes()
