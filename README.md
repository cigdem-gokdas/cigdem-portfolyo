<picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="art/hero-mobile-dark.svg">
    <source media="(max-width: 600px)" srcset="art/hero-mobile-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="art/hero-dark.svg">
    <img src="art/hero-light.svg" width="860" alt="Portfolyom. Bir oda. Eşyaya bas, avatarım yürüyüp dokunsun ve anlatsın. Türkçe ve İngilizce konuşur. Noktalardan bir çizim: gri pançolu, uzun saçlı küçük karakter mor bir çiğdem koltuğa dokunuyor.">
</picture>

# Çiğdem Gökdaş: portfolyo

**[Siteyi aç](https://cigdem-gokdas.github.io/cigdem-portfolyo/)**

CV'mi okumak yerine odamda gezebilirsin. Kapı açılır, avatarım içeri girer. Ona basınca selam verip kendini tanıtır. Bir eşyaya basınca oraya yürür, onunla bir şey yapar, bize döner ve o bölümü anlatır.

<img src="docs/oda.jpg" width="860" alt="Pembe ve ahşap tonlarında 3B oda: sarmaşıklar, ışıklar, orman gören pencere, çiğdem koltuklar ve kapının önünde duran avatar">

*İlk açılış. Eşyaların üstündeki notlar ne çıkacağını söyler.*

<img src="docs/yildizlar.jpg" width="424" alt="Kupadan çıkan yıldızlar birleşip büyüyor, birazdan pencereye dönüşecek"> <img src="docs/hackathonlar.jpg" width="424" alt="Avatar İşleyen projesini anlatıyor; açılan pencerede solda projenin ekran görüntüsü, sağda bilgileri ve düğmesi var">

*Kupaya basınca yıldızlar uçar ve hackathon listesine dönüşür.*

## Odada ne var?

| Eşya | Avatarım ne yapıyor? | Ne açılıyor? |
|---|---|---|
| Avatarım | selam verir | kendimi tanıtırım |
| Dizüstü | klavyede yazar | projelerim |
| Kitaplık | raftan kitap çeker | eğitim bilgilerim |
| Çanta | kapağını açar | iş deneyimlerim |
| Kupa | iki eliyle kaldırır | hackathonlarım |
| Dünya küresi | döndürür | açık kaynak katkılarım |
| Küpler | devirir | yeteneklerim |
| Posta kutusu | kapağını indirir | iletişim bilgilerim |

Site Türkçe ve İngilizcedir. Telefonda da çalışır: dik tutunca oda parmakla kayar, yan çevirince tamamı görünür. 3B açılamazsa aynı bölümler düğmelerle gezilir.

## Çalıştır

Python 3 ve güncel bir tarayıcı yeter.

```bash
git clone https://github.com/cigdem-gokdas/cigdem-portfolyo.git
cd cigdem-portfolyo
python3 -m http.server 8765
```

Sonra <http://localhost:8765> adresini aç: kapı açılmalı, avatar içeri yürümeli. Derleme adımı yok. Three.js ve yazı tipleri internetten geldiği için bağlantı gerekir.

## Mimari

<picture>
    <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="art/mimari-mobile-dark.svg">
    <source media="(max-width: 600px)" srcset="art/mimari-mobile-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="art/mimari-dark.svg">
    <img src="art/mimari-light.svg" width="860" alt="İçerik site.json dosyasından main.js sayfasına gelir. Sayfa world.js ile odayı kurar, magic.js geçişleri oynatır, avatar.js karakteri yürütür. voice2avatar kayıtlarını voice.js çalar. Oda ve karakter Blender betikleriyle üretilir.">
</picture>

| Klasör | İçinde |
|---|---|
| `content` | sitenin bütün metinleri ve hangi cümlenin ses kaydı olduğu |
| `src` | sayfa, oda, geçişler, avatar, eşyalarla yaptığı hareketler, ses ve dudaklar |
| `assets` | sıkıştırılmış oda, ışığı ve avatar; ses kayıtları; `proje` içinde projelerin ekran görüntüleri |
| `tools/room`, `tools/avatar` | ikisini de üreten Blender betikleri |
| `tools/voice` | cümleleri voice2avatar ile seslendiren betik |
| `tools/foto.py` | ekran görüntüsünü pencerenin ölçüsüne getirir |

## Ses

Avatar benim sesimle konuşur. Cümleleri ben tek tek okumadım: [voice2avatar](https://github.com/cigdem-gokdas/voice2avatar) sesimi kısa kayıtlardan öğrenip 34 cümleyi Türkçe ve İngilizce üretti. Dudaklar her harfi kaydın içindeki yerine oturtur; Türkçe ağız şekilleri [TalkingHead](https://github.com/met4citizen/TalkingHead) için yazdığım modülden gelir. Kaydı olmayan yeni bir cümleyi tarayıcının kendi sesi okur.

Apple işlemcili Mac'te sesler bilgisayarın içinde üretilir, kayıt dışarı çıkmaz. İlk komut bir kez kurulum yapar (yaklaşık 3 GB yer ister), ikincisi yalnız yeni ya da değişmiş cümleleri okur:

```bash
tools/voice/ses.sh kur kayit.m4a "kayıtta söylediklerinin aynısı"
tools/voice/ses.sh
```

NVIDIA kartlı bilgisayarda `tools/voice/speak.py`, ikisi de yoksa [Colab defteri](tools/voice/colab.ipynb) aynı işi yapar. Yalnız kendi sesini ya da sahibinden izin aldığın bir sesi kullan.

## Kendine uyarla

| Ne değişecek? | Nasıl? |
|---|---|
| Ad, metinler, bağlantılar | `content/site.json` |
| Proje fotoğrafı | `python3 tools/foto.py goruntu.png projeler-ad`, sonra `site.json` içinde `"foto": "projeler-ad"` |
| Oda | `tools/room/build.py`, sonra `tools/room/make.sh` |
| Avatar | `tools/avatar` içindeki betikler, sonra `tools/avatar/make.sh` |

Son ikisi Blender ve Node.js ister. Odanın ışığını yeniden hesaplamak M3 işlemcili bir Mac'te dört dakika sürdü.

## Teknolojiler

| Bölüm | Teknoloji | Burada ne yapıyor? |
|---|---|---|
| Sayfa | HTML, CSS, JavaScript modülleri | bölümler, adresler, pencereler |
| 3B | Three.js 0.186 | oda, kamera, uçan parçalar |
| Modeller | Blender, Python | odayı ve avatarı kodla kurar, ışığı pişirir |
| Boyut | glTF Transform, meshopt | oda, ışığı ve avatar birlikte 2,4 MB |
| Ses | voice2avatar (VoxCPM2), MLX, Web Speech | kayıtlar ve tarayıcı sesi |
| Yazı | Gabarito, Figtree, Playpen Sans | başlık, metin, notlar |

## Lisanslar

Three.js ve dudak kodu MIT, yazı tipleri SIL Open Font License 1.1. Sitenin kendisi için henüz bir lisans seçilmedi.
