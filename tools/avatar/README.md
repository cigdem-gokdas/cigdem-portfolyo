# Avatar üretimi (MPFB2 / MakeHuman)

`assets/avatar.glb` bu klasördeki betiklerle sıfırdan üretilir. Çıktı TalkingHead uyumludur: Mixamo adlı iskelet
(`Hips` … `RightToeBase`, `LeftEye`/`RightEye`), gövdede 50 ARKit + 15 Oculus `viseme_*` şekil anahtarı.

## Gerekenler (bir kez)

1. Blender 5.x: `brew install --cask blender`
2. MPFB eklentisi: `blender --online-mode -b -c extension install -s -e mpfb`
3. MakeHuman varlık paketleri (https://static.makehumancommunity.org/assets/assetpacks.html), MPFB kullanıcı veri
   klasörüne açılır (`~/Library/Application Support/Blender/5.3/extensions/.user/blender_org/mpfb/data/`):
   `makehuman_system_assets_cc0`, `faceunits01`, `visemes02`, `skins01_cc0`, `eyebrows01_cc0`, `eyelashes01_cc0`, ve `culturalibre_hair_17` saçını içeren paket (hair03).
4. Python 3 + numpy + opencv-python (yalnızca göz dokusu için), Node (gltf-transform `npx` ile gelir).

## Üretim

```bash
./tools/avatar/build.sh
```

Adımlar:
1. `build_avatar.py` (Blender içinde): `cigdem.json`'daki fenotip ve yüz ayarlarıyla insanı kurar; ten, göz, kaş, kirpik,
   diş, dil, saç ve kıyafeti ekler; saç/kaş/kıyafeti yeniden renklendirir, dudakları gül rengine çeker, kafa derisini
   saç rengine boyar (COLOR_0); ARKit + viseme hedeflerini yükleyip alt meshlere aktarır; göz kemiklerini ekler;
   adları TalkingHead düzenine çevirir; ham GLB yazar.
2. `fix_skeleton.py`: kemik eksenlerini Mixamo/RPM T-poz düzenine getirir (`ref_frames.json`). TalkingHead pozları
   mutlak yerel dönüşlerdir, bu adım olmadan kollar/parmaklar bozulur. Köşeler değişmez; inverseBindMatrix'ler güncellenir.
3. gltf-transform: meshopt + WebP 1024 (≈1,1 MB).

### Yüzü fotoğraflara uydurma

MakeHuman hedefleri köşe farklarıdır; yüz oranları (göz genişliği/açıklığı, kaş-göz, burun, ağız, dudaklar, çene,
yanak, yüz boyu; göz merkezleri arasına bölünmüş) fotoğraflardan MediaPipe ile ölçülür ve modelin köşelerinde aynı
oranları veren hedef ağırlıkları bulunur. Fotoğraflar repoya girmez.

```bash
# bir kez: python -m venv mpenv && mpenv/bin/pip install mediapipe opencv-python numpy scipy
# model: https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task
blender -b -P tools/avatar/fit_dump.py -- --config tools/avatar/cigdem.json --out tools/avatar/out/fit
mpenv/bin/python tools/avatar/ratio_fit.py --model face_landmarker.task --dump tools/avatar/out/fit \
    --photo onden.jpg:2 --photo selfie.jpg:1 --out tools/avatar/out/fit/ratio_targets.json
```

- `fit_dump.py`: fenotipli tabanı kurar, ~216 yüz hedefinin baş köşelerindeki deltasını ve önden ortografik render'ı yazar.
- `ratio_fit.py`: render üzerindeki MediaPipe noktalarıyla nokta→köşe eşlemesi yapar; algılayıcı yanlılığını render
  ölçümüyle düzeltir; sınırlı (L-BFGS-B) çözümle hedef ağırlıklarını verir. Selfie perspektifine duyarlı ölçüler (burun)
  yalnızca ağırlığı ≥2 fotoğraftan alınır; gülümseme ağız genişliği/dudak kalınlığı için düzeltilir.
- `face_fit.py`: nokta bazlı tam uydurma (deneysel; çapraz doğrulamada az kazanç, `ratio_fit.py` tercih edildi).
- `--measure a.jpg b.png ...`: yalnızca oran tablosu (doğrulama: uydurulmuş render'ı fotoğraflarla karşılaştır;
  render için `fit_dump.py --targets hedefler.json`).
- Sonuç `cigdem.json` → `targets`'a elle yazıldı; gülümsemeden ötürü dudak hacmi/kalınlığı elle dolgunlaştırıldı.

Önizleme render'ı (dışa aktarmadan): 
```bash
blender -b -P tools/avatar/build_avatar.py -- --config tools/avatar/cigdem.json --preview /tmp/onizleme --views yuz,yuz34,bust,profil
```
Tek ayarı denemek için: `--set 'hair="long01"'`.

Göz dokusu: `python3 tools/avatar/make_eye_texture.py <mpfb>/eyes/materials/brown_eye.png tools/avatar/textures/cigdem_eye.png`
(koyu kahve, %38 büyütülmüş iris; alfa korunur).

## Görünüm ayarları (`cigdem.json`, çizgi film / Pixar tarzı)

Eski gerçekçi ayarlar `cigdem_realistic.json` içinde (`build_avatar.py --config` ile kullanılabilir; `cartoon_skin` yoksa eski boru hattı çalışır).

- `phenotype`: kadın, genç (age 0.35-0.45), ince (muscle 0.12, weight 0.33, height 0.3). `targets`: MakeHuman hedefleri; 1.0 üstü değerler
  kabul edilir (göz ölçeği 2.6, göz yüksekliği 1.2). Büyük göz, küçük/kısa burun, dolgun yanak, küçük çene, biraz büyük baş (`head-scale-*-incr`),
  yuvarlak yüz, hafif gülümseme (`mouth-angles-up`), dar omuz (`measure-shoulder-dist-decr`). Dudak hedefleri kapalı ağız için bilerek az tutuldu.
- `cartoon_skin` (`base`, `lip`): ten dokusu düz şeftaliye (#F2BFA0) çevrilir, dudaklar kaynak dokudaki dudak pikselleri bulunarak gül rengine boyanır (gözenek yok).
- `blush`: yanak allığı, Body köşe renginde (COLOR_0, dokuyla çarpılır). `scalp_paint`: alın çizgisi üstü saç rengine boyanır.
- `top`: siyah straplez üst + tayt. Body köşe grupları (Hips/Spine*/UpLeg/Leg/Foot) ağırlığına göre seçilen yüzler `inflate` kadar şişirilip
  `Top` meshi olur, köşe grupları kopyalanır (iskelete bağlı). Boyun, omuz, kol açık kalır.
- `necklace`: ince altın zincir (gövdeye ışın atılarak oturtulur, yanlarda boyuna sıkıştırılır) + 5 köşeli yıldız ucu; `Necklace` meshi, tamamı Spine2'ye bağlı. Altın PBR (metalik).
- `hair`: `culturalibre_hair_17` (dalgalı, katı mesh). `hair_gradient`: kök koyu / uç açık (COLOR_0 çarpanı; doku rengi `hair_color`). `hair_forehead`:
  alın önündeki sivri kenarı siler. `hair_mirror` (keep ±1) saçı simetrik yapar, `hair_stretch` uzatır (ikisi de denendi; kenar bozuk çıktığı için kapalı).
- `eyebrows`: `mindfront_eyebrows_09`, `eyelashes`: `mindfront_eyelashes_03`.
- Göz dokusu: `python3 tools/avatar/make_eye_texture.py <mpfb>/eyes/materials/brown_eye.png tools/avatar/textures/cigdem_eye.png`
  (büyük iris #7A4A25 -> #B07A45, koyu limbal halka, siyah bebek, iki beyaz ışık noktası; alfa kaynakla aynı).
- Önizleme görünümleri: `--views yuz,yuz34,bust,tam,profil`.
- Presenter.js: yumuşak sıcak ışık, ten pürüzlülüğü 0.7, saç katı mesh olarak opak çizilir (iki geçişli alfa kodu kaldırıldı), `Necklace` metalik.

## Lisanslar

MakeHuman taban mesh, hedefler, ten (`skalldyrssuppe_creamy_female`; yalnızca dudak maskesi için okunur, çıktı düz renk), göz (`high-poly`), diş, dil: CC0.
Kaş `mindfront_eyebrows_09` ve kirpik `mindfront_eyelashes_03` (Mindfront): CC0.
Saç `culturalibre_hair_17` (yazar culturalibre, özgün miccall): **CC-BY**; anılması gerekir (avatar saçı: culturalibre, CC-BY).
Üst ve kolye bu betikte üretilir (varlık yok). `ref_frames.json` yalnızca eksen yönelimi sayılarıdır.

## Yüz/göz/üst güncellemesi (F8)

- Hedefler (cigdem.json `targets`, 1.0 üstü değerli): göz ölçeği 3.8, `height1/2/3-incr` 1.8/2.2/1.2 (yuvarlak iri göz), göz aşağı 0.5 + dışa 0.5 (daha alçak, geniş),
  burun küçük/kısa (`scale-*-decr` 0.3, `nostrils-width-decr`/`flaring-decr` 0.5, `point-up` 0.4), yanak hacmi 0.6, çene küçük (`chin-width/prominent/height/bones-decr`),
  `head-round` 0.5, `head-scale-horiz-incr` 0.4, alın 0.2, dudaklar küçük/dolgun ve kapalı (`upperlip-volume-incr` 0.8, `lowerlip-middle-up` 0.7, `upperlip-middle-down` 0.5), `mouth-angles-up` 0.7,
  `neck-scale-vert-decr` 0.6, `measure-shoulder-dist-decr` 1.0.
- Kaş/kirpik: dokulu kartlar `eyebrow004` ve `eyelashes03` (mindfront kaş/kirpikler dokusuz gerçek saç geometrisi, ince ve tek renk çıktığı için bırakıldı).
  `brow_color` (#3b2418 civarı), `brow_thick` (alfa bulanıklaştır+güçlendir = kalın kaş), `lash_color` (neredeyse siyah), `lash_thick`.
- `eyeliner`: göz çizgisi + dış köşede kanat, Body ten dokusuna UV rasterleyerek boyanır (`paint_liner_texture`; köşe rengi seyrek olduğu için bulanıktı).
  `nose_blush`: burun ucu allığı (köşe rengi). Ten `#F0B39C`, dudak `#E07A85`, yanak `#F58A96`.
- `top`: Laplace düzleştirme (`smooth_iter`) + çıkıntı zarfı (`dilate_iter`, `env_smooth`, `bulge_gain`) yalnızca belden yukarısı; meme ucu/anatomi görünmez, ten dışarı çıkmaz.
  Üst çizgisi düz (strapless), belde dikiş (`seam`: ince kabarık bant + renk farkı), bel altı `lower_color` (#151515) pantolon. `mask_body`: üstün kapattığı Body yüzleri silinir (şekil anahtarları korunur).
  `--pose`: önizlemede Spine2 20° + nefes ölçeği, `COVER poz` satırı ten sızan köşe sayısını yazar. Yeni görünümler: `goz`, `govde`, `govdeyan`, `govdearka`.
- `hair: "procedural"`: `tools/avatar/cartoon_hair.py` içindeki `build_cartoon_hair(basemesh, rig, cfg)` (iskelete bağlı `Hair`, `Col` köşe rengi) çağrılır; dosya yoksa saçsız devam eder.
  Şekil anahtarı aktarımı, `hair_fade` ve doku yeniden bağlama bu nesne için atlanır.
- Presenter.js: `NeutralToneMapping` (ACES teni soldurup beyazlatıyordu), sıcak ana + yumuşak dolgu + ince kenar ışığı, ten pürüzlülüğü 0.6 + çok hafif sıcak öz ışık, `Top` mat, `Necklace` altın metalik.
- Lisans: `eyebrow004` ve `eyelashes03` varlıkları MakeHuman sistem varlıkları, .mhclo başlığında "explicitly released as CC0" yazıyor; yeni indirilen varlık yok.
