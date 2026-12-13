# Çiğdem Gökdaş: portfolyo

"Hoca anlatıyor" düzeni: arkada okul kara tahtası (yeşil tahta, ahşap çerçeve, tebeşir rafı; yazılar ve küçük çizimler beyaz tebeşir gibi) (bölümler → alt başlıklar → detay), solda önde belden yukarı 3B Çiğdem avatarı. Bir karta basınca avatar tahtaya yarı dönüp sol eliyle o karta dokunur, slayt açılır, avatar izleyiciye dönüp altyazıyla anlatır; anlatırken el-kol jestleri yapar, göz kırpar, nefes alır, göz teması kurar. Derleme adımı, sunucu, API anahtarı ve harici servis yok: statik dosyalar, ES modülleri ve bir importmap. Dar ekranlarda (<900 px) avatar yüklenmez, tahta tek sütun çalışır.

## Yerelde çalıştırma

```sh
cd ~/Projects && python3 -m http.server 8765
```

Sonra http://localhost:8765/cigdem-portfolyo/ adresini aç. Sunucuyu bir üst klasörden başlatmak, GitHub Pages'in alt yolunu (`/cigdem-portfolyo/`) benzetir; göreli yollar bu şekilde sınanır.

## Ses dosyaları

- Konuşulacak metinler ve dosya adları `content/lines.md` tablosunda (kaynak: `content/lines.json`). Her satırın dosyası `assets/voice/<id>.mp3`.
- Önerilen biçim: mp3, mono, 44.1 veya 48 kHz, baştaki/sondaki sessizlik kırpılmış.
- Dosya eklemek için kod değişikliği gerekmez; adı doğru olması yeter.
- Metin değişirse o satırın sesi yeniden kaydedilmeli (ses ile altyazı ayrı tutulur, otomatik eşleşmez).

`Presenter.say()` şöyle çalışır (`src/avatar/Presenter.js`):
1. Altyazıyı hemen gösterir.
2. Kullanıcı sayfada en az bir kez tıkladıysa (`pointerdown`) `assets/voice/<id>.mp3` için `HEAD` isteği atar. Tarayıcılar ilk etkileşimden önce ses çalmayı engellediği için ilk tıklamaya kadar ses denenmez.
3. `HEAD` başarılıysa sesi çalar, bitince altyazıyı kaldırır.
4. Ses yoksa ya da çalınamazsa altyazı `max(1600 ms, karakter sayısı × 70 ms)` kadar kalır. Sesle konuşurken HeadAudio dudakları sesten sürer (şimdilik İngilizce model; Türkçe dudak senkronu sonra eklenecek).

Ses dosyası yokken `HEAD` isteği 404 döner, bu beklenen durumdur. Dar ekranda avatar olmadığı için ses çalınmaz, yalnızca tahta çalışır.

## GitHub Pages yayını

Settings → Pages → Source: Deploy from a branch → `main` / (root). Adres: https://cigdem-gokdas.github.io/cigdem-portfolyo/

Alt yolda çalışmasının nedeni: tüm yollar göreli (`./assets/...`, `./src/...`, `./content/...`) ve Three.js importmap ile jsDelivr'den sabit sürümle (`three@0.186.0`) yükleniyor. Yazı tipi (Kalam, latin + latin-ext, Türkçe karakterler dahil) `assets/fonts/` altında yereldir. `.nojekyll` gerekmiyor: alt çizgiyle başlayan dosya veya klasör yok. Not: `docs/` ve `content/` klasörleri de sitede herkese açık olur.

## İçerik düzenleme

- `content/site.json`: `contact` (github, linkedin, email, phone) ve `sections` listesi. Her bölümde `id`, `type`, `title` ve `items`; her öğede `id`, `title`, `meta`, `summary`, `bullets`, `tech`, `url`. `beceriler` bölümü `items` yerine `groups` kullanır (`name` ve `items: [{name, source}]`).
- `content/lines.json`: avatarın konuştuğu satırlar, `id`, `text`, `where`. Kalıp seçimi `lineFor(item, section, lines)` ile yapılır (`src/content.js`): önce öğenin `line` alanı, sonra öğenin `id`'si, sonra bölümün `line` alanı (`site.json`). Seçilen kaydın `id`'si ses dosyası adıdır. `content/lines.md` aynı satırların insan okur tablosudur; ikisini birlikte güncelle.
- Sitede görünen tüm metin bu iki dosyadan okunur; `src/` içinde metin yoktur (adın `Çiğdem Gökdaş` olarak `src/main.js`'te yazılı olması hariç).

## Avatar (GLB)

- `assets/avatar.glb` (v2): referans çizimden Tencent Hunyuan3D ile üretilen Pixar tarzı büstün yüzüne MakeHuman/MPFB şablon kafası uydurulur; böylece ifadeler (52 ARKit + 15 Oculus viseme) şablondan hazır gelir, her yeni 3B modelde elle düzenek kurmak gerekmez. Saç ve kulaklar Hunyuan modelinden, gövde/iskelet/üst giysi MPFB'den. ≈3,5 MB (meshopt + WebP, doku 2048). Betik sırası `tools/avatar/v2/` altında: `mh_template.py` → `mh_wrap.py -- export` → `mh_fit.py` → `mh_dt.py` → `mh_wrap.py -- apply` → `mh_dress.py` → `mh_eyetex.py` → `mh_export.py` → `mh_build.sh`.
- Giysi (v2.1): eski şişirilmiş gövde üstü (`Top`) yerine MakeHuman giysileri: siyah örgü tişört + kot (`female_casualsuit01`, logo/şerit dokudan silindi) ve siyah deri ayakkabı (`shoes04`). Son GLB üzerinde çalışır, yüz/saç/iskelet/ifadeler değişmez:
  `python3 tools/avatar/v2/redress_tex.py <mpfb_data> <avatar.glb>` (dokular; saçtaki gri/pembe lekeler de kahveye çekilir) → `blender -b -P tools/avatar/v2/redress.py -- <avatar.glb>` (MPFB uydurması, gövdeye UV ile eşleme, kemik ağırlıkları) → `node tools/avatar/v2/redress_merge.mjs <avatar.glb> tools/avatar/out/redressed_raw.glb` (Top silinir, örtülen gövde üçgenleri silinir, giysiler aynı iskelete bağlanır) → `gltf-transform optimize` (`mh_build.sh` ile aynı ayarlar).
- Saç (v2.2): omuzda biten eski saç yerine göğüs altına inen uzun dalgalı saç. Çizimden önce büst, sonra yalnız saç (Hunyuan3D-2.1, Hugging Face Space, yalnız şekil) üretilir; saç yüz noktalarıyla (MediaPipe) avatarın kafasına oturtulur, renk köşe rengi olarak sıcak koyu kahve (gri/gümüş parlama yok):
  `blender -b -P tools/avatar/v2/hair_prep.py -- <büst.glb>` → `python tools/avatar/v2/hair_align.py --model face_landmarker.task --ref tools/avatar/ref/cigdem_ref.jpg` → `blender -b -P tools/avatar/v2/hair_seg.py` → `blender -b -P tools/avatar/v2/hair_avatar_front.py -- <avatar.glb>` ve `hair_align.py --landmarks out/hair_av_front.png out/hair_lm_avatar.npy` → `blender -b -P tools/avatar/v2/hair_mask_render.py` → `python tools/avatar/v2/hair_only_input.py` (Hunyuan'a giden saç görseli) → saç GLB'si için `PREFIX=wig hair_prep.py` + `hair_align.py --prefix wig` → `blender -b -P tools/avatar/v2/hair_fit.py -- tools/avatar/out/redressed_raw.glb` (baş/gövde karma dönüşüm, boyun altı daraltma, uzatma, manken yüzü/tepe çıkıntısı temizliği, tişörte çarpışma, Head/Neck/Spine/omuz ağırlıkları → `out/hair.glb`) → `node tools/avatar/v2/redress_merge.mjs <avatar.glb> <çıktı.glb> tools/avatar/out/hair.glb`. (`hair_wig.py` ve `HAIR_SRC=hair` eski/deneme yolu.)
- Mixamo adlı iskelet + `LeftEye`/`RightEye`; göz kırpma göz küresi etrafında dönen kapakla, gözler prosedürel iris dokusuyla. TalkingHead avatarOnly modunda göz kırpma, nefes, mimik, jest ve HeadAudio ile sesten dudak senkronu çalışır.
- `src/avatar/Presenter.js`: kamera/ışık, TalkingHead kurulumu, `point(el)` (tahtaya dönme + sol elle dokunma; dokunma anında Promise çözülür), `say(id, metin)` (altyazı + varsa ses), `idle()`.
- Geliştirme: `?hata-ayikla` parametresiyle `window.__sunucu` açılır.

## Lisanslar

- Three.js: MIT.
- TalkingHead ve HeadAudio: MIT, değiştirilmeden `src/vendor/` altında (LICENSE dosyalarıyla).
- Avatar v2 kafa/saç şekli ve dokusu (v2.2 uzun saç dahil, Hunyuan3D-2.1): Tencent Hunyuan3D ile üretildi (Tencent Hunyuan 3D Community License; çıktıların kullanımı bu lisansa tabidir, AB/Birleşik Krallık/Güney Kore'de lisans geçerli değildir).
- Avatar v2 giysileri `female_casualsuit01` ve `shoes04`: MakeHuman sistem varlıkları, CC0 (.mhclo başlığı).
- Avatar v2 şablon kafa, gövde, iskelet, ifade hedefleri (ARKit/viseme), diş/dil: MakeHuman sistem varlıkları CC0; MPFB eklentisinin kendisi GPL (yalnız üretimde kullanıldı, siteye kod olarak girmez).
- Eski avatar: MakeHuman taban, hedefler, ten, kaş (`mindfront_eyebrows_12`, Mindfront) vb. CC0. Saç `punkduck_alpha7_long` (uyarlama punkduck): dosyada AGPL3 yazar ve MakeHuman'ın dışa aktarım istisnasına işaret eder (makehuman.org external tools license); tamamen CC0 isteniyorsa `cigdem.json`'da `"hair": "long01"` yapılıp yeniden üretilir.
- Yazı tipi Kalam: SIL Open Font License 1.1.
- TalkingHead örnek avatarları/animasyonları ve Mixamo dosyaları kullanılmadı.
- CV PDF'i repoda yok (`.gitignore` `*.pdf` dışlar).

## Klasör yapısı

```
index.html, styles.css
assets/    avatar.glb, favicon.svg  (voice/ ses eklenince oluşur)
content/   site.json, lines.json, lines.md, cv.md
docs/      NOTLAR.md (TalkingHead/HeadAudio API notları), LISANS-VE-AVATAR.md
src/       main.js, content.js
  board/   board.js (tahta: seviyeler, hash yönlendirme, presenter sözleşmesi), board.css, icons.js
  avatar/  Presenter.js
  ui/      subtitle, loader
tools/avatar/  avatar üretim betikleri (Blender/MPFB, iskelet düzeltme, göz dokusu)
```
