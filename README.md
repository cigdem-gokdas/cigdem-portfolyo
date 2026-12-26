<picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="art/hero-mobile-dark.svg">
    <source media="(max-width: 600px)" srcset="art/hero-mobile-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="art/hero-dark.svg">
    <img src="art/hero-light.svg" width="860" alt="Portfolyom. Masama gel, eşyalara dokun, avatarım anlatsın. Tarayıcıda, kurulum yok. Noktalardan bir masa: ekranında bir yüz olan dizüstü, kupa, bitki ve raftaki kitaplar.">
</picture>

# Çiğdem Gökdaş: portfolyo

**[Siteyi aç](https://cigdem-gokdas.github.io/cigdem-portfolyo/)**

Pastel, üç boyutlu bir çalışma köşesi. Dizüstü projelerimi, kupa hackathonları, çanta iş deneyimimi açar. Bir eşyaya basınca raflar çekilir ve avatarım o bölümü anlatır.

<img src="docs/masa.jpg" width="860" alt="Sitenin kendisi: pastel bir odada masanın arkasında 3B avatar, raflarda her bölüm için bir eşya">

## Çalıştır

```bash
git clone https://github.com/cigdem-gokdas/cigdem-portfolyo.git
cd cigdem-portfolyo
python3 -m http.server 8765
```

Sonra <http://localhost:8765> adresini aç. Derleme adımı yok. Three.js ve yazı tipleri internetten geldiği için ilk açılışta bağlantı gerekir.

## Mimari

<picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="art/mimari-mobile-dark.svg">
    <source media="(max-width: 600px)" srcset="art/mimari-mobile-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="art/mimari-dark.svg">
    <img src="art/mimari-light.svg" width="860" alt="İçerik JSON dosyalarından main.js&#x27;e gelir. Sayfa, Three.js ile 3B sahneyi kurar; sahnede raftaki eşyalar ve photo2avatar ile yapılmış avatar durur, konuşmayı voice.js yürütür. Telefonda ya da 3B yoksa aynı bölümler düğmelerle açılır.">
</picture>

3B açılamazsa site bozulmaz: aynı bölümler düğmelerle açılır.

## Kendi içeriğini koy

| Ne değişecek? | Nerede? |
|---|---|
| Ad, bağlantılar, bölümler | `content/site.json`; bölümün `type` alanı raftaki eşyayı seçer |
| Avatarın sözleri | `content/lines.json` |
| Ses | `assets/voice/<id>.mp3` ekle, o satıra `"voice": true` yaz |
| Avatar | `assets/avatar.glb`; [photo2avatar](https://github.com/cigdem-gokdas/photo2avatar) ile bir fotoğraftan yapılır |
| Eşyalar | `src/objects.js` |

Ses kaydı olmayan satırda avatar dudaklarını oynatır, söz altyazıda görünür. Tarayıcılar ilk tıklamadan önce ses çalmadığı için karşılama cümlesi hep altyazıdır.

## Teknolojiler

| Bölüm | Teknoloji | Burada ne yapıyor? |
|---|---|---|
| Sayfa | HTML, CSS, JavaScript modülleri | bölümler, adres çubuğu, içerik |
| 3B | Three.js | oda, eşyalar, kamera |
| Avatar | photo2avatar oynatıcısı | konuşma, göz kırpma, hareket |
| Yazı | Gabarito, Figtree | başlık ve metin |

## Lisanslar

Three.js ve photo2avatar oynatıcısı MIT, yazı tipleri SIL Open Font License 1.1. Sitenin kendisi için henüz bir lisans seçilmedi.
