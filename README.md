# Kesit Akademi — Premiere Pro kaynaklı kesitler

Premiere Pro sorularına **YouTube'daki eğitim videolarından kısa kesitlerle** cevap veren bir arşiv sitesi. Bir soru yaz; ilgili video kesiti, alıntı, kaynak bilgisi ve zaman koduyla birlikte görünür. İstediğin kesitleri zaman çizgisine ekleyip kesik veya çapraz geçişle birleştirip indirebilirsin.

- **26 kesit / 6 kaynak video / 156 soru / 7 konu**
- Kaynak: YouTube'daki Türkçe Premiere Pro eğitim videoları.
- Her kesitte kaynak video, kanal, yükleme tarihi ve anlık bağlantı (`?t=...`) yer alır.
- Cevap kartında gerçek videonun alıntısı, kısa not, öğrenme çıktısı, terimler ve "Başka cevap" bulunur.
- Kurgu Salonu: klip raftından ekle/çıkar, sırayı oynat, kesik veya çapraz geçişle birleştir, indir.

## Kaynak videolar

| Kanal | Video | Kesit |
|---|---|---|
| Onur Naci Ozturkler | [15 dk'da SIFIRDAN Premiere Pro 2024 Öğren!](https://www.youtube.com/watch?v=yy00Xfpozpc) | 5 |
| Muhlis Akkoca | [Sıfırdan Premier Pro Öğren | Video Montaj–Edit Nasıl Yapılır?](https://www.youtube.com/watch?v=NP6yCxfEICk) | 4 |
| Halit Can Göçer | [30 DAKİKADA SIFIRDAN PREMİERE PRO 2025 ÖĞREN!](https://www.youtube.com/watch?v=sXnl3P0mNwU) | 4 |
| Mehmet Üzüm | [Sıfırdan Video Düzenlemeyi Öğrenin (Adobe Premiere Pro 2023 Dersleri)](https://www.youtube.com/watch?v=bHYPeZNiTAs) | 4 |
| Ferdi Şen | [Sıfırdan Premiere Pro Öğrenin | Arayüz, Basit Kurgu, Render Alma](https://www.youtube.com/watch?v=BSrMu1WhWu0) | 4 |
| Onur Naci Ozturkler | [SIFIRDAN Adobe Premiere ÖĞREN! (Premiere Pro Dersleri 2026)](https://www.youtube.com/watch?v=xxgp8PPknS4) | 5 |

Kesitler, videoların tamamının yeniden yüklenmesi değil, yalnızca kısa eğitim bölümlerinin alıntısıdır. Her kartta orijinal videoya ve zaman koduna bağlantı vardır.

## Çalıştırma (Windows)

```bat
cd C:\Users\asus\Desktop\edit
run.bat
```

Tarayıcıda <http://127.0.0.1:8000> adresini aç.

Elle çalıştırma:

```bat
.venv\Scripts\python.exe -m uvicorn local_app:app --host 0.0.0.0 --port 8000
```

`run.bat` `data\library.json` yoksa hata verir; önce `build.bat` ile kurulumu çalıştırın. Port 8000 başka bir iş kullanıyorsa `--port 8001` gibi değiştir.

## Kesitleri yeniden kurma

Beklenilen dosyalar:

- `work/src/<video_id>.mp4` — 480p kaynak video
- `work/transcripts/<video_id>.json` — Türkçe alt yazıdan çıkarılmış kuyular
- `work/source_clips.json` — kesit tanımları (zaman aralığı, konu, başlık, sorular)
- `work/sources_meta.json` — video/kanal metadata'sı
- `ffmpeg` ve `ffprobe` — PATH'te

```bat
.venv\Scripts\python.exe tools\build_source.py
```

Kesitler zaten kesildiyse medyayi yeniden aktarmadan sadece sorular/library yenilenir:

```bat
.venv\Scripts\python.exe tools\build_source.py --reuse-media
```

İşlem `clips/`, `thumbs/` ve `data/library.json`'u yeniler. 26 kesit, 6 kaynak ve 156 soru üretilir; her kesit 6 soru içerir. Yeni bir kesit eklemek için `work/source_clips.json`'a bir kayıt ekle, tekrar çalıştır.

Kaynak videoları yeniden indirmek için (yt-dlp ile):

```bat
yt-dlp -f "bv*[height<=480][ext=mp4]+ba[ext=m4a]/b" --merge-output-format mp4 -o "work\src\%(id)s.%(ext)s" "VIDEO_URL"
yt-dlp --skip-download --write-auto-subs --sub-langs tr --sub-format srt -o "work\subs\%(id)s.%(ext)s" "VIDEO_URL"
.venv\Scripts\python.exe work\transcript_tools.py build
```

`work/transcript_tools.py` SRT'yi `work/transcripts/<id>.json` ve inceleme metnine çevirir. Alt yazılar otomatik üretildiği için küçük hata yazımları olabilir; kesit sesi ve görüntüsü kaynağın kendisidir.

## Proje yapısı

```
edit/
  local_app.py            FastAPI: library, search, compose API (yerel)
  core.py                veri, arama ve lean katmani
  api/index.py           Vercel serverless API (api/*)
  search.py              BM25 + Türkçe normalize + fuzzy arama
  data/library.json      canlı arşiv (26 kesit, 6 kaynak, 156 soru)
  clips/                 kaynaklı kesitler (1280x720 mp4)
  thumbs/                kesit kareleri
  static/
    index.html
    styles.css
    app.js
    favicon.svg
  build.sh               Vercel build: static/ + clips/ + thumbs/ -> public/
  vercel.json            Vercel build/output/api ayarlari
  tools/
    build_source.py      kesit kesme + kare + library üretimi
  work/
    src/                 480p kaynak videolar
    subs/                Türkçe SRT alt yazılar
    transcripts/         kuyular ve inceleme metinleri
    source_clips.json    kesit tanımları
    sources_meta.json    video metadata'sı
    transcript_tools.py  SRT -> kuyu dönüştürücü
  backup/generated/      eski üretilen kesit/thumbs/tools/library yedeği
  output/                birleştirme sonuçları (otomatik)
  run.bat / build.bat
```

`backup/generated/` eski, siteye dahil edilmeyen üretilen kesitleri ve eski araçları içerir; canlı arşivde yoktur.

## API

- `GET /api/health` — `{ok, clips, sources}`
- `GET /api/library` — `clips`, `sources`, `topics`
- `GET /api/search?q=...&limit=8` — sonuçlar (`results[].clip`); eşleşme yoksa boş liste
- `GET /api/clips/{id}` — tek kesit
- `POST /api/compose` — `{"ids": ["yy00-01","np6-02"], "transition": "cut" | "fade"}`
  - En fazla 12 kesit ve 10 dakika.
  - Çıktı: `/output/kesit-<uuid>.mp4`
  - Yerel `local_app.py` çalışırken kullanılabilir. Vercel'de `/api/compose` 501 döner (ffmpeg/sürekli depolama yok); Kurgu Salonu yerelde `run.bat` ile çalıştırılır.
- `GET /api/library` üzerindeki her kesitin `source` alanında video ID, başlık, kanal, URL ve yükleme tarihi bulunur.

## Vercel'de yayına alma

`vercel.json` kurulumu hazır:

- Build: `bash build.sh`
- Output: `public`
- API fonksiyonu: `api/index.py` (FastAPI, `/api/*`)
- `build.sh` `static/`, `clips/`, `thumbs/` klasörlerini `public/`'e kopyalar; Vercel bunları CDN'den servis eder.
- `api/index.py` yalnızca `health`, `library`, `search` ve `clips` yollarını servis eder. `build.sh` ayrıca `core.py`, `search.py` ve `data/library.json` dosyalarını `api/_runtime/`'a kopyalar; `api/index.py` bu self-contained paketi kullanır, `vercel.json` `includeFiles: api/**` ile fonksiyona dahil eder. Böylece modül/veri eksikliğinden kaynaklanan 500'ler önlenir.

CLI ile:

```bash
npx vercel --prod
```

Ya da Vercel dashboard'dan GitHub repo'sunu import edin; build/output ayarları `vercel.json` içinde. `public/` ve `.vercel/` git'e eklenmez.

## Teknik notlar

- Kesitler 1280x720, 25/30 fps, H.264 + AAC, `faststart`. Kaynak videolar 480p; kesitlerde 720p'ye ölçeklenip pad'lenir.
- Kesitler, alt yazıdaki zaman aralığından ffmpeg ile kesilir; kare ortadaki anlık kareyle üretilir.
- Arama: Türkçe karakter normalize + BM25, soru metinleri ve alıntı ağırlıklı, hızlı fuzzy eşleşme. Hiçbir şey eşleşmezse site "Sonuç yok" gösterir.
- Kurgu: 30 fps normalize, 1280x720 scale/pad, `concat` (kesik) veya `xfade`/`acrossfade` (çapraz geçiş) filtre grafiği. Farklı kare hızlarındaki kesitlerde de video/ses süreleri tutarlı üretilir.
- `output/` içindeki dosyalar sonuçlardır; yeniden düzenlenebilir.

## İçerik ve telif notu

Bu site, YouTube'daki mevcut Premiere Pro eğitim videolarından **kısa alıntılar** içeren bir demo/fan çalışmasıdır. Kesitlerin telif hakları sahiplerindedir; sitenin kendisi videoların sahibi değildir. Kaynaklar ve kanallar cevap kartlarında bağlantılıdır. Kesitleri ticari olarak yeniden yayınlamayın, indirmeyin veya başka bir platformda barındırmayın; kullanmadan önce ilgili lisans/koşulları kontrol edin. Site YouTube, Google veya video sahipleriyle resmi bir bağlantı taşımaz.

## Eski üretilen içerik

Eski sürümde gTTS ile üretilen 26 kesit ve 8 "ders" vardı. Bunlar `backup/generated/` altında saklanıyor ve canlı arşivden çıkarıldı. Yeni arşiv yalnızca YouTube kaynaklı kesitlere dayanır.
