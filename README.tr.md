# local-transcribe

[![test](https://github.com/alikosee/claude-local-transcribe/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/alikosee/claude-local-transcribe/actions/workflows/test.yml)

Ses kayıtlarını [faster-whisper](https://github.com/SYSTRAN/faster-whisper) ile kendi
bilgisayarınızda yazıya çeviren bir Claude Code eklentisi. Bir kerelik kurulumdan sonra tamamen
çevrimdışı çalışır: **kaydınız bilgisayarınızdan çıkmaz.**

Claude Code ses dinleyemez. Bu eklenti kaydı bilgisayarınızda yazıya çevirir; Claude metni okur ve
ne söylendiğini anlatır. Emin olunamayan sözcükleri tahminle doldurmaz, işaretler.

[English](README.md)

## Kurulum

Claude Code içinde:

```
/plugin marketplace add alikosee/claude-local-transcribe
/plugin install local-transcribe@local-transcribe
```

Claude Code 2.1.275 ve sonrasında tek adım da olur:
`/plugin install local-transcribe --marketplace alikosee/claude-local-transcribe`.

`/plugin` komutunun olmadığı yerlerde, örneğin VS Code eklentisinde, aynı adımları bir terminalde
çalıştırın:

```
claude plugin marketplace add alikosee/claude-local-transcribe
claude plugin install local-transcribe@local-transcribe
```

Eklentinin kendisi model ya da Python paketi içermez. İlk kullanımda Claude, nelerin kurulacağını
ve ineceğini boyutlarıyla birlikte gösterir ve sizin "evet" demenizi bekler.

### Güncelleme

Bir terminalde:

```
claude plugin marketplace update local-transcribe
claude plugin update local-transcribe@local-transcribe
```

Sonra Claude Code'u yeniden başlatın. Eklentinin veri klasörü (ortam ve modeller) korunur. Bir sürüm
Python paketlerini değiştiriyorsa ([değişiklik günlüğü](CHANGELOG.md) bunu yazar; 1.0.2'de olduğu
gibi), Claude'dan ortam kurulumunu `--yes` ile yeniden çalıştırmasını isteyin; model yeniden inmez.

## Kullanım

```
/local-transcribe:transcribe toplanti.mp3
/transcribe roportaj.wav --language tr
/transcribe ders.wav --model large-v3 --format srt --out ./altyazilar
```

Video dosyası da verilebilir: ses kanalındaki konuşma yazıya çevrilir, görüntü dikkate alınmaz
(Windows'ta MP4 ve WebM ile denendi).

Aynı adda başka bir komut yoksa kısa `/transcribe` da çalışır. Claude çeviriyi yapar, söyleneni
özetler ve emin olunmayan yerleri ayrıca listeler. Çıktı şöyle görünür:

```
# language: tr (0.98) · model: turbo · device: cpu/int8 · audio: 00:42 · elapsed: 00:31
[00:00.0 → 00:05.2] Bu değer standart olsun ve ayarlanabilir olsun.
[00:05.2 → 00:09.8] Sınır ⟨sıfır nokta yirmi iki?⟩ milimetre.
```

`⟨…?⟩`, güveni `--low-confidence` değerinin (varsayılan 0,5) altında kalan sözcükleri gösterir.
Bütün seçenekler ve çıkış kodları
[skills/transcribe/reference.md](skills/transcribe/reference.md) dosyasındadır (İngilizce).

Skill yalnız siz çağırınca çalışır (`disable-model-invocation: true`); Claude onu kendiliğinden
başlatmaz.

Çeviri komutu izin sorulmadan çalışır: skill, Claude Code'un Bash aracıyla çalıştırılan yalnız bu
komuta izin verir. Kurulum komutları her zaman izin ister. Bu, Git Bash kurulu bir Windows'ta
denendi. Git Bash yoksa Windows'taki Claude Code'da Bash aracı bulunmaz (Claude Code belgeleri,
"Tools reference"); o durumda her çeviride izin sorulmasını bekleyin.

## Gereksinimler

| | En düşük | Not |
|---|---|---|
| İşletim sistemi | Windows x64, Apple Silicon Mac (macOS 14 ve üstü), Linux x64 | macOS'ta şimdilik yalnız CI denetimleri çalışıyor (aşağıya bakın). Intel Mac desteklenmez: onnxruntime 1.23.2'den sonra macOS x86_64 paketi yayımlamıyor. |
| Python | 3.11, 3.12 ya da 3.13 | Bir kez, ayrı bir ortam kurmak için kullanılır. Kendi Python'unuz değişmez. |
| Disk | Ortam yaklaşık 330 MB, artı model | Ortam Windows x64'te Python 3.11 ile ölçüldü: 329,4 MB. |
| Ekran kartı | Gerekmez | Bkz. [Ekran kartı](#ekran-kartı). |
| FFmpeg | Gerekmez | PyAV kendi içinde getirir. |

### Neler test edildi

| Platform | Ne test edildi |
|---|---|
| Windows x64, Python 3.11 | Birim testleri, kilit dosyasından kurulum ve gerçek modellerle (small, turbo, large-v3) işlemcide çeviri |
| Windows x64, Linux x64, macOS arm64; Python 3.11 | CI'da birim testleri |
| Windows x64, Linux x64, macOS arm64; Python 3.11, 3.12, 3.13 | CI'da kilit dosyasından kurulum ve kurulan ortamla bir ses dosyasını çözme |

Gerçek modelle çeviri yalnız Windows'ta denendi. Diğer bileşimler aynı sabit paketleri kurar,
ancak modelle çalıştırılmaları test edilmedi.

## Modeller

| Model | İndirme | Not |
|---|---|---|
| tiny | 78,2 MB | |
| base | 147,9 MB | |
| small | 486,2 MB | |
| medium | 1,53 GB | |
| turbo | 1,62 GB | Varsayılan. large-v3-turbo |
| large-v3 | 3,09 GB | |

Boyutlar kesindir: her model tek bir Hugging Face commit'ine sabitlenmiştir. Gerçek bir kayıttaki
hız ve bellek [Performans](#performans) bölümündedir.

## Performans

01:13 uzunluğunda bir Türkçe konuşma kaydı, işlemcide (`int8`), AMD Ryzen 7 7800X3D, Windows 11,
faster-whisper 1.2.1:

| Model | Çeviri süresi | RTF | En yüksek RAM |
|---|---|---|---|
| small | 13,3 sn | 0,18 | 726 MB |
| turbo | 17,2 sn | 0,24 | 1.969 MB |
| large-v3 | 46,6 sn | 0,64 | 3.428 MB |

RTF, çeviri süresinin kayıt süresine oranıdır; 1'in altı gerçek zamandan hızlı demektir. Süreler
modelin yüklenmesini (1–6 sn) içermez. Tek kayıt, tek makine: sizin sonuçlarınız farklı olur. Ölçüm
koşullarının tamamı [docs/benchmarks.md](docs/benchmarks.md) dosyasındadır.

## Ekran kartı

`--device auto`, CTranslate2 NVIDIA ekran kartında çalışabiliyorsa onu kullanır; çalışamazsa
işlemciye geçer ve bunu başlık satırında söyler. CTranslate2, CUDA 12 cuBLAS kütüphanesini ve
cuDNN 9'u ister (faster-whisper README). Windows'ta CTranslate2 paketi cuDNN'i içerir ama
cuBLAS'ı içermez; `cublas64_12.dll` bir NVIDIA CUDA 12 kurulumundan gelmelidir.

Ekran kartıyla çeviri **test edilmedi**. Windows'ta bir RTX 5070 Ti üzerinde denendi;
`cublas64_12.dll` olmadan CTranslate2 "Library cublas64_12.dll is not found" hatasıyla durdu ve
eklenti tasarlandığı gibi işlemciye geçti.

## Gizlilik ve güvenlik

| Kural | Nasıl sağlanır |
|---|---|
| Ses bilgisayarınızda kalır | Çeviri kodu ağa çıkmaz. Bir test Python'un ağ çağrılarını engeller ve çeviri yine çalışır. |
| Kurulumdan sonra çevrimdışı | Modeller yerel klasörden yüklenir. Çeviri sırasında `HF_HUB_OFFLINE=1` ayarlıdır. |
| Telemetri yok | `HF_HUB_DISABLE_TELEMETRY=1`. |
| Çıktıda dosya adı ve yol yok | Çıktıda ve hata mesajlarında bulunmaz (`tests/test_privacy.py`). |
| Sabit tedarik zinciri | Paketler yalnız `requirements.lock` dosyasından, SHA-256 karmalarıyla kurulur. Modeller commit'e sabittir. |
| Kendiliğinden çalışmaz | `disable-model-invocation: true`. Kurulum `--yes` olmadan hiçbir şey kurmaz. |
| Geçici dosya yok | `--out` verilmezse diske hiçbir şey yazılmaz. |

Ses kaydı bilgisayarınızdan çıkmaz. Metin ise farklıdır: Claude size yanıt vermek için onu okur;
bu yüzden metin ve dosyanın yolunu içeren komut satırı, Claude'un okuduğu her metin gibi,
Claude Code konuşmasının bir parçası olur.

Ağı kullanan tek adım kurulumdur: paketler PyPI'den, model Hugging Face'ten iner. Bir güvenlik
açığı bildirmek için [SECURITY.md](SECURITY.md) dosyasına bakın.

## Dosyalar nerede durur

Eklentinin kurduğu her şey veri klasöründedir: `~/.claude/plugins/data/<eklenti kimliği>/`.
Ortam `venv/`, modeller `models/<ad>/` altındadır. Claude Code varsayılan olarak bu klasörü,
eklentiyi kurulu olduğu son yerden kaldırdığınızda siler (Claude Code belgeleri, plugins
reference). pip ve Hugging Face, kullanıcı klasörünüzde olağan indirme önbelleklerini ve
kayıtlarını tutabilir.

## Sorun giderme

| Sorun | Ne yapmalı |
|---|---|
| Çıkış kodu 3 (ortam kurulu değil) | Kurulumu Claude'a yaptırın ya da `setup_env.py env` çalıştırın (reference.md). |
| Çıkış kodu 4 (model inmemiş) | `setup_env.py model <ad>` çalıştırın. |
| Çıkış kodu 5 (ses okunamadı) | Dosyanın çaldığını denetleyin; WAV ya da MP3'e çevirin. |
| Çıkış kodu 6 (cihaz yok) | `--device cpu` kullanın ya da CUDA 12 cuBLAS kurun (bkz. Ekran kartı). |
| Uzun kayıt kesildi | `--out <klasör>` kullanın; Claude dosyayı okur. |
| Çeviri komutu için izin soruluyor | Claude komutu PowerShell ile çalıştırmış ya da yanına başka bir komut eklemiştir. Bir kez izin verin ya da Claude'dan komutu Bash aracıyla, tek başına çalıştırmasını isteyin. |
| Yanlış dil | `--language` verin, ör. `--language tr`. |
| `TypeError: open() got an unexpected keyword argument 'metadata_errors'` | 1.0.2'de düzeltildi (Python 3.12 ve 3.13). Eklentiyi güncelleyin, sonra ortam kurulumunu yeniden çalıştırın; modeller silinmez. |

## Geliştirme

Komutlar ve bağımlılıkların güncellenmesi [README.md](README.md#development) dosyasında
(İngilizce) anlatılır.

## Lisans ve teşekkür

MIT, bkz. [LICENSE](LICENSE).

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT),
[CTranslate2](https://github.com/OpenNMT/CTranslate2) (MIT),
[PyAV](https://github.com/PyAV-Org/PyAV) (BSD-3-Clause) ve OpenAI'ın
[Whisper](https://github.com/openai/whisper) modelleri (MIT) üzerine kuruludur. Modeller,
Hugging Face'te Systran'ın ve turbo için dropbox-dash'in yayımladığı CTranslate2 dönüşümleridir.
