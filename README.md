# Çiğdem Gökdaş: portfolyo

Pastel, üç boyutlu bir çalışma köşesi. Masanın arkasında konuşan 3B avatar, raflarda her bölüm için bir eşya durur:
dizüstü projeleri, kupa hackathonları, çanta iş deneyimini açar. Eşyaya basınca raflar çekilir, içerik açılır, avatar
bölümü anlatır. Telefonda eşyaların yerini düğmeler alır. 3B açılamazsa site düğmelerle yine çalışır.

## Yerelde çalıştırma

```sh
python3 -m http.server 8765
```

Sonra http://localhost:8765 adresini aç. Derleme adımı yok; Three.js ve yazı tipleri jsDelivr'den sabit sürümle gelir.

## İçerik

- `content/site.json`: ad, iletişim adresleri ve bölümler. Her bölümün `type` alanı raftaki eşyayı seçer (`src/objects.js`).
- `content/lines.json`: avatarın söyledikleri. Satır önce öğenin `line` alanıyla, sonra `id`'siyle, sonra bölümün `line`
  alanıyla bulunur.

## Ses

Ses kaydı yokken avatar dudaklarını oynatır, sözleri altyazıda yazar. Bir satırı seslendirmek için:

1. Kaydı `assets/voice/<id>.mp3` olarak koy (mono, başı ve sonu kırpılmış).
2. `content/lines.json` içinde o satıra `"voice": true` ekle.

Tarayıcılar ilk tıklamadan önce ses çalmaz; karşılama cümlesi bu yüzden hep altyazıdır. Sitede ziyaretçinin yazdığını
okuyan bir özellik bilerek yoktur: ses yalnızca buradaki hazır cümleleri söyler.

## Dosyalar

```
index.html, styles.css
assets/avatar.glb      photo2avatar ile fotoğraftan üretildi
content/               site.json, lines.json
src/main.js            bölümler, adres çubuğu, içerik
src/stage.js           3B sahne ve kamera
src/objects.js         raflardaki eşyalar
src/voice.js           konuşma ve altyazı
src/vendor/photo2avatar/   avatar oynatıcısı (kendi projem, MIT)
```

## Yayın

GitHub Pages, `main` dalının kökü. Bütün yollar görelidir.

## Lisanslar

Three.js ve photo2avatar oynatıcısı: MIT. Gabarito ve Figtree: SIL Open Font License 1.1.
