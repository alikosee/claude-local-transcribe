# local-transcribe 1.0.0 — Uygulama Planı

> **Ajanlar için:** GEREKLİ ALT SKILL: Bu planı görev görev uygulamak için superpowers:subagent-driven-development
> (önerilen) ya da superpowers:executing-plans kullanın. Adımlar `- [ ]` onay kutusuyla izlenir.

**Amaç:** Bir ses dosyasını bu bilgisayarda, kurulumdan sonra çevrimdışı olarak faster-whisper ile yazıya çeviren
`/transcribe` skill'ini, herkese açık yayın kalitesinde bir Claude Code eklentisi olarak teslim etmek.

**Mimari:** Eklenti tek bir skill içerir. SKILL.md, Claude'a ayrı bir sanal ortamın Python'uyla
`scripts/transcribe.py` betiğini çalıştırmasını söyler. Betik yalnız standart kütüphane ve faster-whisper kullanır;
faster-whisper'a ince bir arka uç (`Backend`) üzerinden erişir, böylece birim testleri modelsiz çalışır. Kurulum
(`scripts/setup_env.py`) sanal ortamı yalnız karmalı kilit dosyasından kurar ve modelleri sabit commit karmasıyla
indirir.

**Teknoloji:** Python 3.11 (3.12 ve 3.13 kilit kurulumuyla CI'da), faster-whisper 1.2.1, CTranslate2, PyAV,
huggingface_hub; geliştirme: pytest 9.2.0, ruff 0.17.7, uv 0.11.17 (bu bilgisayarda kurulu); CI: GitHub Actions.

**Tasarım:** [docs/design.md](../design.md). Bu plan tasarımdan türetilmiştir; ikisi birlikte okunur.

---

## 0. Onay bekleyen kararlar (plan onayıyla birlikte)

Araştırma sırasında tasarımla çelişen ya da tasarımın açık bıraktığı üç konu çıktı. Plan önerilen seçeneklerle
yazılmıştır; kullanıcı başka bir seçenek seçerse ilgili satırlar değişir.

| # | Konu | Kanıt | Öneri |
|---|---|---|---|
| P1 | **Eklenti adı.** `claude-local-transcribe` eklenti adı olamaz. | Bu bilgisayarda `claude plugin validate` (2.1.346) denendi: *"Plugin name "claude-local-transcribe" is reserved … A third party's plugin name cannot start with "claude-"…"*. `local-transcribe` adı aynı denemede geçti. | Depo adı `claude-local-transcribe` kalır; eklenti ve mağaza adı `local-transcribe`. Komut `/local-transcribe:transcribe`; başka bir `/transcribe` yoksa kısa `/transcribe` da çalışır (code.claude.com/docs/en/skills, "Plugin skill naming"). |
| P2 | **Intel Mac.** | onnxruntime'ın macOS x86_64 tekerleği 1.24.1'den beri yok; son sürüm 1.23.2 (PyPI JSON, 2026-12-15). CI'nın `macos-26` çalıştırıcısı arm64'tür; Intel Mac test edilemez. | 1.0.0 hedefleri: Windows x64, macOS arm64 (14+), Linux x64. Intel Mac "desteklenmiyor" diye yazılır. |
| P3 | **Python sürümü.** | av'ın son sürümü 19.1.0 ve numpy 2.5.x Python ≥3.12 ister; 3.11 için av 18.1.1 ve numpy 2.4.6 seçilir (PyPI JSON). onnxruntime ≥1.24 Python ≥3.11 ister. Python 3.11'in desteği 2027-10'da biter (devguide.python.org/versions). | Desteklenen aralık 3.11–3.13. Tek bir evrensel kilit dosyası üç sürümü işaretlerle (marker) kapsar. Modelli testler bu bilgisayarda 3.11 ile yapılır; 3.12 ve 3.13 CI'da kilit kurulumu ve birim testleriyle denenir. README bu ayrımı açıkça yazar. |

## 1. Onay gerektiren kurulumlar ve indirmeler

Hiçbiri plan onayıyla kendiliğinden yapılmaz. İlgili görevin başında ne ineceği ve boyutu yeniden yazılır, kullanıcı
"evet" der.

| # | Ne | Nereye | Görev |
|---|---|---|---|
| A1 | pytest 9.2.0, ruff 0.17.7 ve bağımlılıkları (iniconfig, packaging, pluggy, pygments, Windows'ta colorama) | `.venv\` (depo içi, git dışı) | 1 |
| A2 | `uv pip compile`: PyPI'den paket meta verisi okunur; uv önbelleğine dosya inebilir. Kurulum yapılmaz. | uv önbelleği | 1, 5 |
| A3 | faster-whisper 1.2.1 ve bağımlılıkları, kilit dosyasından | `.data\venv\` (git dışı) | 8 |
| A4 | small (≈484 MB), turbo (≈1,62 GB), large-v3 (≈3,09 GB) modelleri, sabit commit karmasıyla | `.data\models\` (git dışı) | 8 |
| A5 | Eklentinin bu bilgisayardaki Claude Code'a yerel mağazadan kurulması ve seçilen varsayılan modelin eklentinin veri klasörüne inmesi | `~/.claude/plugins/data/…` | 10 |

CI'daki kurulumlar GitHub'ın sunucularında olur; bu bilgisayara bir şey kurmaz (K5).

## 2. Global kısıtlar

Her görev bu kısıtları da karşılar.

- Kayıt, metin ve dosya adı bilgisayardan çıkmaz. Çeviri yolunda ağ çağrısı yoktur (§6).
- Çeviri sırasında `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`,
  `HF_HUB_DISABLE_PROGRESS_BARS=1` ayarlanır. Değişkenler `huggingface_hub` içe aktarılmadan **önce** ayarlanır;
  kütüphane onları içe aktarılırken okur (huggingface.co/docs/huggingface_hub, environment variables).
- Standart çıktıda, hata mesajlarında ve `--out` dosyalarında ses dosyasının yolu ya da adı bulunmaz.
- Ayarlar: `vad_filter=True`, `beam_size=5`, `word_timestamps=True` (§5.3).
- Çalışma ortamındaki bağımlılıklar yalnız `requirements.lock` dosyasından, `pip install --require-hashes` ile kurulur.
- Modeller yalnız aşağıdaki sabit commit karmalarından iner (HF API, 2026-12-15):

  | Ad | Depo | Commit |
  |---|---|---|
  | tiny | `Systran/faster-whisper-tiny` | `d90ca5fe260221311c53c58e660288d3deb8d356` |
  | base | `Systran/faster-whisper-base` | `ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66` |
  | small | `Systran/faster-whisper-small` | `536b0662742c02347bc0e980a01041f333bce120` |
  | medium | `Systran/faster-whisper-medium` | `08e178d48790749d25932bbc082711ddcfdfbc4f` |
  | turbo | `dropbox-dash/faster-whisper-large-v3-turbo` | `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf` |
  | large-v3 | `Systran/faster-whisper-large-v3` | `edaa852ec7e145841d8ffdb056a99866b5f0a478` |

  faster-whisper 1.2.1 turbo için `mobiuslabsgmbh/faster-whisper-large-v3-turbo` adresini kullanır; o adres bugün
  307 ile `dropbox-dash/…` adresine yönleniyor. Biz doğrudan kanonik adresi kullanırız.
- İndirilen dosyalar faster-whisper'ın kendi listesiyle aynıdır: `config.json`, `preprocessor_config.json`,
  `model.bin`, `tokenizer.json`, `vocabulary.*` (faster-whisper v1.2.1 `utils.py`, `download_model`).
- Veri kökü (data dir) düzeni: `<data>/venv/` ve `<data>/models/<ad>/`. Eklentide `<data>` = `${CLAUDE_PLUGIN_DATA}`.
  Bu değişken Bash'e ortam değişkeni olarak **geçmez**, yalnız SKILL.md metninde yerine konur
  (code.claude.com/docs/en/plugins-reference, "Environment variables"). Bu yüzden betikler veri kökünü argümanla ya da
  kendi `sys.prefix` değerinden bulur.
- Yeni dosyalar UTF-8 (BOM yok) ve LF. Kod, README.md ve hata mesajları İngilizce.
- Commit yalnız kullanıcı isteyince atılır. Her görevin son adımı bir commit **önerisidir**.

## 3. İnceleme odağı

Tasarımın ima ettiği ama doğrudan test etmediği, kullanıcıyı en çok etkileyebilecek beş durum. Her birinin testi
ilgili göreve eklenmiştir.

1. **Uzun kayıt.** Claude Code'un Bash aracında zaman aşımı ve çıktı kesilmesi olur. SKILL.md uzun kayıtlar için
   en uzun zaman aşımını ya da arka planda çalıştırmayı ve `--out` seçeneğini söyler. Saati aşan süreler
   `H:MM:SS` biçiminde yazılır (Görev 2 ve 7).
2. **Windows konsol kodlaması.** `→`, `⟨`, `·` ve Türkçe harfler cp1252 ya da cp857 çıktıda `UnicodeEncodeError`
   verir. Betik çıktıyı UTF-8'e çevirir (Görev 4).
3. **Boşluklu ve Türkçe karakterli yol.** `Ses Kaydı ğüşiöç.wav` gibi bir dosya hem çalışmalı hem de çıktıya
   sızmamalıdır (Görev 4).
4. **Konuşma yok ya da çok kısa kayıt.** Çıkış kodu 0 olur ve `(no speech detected)` yazılır; JSON'da segment
   listesi boş, SRT dosyası boş olur (Görev 2 ve 4).
5. **Ekran kartı görünüyor ama CUDA kütüphaneleri eksik.** `--device auto` işlemciye düşer ve başlıkta bunu
   söyler; `--device cuda` ise 6 koduyla çıkar (Görev 3).

---

## Dosya haritası

```
.claude-plugin/plugin.json            eklenti bildirimi (Görev 7)
.claude-plugin/marketplace.json       aynı depo mağaza olarak (Görev 7)
skills/transcribe/SKILL.md            Claude için kurallar ve akış (Görev 7)
skills/transcribe/reference.md        seçenekler, çıkış kodları, sorun giderme (Görev 7)
skills/transcribe/scripts/transcribe.py   giriş: ortam değişkenleri, cli.main (Görev 4)
skills/transcribe/scripts/setup_env.py    giriş: install.main (Görev 6)
skills/transcribe/scripts/local_transcribe/
    __init__.py       __version__
    errors.py         ExitCode, TranscribeError, sabit mesajlar (Görev 2)
    transcript.py     Word, Segment, Transcript veri sınıfları (Görev 2)
    render.py         txt / json / srt, düşük güven işareti (Görev 2)
    engine.py         Backend, cihaz seçimi, transcribe_file (Görev 3)
    cli.py            argparse, çıkış kodları, --out, gizlilik (Görev 4)
    models.py         ModelSpec tablosu (Görev 6)
    install.py        env / model / check alt komutları (Görev 6)
requirements.in, requirements.lock, uv.toml        çalışma ortamı kilidi (Görev 5)
requirements-dev.in, requirements-dev.lock         geliştirme araçları (Görev 1)
pyproject.toml        yalnız ruff ve pytest ayarları (Görev 1)
tests/                birim testleri; tests/integration/ modelli testler (Görev 8)
tools/benchmark.py    §4 ölçümleri (Görev 9)
docs/benchmarks.md    ölçüm sonuçları (Görev 9)
.github/workflows/test.yml, lock.yml   CI (Görev 11)
README.md, README.tr.md, CHANGELOG.md, SECURITY.md, LICENSE   (Görev 1 ve 12)
```

Tasarımdan iki sapma vardır; Görev 12'de `docs/design.md` güncellenir:

- Kurulum betiği `scripts/setup.py` yerine `skills/transcribe/scripts/setup_env.py` olur. Böylece model tablosunu
  çeviri koduyla paylaşır ve SKILL.md'de `${CLAUDE_SKILL_DIR}` ile çağrılır. Ad, setuptools'un `setup.py`
  dosyasıyla karışmasın diye değişti.
- Çıkış kodlarına `1 = beklenmeyen iç hata` eklenir.

---

### Görev 1: Geliştirme ortamı ve depo temeli

**Dosyalar:**
- Oluştur: `pyproject.toml`, `requirements-dev.in`, `requirements-dev.lock`, `LICENSE`, `tests/test_smoke.py`,
  `skills/transcribe/scripts/local_transcribe/__init__.py`
- Değiştir: `.gitignore`

**Arayüzler:**
- Üretir: `local_transcribe.__version__ = "0.1.0"`; pytest'in `pythonpath` ayarı `skills/transcribe/scripts`.

- [ ] **Adım 1: A1 ve A2 onayını al.** pytest 9.2.0 ve ruff 0.17.7 ile bağımlılıklarını, `.venv\` klasörünü ve uv'nin
  PyPI meta verisi okumasını kullanıcıya yaz; onay gelmeden devam etme.
- [ ] **Adım 2: `.gitignore` dosyasına ekle:** `.venv/`, `.data/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`.
- [ ] **Adım 3: `requirements-dev.in`** dosyasına `pytest==9.2.0` ve `ruff==0.17.7` yaz. Kilidi üret:
  `uv pip compile requirements-dev.in --universal --python-version 3.11 --generate-hashes --no-python-downloads -o requirements-dev.lock`.
  Beklenen: her paket `==` ile sabit ve `--hash=sha256:` satırları var; colorama `sys_platform == 'win32'`
  (ya da `platform_system == 'Windows'`) işaretiyle geliyor.
- [ ] **Adım 4: Ortamı kur:** `py -3.11 -m venv .venv` ve
  `.venv\Scripts\python -m pip install --require-hashes -r requirements-dev.lock`. Beklenen: hatasız biter.
- [ ] **Adım 5: `pyproject.toml`** dosyasına yalnız araç ayarları yaz (paket tanımı yok):
  `[tool.ruff]` `target-version = "py311"`, `line-length = 100`; `[tool.ruff.lint]` `select = ["E","F","W","I","B","UP"]`;
  `[tool.pytest.ini_options]` `testpaths = ["tests"]`, `pythonpath = ["skills/transcribe/scripts"]`,
  `markers = ["integration: needs the runtime environment and downloaded models"]`,
  `addopts = "-m 'not integration'"`.
- [ ] **Adım 6: Başarısız testi yaz** (`tests/test_smoke.py`):
  ```python
  def test_package_has_version():
      import local_transcribe
      assert local_transcribe.__version__ == "0.1.0"
  ```
- [ ] **Adım 7: Çalıştır, başarısız olduğunu gör:** `.venv\Scripts\python -m pytest`. Beklenen: `ModuleNotFoundError`.
- [ ] **Adım 8: `__init__.py`** dosyasına `__version__ = "0.1.0"` yaz. `LICENSE` dosyasına MIT metnini
  `Copyright (c) 2026 alikosee` satırıyla yaz (K2; kişisel ad kullanılmaz).
- [ ] **Adım 9: Doğrula:** `.venv\Scripts\python -m pytest` geçer; `.venv\Scripts\ruff check .` ve
  `.venv\Scripts\ruff format --check .` temiz çıkar.
- [ ] **Adım 10: Commit öner:** `Geliştirme ortamını ve araç ayarlarını ekle`.

---

### Görev 2: Veri sınıfları, hata kodları ve çıktı biçimleri

**Dosyalar:**
- Oluştur: `local_transcribe/errors.py`, `local_transcribe/transcript.py`, `local_transcribe/render.py`
- Test: `tests/test_render.py`, `tests/conftest.py`

**Arayüzler:**
- Üretir:
  ```python
  # errors.py
  class ExitCode(IntEnum): OK=0; INTERNAL=1; USAGE=2; NO_ENV=3; NO_MODEL=4; BAD_AUDIO=5; NO_DEVICE=6
  class TranscribeError(Exception):
      def __init__(self, code: ExitCode, message: str) -> None  # .code, .message
  # transcript.py (hepsi frozen dataclass)
  Word(start: float, end: float, text: str, probability: float)
  Segment(start: float, end: float, text: str, words: tuple[Word, ...])
  Transcript(language: str, language_probability: float, model: str, device: str, compute_type: str,
             duration: float, elapsed: float, segments: tuple[Segment, ...], fallback: str | None = None)
  # render.py
  format_clock(seconds: float, hours: bool) -> str        # "MM:SS.d" ya da "H:MM:SS.d"
  format_duration(seconds: float) -> str                   # "MM:SS"; 3600 sn ve üstü "H:MM:SS"
  format_srt_time(seconds: float) -> str                   # "HH:MM:SS,mmm"
  mark_low_confidence(segment: Segment, threshold: float) -> str
  render(t: Transcript, fmt: Literal["txt","json","srt"], threshold: float) -> str
  ```
- `tests/conftest.py` → `make_transcript(**overrides) -> Transcript` (iki segmentli örnek, Türkçe sözcükler).

Yuvarlama: `format_clock` saniyeyi `round(seconds * 10)` ondalığa, `format_srt_time` `round(seconds * 1000)`
milisaniyeye çevirir; sonra böler. `hours=True` yalnız `t.duration >= 3600` iken kullanılır.

Düşük güven algoritması (`probability < threshold`): Ardışık düşük güvenli sözcükler tek grupta toplanır. Grubun
ilk sözcüğünün baştaki boşluğu parantezin dışında kalır. Grup `⟨` + sözcüklerin birleşimi (ilk sözcüğün baş boşluğu
atılmış) + `?⟩` olur. Sonuç `strip()` edilir. Sözcük listesi boşsa `segment.text.strip()` döner.

- [ ] **Adım 1: Başarısız testleri yaz** (`tests/test_render.py`):
  ```python
  def test_format_clock():
      assert format_clock(0, hours=False) == "00:00.0"
      assert format_clock(5.24, hours=False) == "00:05.2"
      assert format_clock(65.0, hours=False) == "01:05.0"
      assert format_clock(3725.5, hours=True) == "1:02:05.5"
  def test_format_duration():
      assert format_duration(42.4) == "00:42"
      assert format_duration(3600) == "1:00:00"
  def test_format_srt_time():
      assert format_srt_time(136.612) == "00:02:16,612"
      assert format_srt_time(0) == "00:00:00,000"
  def test_mark_low_confidence_groups_consecutive_words():
      seg = Segment(5.2, 9.8, " Sınır sıfır nokta yirmi iki milimetre.", (
          Word(5.2, 5.6, " Sınır", 0.9), Word(5.6, 6.0, " sıfır", 0.3), Word(6.0, 6.4, " nokta", 0.4),
          Word(6.4, 6.8, " yirmi", 0.2), Word(6.8, 7.2, " iki", 0.1), Word(7.2, 9.8, " milimetre.", 0.95)))
      assert mark_low_confidence(seg, 0.5) == "Sınır ⟨sıfır nokta yirmi iki?⟩ milimetre."
  def test_mark_low_confidence_without_words_uses_text():
      assert mark_low_confidence(Segment(0, 1, " Merhaba.", ()), 0.5) == "Merhaba."
  def test_render_txt_header_and_lines():
      out = render(make_transcript(), "txt", 0.5)
      assert out.splitlines()[0] == ("# language: tr (0.98) · model: large-v3 · device: cpu/int8"
                                     " · audio: 00:42 · elapsed: 00:31")
      assert "[00:00.0 → 00:05.2] Bu değer standart olsun ve ayarlanabilir olsun." in out
  def test_render_txt_no_speech():
      assert render(make_transcript(segments=()), "txt", 0.5).splitlines()[1] == "(no speech detected)"
  def test_render_txt_fallback_note():
      out = render(make_transcript(fallback="cuda unavailable"), "txt", 0.5)
      assert "device: cpu/int8 (cuda unavailable)" in out.splitlines()[0]
  def test_render_txt_long_audio_uses_hours():
      t = make_transcript(duration=3725.0)
      assert "audio: 1:02:05" in render(t, "txt", 0.5)
  def test_render_json_shape():
      data = json.loads(render(make_transcript(), "json", 0.5))
      assert list(data) == ["language", "language_probability", "model", "device", "compute_type",
                            "fallback", "audio_duration", "elapsed", "segments"]
      assert list(data["segments"][0]) == ["start", "end", "text", "words"]
      assert list(data["segments"][0]["words"][0]) == ["start", "end", "word", "probability"]
  def test_render_srt():
      out = render(make_transcript(), "srt", 0.5)
      assert out.startswith("1\n00:00:00,000 --> 00:00:05,200\nBu değer standart olsun ve ayarlanabilir olsun.\n\n2\n")
  def test_render_srt_empty():
      assert render(make_transcript(segments=()), "srt", 0.5) == ""
  ```
- [ ] **Adım 2: Çalıştır, başarısız olduğunu gör.** `.venv\Scripts\python -m pytest tests/test_render.py`.
  Beklenen: `ImportError`.
- [ ] **Adım 3: `errors.py`, `transcript.py`, `render.py`** dosyalarını yukarıdaki imzalarla yaz.
  - Başlık biçimi: `# language: {lang} ({prob:.2f}) · model: {m} · device: {d}/{c}[ ({fallback})] · audio: {dur} · elapsed: {el}`.
  - Satır biçimi: `[{start} → {end}] {text}`.
  - JSON: `json.dumps(..., ensure_ascii=False, indent=2)` ve sondaki `\n`; sayılar 3 ondalığa yuvarlanır.
  - SRT: düşük güven işareti yoktur (altyazıda düz metin). Bloklar boş satırla ayrılır, numaralar 1'den başlar
    (SubRip biçimi, en.wikipedia.org/wiki/SubRip).
  - txt ve SRT sonunda tek `\n` olur; boş SRT boş dizedir.
- [ ] **Adım 4: Testleri ve ruff'ı çalıştır.** Hepsi geçer.
- [ ] **Adım 5: Commit öner:** `Çıktı biçimlerini ve hata kodlarını ekle`.

---

### Görev 3: Çeviri motoru (Backend, cihaz seçimi, hata eşleme)

**Dosyalar:**
- Oluştur: `local_transcribe/engine.py`
- Test: `tests/test_engine.py`; `tests/conftest.py`'ye `FakeBackend` eklenir.

**Arayüzler:**
- Tüketir: Görev 2'deki `Transcript`, `Segment`, `Word`, `ExitCode`, `TranscribeError`.
- Üretir:
  ```python
  class Backend(Protocol):
      def cuda_device_count(self) -> int: ...
      def load_model(self, model_path: str, device: str, compute_type: str) -> Any: ...  # .transcribe(...) faster-whisper gibi
      def is_audio_error(self, exc: BaseException) -> bool: ...
  class FasterWhisperBackend:  # faster_whisper ve ctranslate2'yi yalnız ilk kullanımda içe aktarır;
      ...                      # ImportError → TranscribeError(NO_ENV, NO_ENV_MESSAGE)
  resolve_device(requested: str, cuda_count: int) -> str            # "auto"|"cpu"|"cuda" → "cpu"|"cuda"
  resolve_compute_type(requested: str, device: str) -> str          # "auto" → cpu:"int8", cuda:"float16"
  default_models_dir() -> Path | None    # sanal ortamda (sys.prefix != sys.base_prefix) Path(sys.prefix).parent / "models"
  model_path(models_dir: Path, name: str) -> Path   # config.json ve model.bin yoksa TranscribeError(NO_MODEL)
  transcribe_file(audio: Path, *, model: str, models_dir: Path, language: str | None, device: str,
                  compute_type: str, backend: Backend, clock: Callable[[], float] = time.perf_counter) -> Transcript
  ```
- `FakeBackend(cuda_count=0, fail_on=None, segments=..., info=...)`: faster-whisper'ın `Segment`, `Word` ve
  `TranscriptionInfo` alanlarını taşıyan `SimpleNamespace` nesneleri döndürür; `load_model` ve `transcribe`
  çağrılarını kaydeder.

Davranış (faster-whisper v1.2.1 kaynağına göre: ses çözme, VAD ve dil tespiti `transcribe()` çağrısında yapılır;
segmentler üreteçtir ve asıl çeviri yineleme sırasında olur):

- `audio.is_file()` değilse `TranscribeError(BAD_AUDIO)`.
- Model `str(model_path(...))` ile yerel klasörden yüklenir; hub kullanılmaz.
- `model.transcribe(str(audio), language=language, beam_size=5, vad_filter=True, word_timestamps=True)`;
  segmentler hemen listeye toplanır.
- `backend.is_audio_error(exc)` doğruysa `BAD_AUDIO`. Gerçek arka uçta bu, `FileNotFoundError` ve
  `av.error.FFmpegError` demektir (PyAV `error.pyi`: `InvalidDataError(FFmpegError, ValueError)`). `language`
  verilmişken çıkan diğer `ValueError` hataları `USAGE` olur.
- `device="auto"` çözümü `cuda` olur ve yükleme ya da yineleme `RuntimeError` verirse, iş baştan `cpu` ve `int8` ile
  yapılır; `Transcript.fallback = "cuda unavailable"` olur. `device="cuda"` istenmişken `cuda_count == 0` ya da
  `RuntimeError` çıkarsa `TranscribeError(NO_DEVICE)`.
- `elapsed`, model yüklemeden son segmente kadar geçen süredir.
- Hiçbir mesaj `str(exc)` içermez; PyAV mesajları dosya yolunu içerebilir.

- [ ] **Adım 1: Başarısız testleri yaz** (`tests/test_engine.py`):
  ```python
  def test_resolve_device():
      assert resolve_device("auto", 0) == "cpu"
      assert resolve_device("auto", 1) == "cuda"
      assert resolve_device("cpu", 1) == "cpu"
  def test_resolve_device_cuda_missing_raises():
      with pytest.raises(TranscribeError) as e: resolve_device("cuda", 0)
      assert e.value.code is ExitCode.NO_DEVICE
  def test_resolve_compute_type():
      assert resolve_compute_type("auto", "cpu") == "int8"
      assert resolve_compute_type("auto", "cuda") == "float16"
      assert resolve_compute_type("float32", "cpu") == "float32"
  def test_model_path_missing(tmp_path):  # code NO_MODEL; message has no tmp_path
  def test_transcribe_file_maps_fields(tmp_path, fake_audio):  # Word.text == fw word.word; language, duration copied
  def test_transcribe_file_passes_fixed_options(...):  # beam_size=5, vad_filter=True, word_timestamps=True
  def test_auto_falls_back_to_cpu_on_cuda_runtime_error(...):
      t = transcribe_file(..., device="auto", compute_type="auto", backend=FakeBackend(cuda_count=1, fail_on="cuda"))
      assert (t.device, t.compute_type, t.fallback) == ("cpu", "int8", "cuda unavailable")
  def test_explicit_cuda_runtime_error_is_no_device(...):  # ExitCode.NO_DEVICE
  def test_audio_error_maps_to_bad_audio_without_path(...):
      # FakeBackend raises an audio error whose message contains the full path
      assert e.value.code is ExitCode.BAD_AUDIO and str(audio) not in e.value.message and audio.name not in e.value.message
  def test_missing_audio_file_is_bad_audio(tmp_path):
  def test_default_models_dir_outside_venv_is_none(monkeypatch):  # sys.prefix == sys.base_prefix → None
  def test_default_models_dir_in_venv(monkeypatch, tmp_path):  # sys.prefix=tmp/venv → tmp/models
  def test_engine_module_does_not_import_faster_whisper():
      import local_transcribe.engine  # noqa
      assert "faster_whisper" not in sys.modules
  ```
- [ ] **Adım 2: Çalıştır, başarısız olduğunu gör.**
- [ ] **Adım 3: `engine.py`** dosyasını imzalara ve davranış listesine göre yaz.
- [ ] **Adım 4: Testleri ve ruff'ı çalıştır.** Hepsi geçer.
- [ ] **Adım 5: Commit öner:** `Çeviri motorunu ve cihaz seçimini ekle`.

---

### Görev 4: Komut satırı, giriş betiği ve gizlilik

**Dosyalar:**
- Oluştur: `local_transcribe/cli.py`, `skills/transcribe/scripts/transcribe.py`
- Test: `tests/test_cli.py`, `tests/test_privacy.py`

**Arayüzler:**
- Tüketir: Görev 2'deki `render`, `ExitCode`, `TranscribeError`; Görev 3'teki `transcribe_file`,
  `default_models_dir`, `FasterWhisperBackend`.
- Üretir:
  ```python
  OFFLINE_ENV: dict[str, str]   # Global kısıtlardaki dört değişken, "1"
  build_parser() -> argparse.ArgumentParser
  main(argv: Sequence[str] | None = None, *, backend: Backend | None = None,
       stdout: TextIO | None = None, stderr: TextIO | None = None) -> int
  ```
- `transcribe.py`: `os.environ.update(OFFLINE_ENV)` yapar, sonra `sys.exit(cli.main())` çağırır. Kendi klasörünü
  `sys.path` listesine ekler; böylece hangi çalışma klasöründen çağrılırsa çağrılsın çalışır.

Seçenekler §5.3'teki gibidir. Farklar şunlardır:

- `--model` varsayılanı Görev 9'a kadar `small`dır; K3'te seçilen modelle değişir.
- `--models-dir` verilmezse `default_models_dir()` kullanılır; o da `None` dönerse USAGE.
- `--language auto` → `None`.
- `--low-confidence` 0 ile 1 arasında değilse USAGE.

Ayrıca:

- `argparse` hatalarında mesajdaki her argüman değeri `<arg>` ile değiştirilir: `ArgumentParser.error` ezilir ve
  çıkış kodu 2 olur.
- `stdout` ve `stderr` `reconfigure(encoding="utf-8")` ile UTF-8 yapılır.
- `--out DIR` verilirse dosya `DIR/<ses dosyasının kökü>.<biçim>` olarak yazılır. Dosya varsa USAGE ile çıkılır;
  standart çıktıya yalnız `wrote: 1 {fmt} file to the output directory` yazılır.
- `TranscribeError` mesajı stderr'e `error: ...` olarak yazılır ve kodu döner. Diğer istisnalar stderr'e
  `error: unexpected internal error ({type(exc).__name__})` yazar ve 1 döner; iz kaydı (traceback) basılmaz.

- [ ] **Adım 1: Başarısız testleri yaz.**
  - `tests/test_cli.py`:
    - `test_default_output_is_txt_on_stdout`
    - `test_language_auto_passes_none`
    - `test_low_confidence_out_of_range_is_usage` (dönüş 2)
    - `test_unknown_model_choice_is_usage`
    - `test_out_writes_file_and_reports_without_path`
    - `test_out_refuses_overwrite` (dönüş 2)
    - `test_exit_codes_from_engine_errors`: 3, 4, 5 ve 6 için parametreli
    - `test_unexpected_exception_returns_1_without_traceback`
    - `test_no_speech_prints_marker_and_returns_0`
    - `test_stdout_cp1252_does_not_crash`: `io.TextIOWrapper(io.BytesIO(), encoding="cp1252")` verilir; çıktı
      `→` ve `ğ` içerir; dönüş 0
    - `test_offline_env_constants`: dört anahtar `"1"`
  - `tests/test_privacy.py`: Ses dosyası `tmp_path / "Gizli Klasör" / "Ses Kaydı ğüşiöç-7f3a.wav"` olur.
    Başarı, `--out`, BAD_AUDIO, NO_MODEL, USAGE (yanlış `--format`) ve beklenmeyen istisna durumlarının her birinde
    stdout, stderr ve yazılan dosya taranır. Ne tam yol ne `Ses Kaydı` ne `7f3a` ne `Gizli Klasör` geçer.
  - `test_main_makes_no_network_calls`: `socket.socket.connect`, `socket.create_connection` ve
    `socket.getaddrinfo` `RuntimeError` verecek biçimde yamanır; `FakeBackend` ile `main` 0 döner.
- [ ] **Adım 2: Çalıştır, başarısız olduğunu gör.**
- [ ] **Adım 3: `cli.py` ve `transcribe.py`** dosyalarını yaz.
- [ ] **Adım 4: Testleri ve ruff'ı çalıştır.** Hepsi geçer.
- [ ] **Adım 5: Commit öner:** `Komut satırını ve gizlilik testlerini ekle`.

---

### Görev 5: Çalışma ortamı kilit dosyası

**Dosyalar:**
- Oluştur: `requirements.in`, `uv.toml`, `requirements.lock`
- Test: `tests/test_lockfile.py`

- [ ] **Adım 1: Başarısız testi yaz** (`tests/test_lockfile.py`):
  - `test_every_requirement_is_pinned_and_hashed`: Her gereksinim `name==version` biçimindedir ve en az bir
    `--hash=sha256:` satırı taşır.
  - `test_faster_whisper_pinned`: `faster-whisper==1.2.1` vardır.
  - `test_no_intel_mac_only_gap`: onnxruntime satırları macOS arm64, win_amd64 ve manylinux x86_64'ü kapsayan
    işaretlerle bulunur.
- [ ] **Adım 2: Çalıştır, başarısız olduğunu gör.**
- [ ] **Adım 3: Dosyaları yaz.**
  - `requirements.in`: `faster-whisper==1.2.1`.
  - `uv.toml`:
    ```toml
    required-environments = [
      "sys_platform == 'win32' and platform_machine == 'AMD64'",
      "sys_platform == 'darwin' and platform_machine == 'arm64'",
      "sys_platform == 'linux' and platform_machine == 'x86_64'",
    ]
    ```
  - Komut (A2 onayıyla):
    `uv pip compile requirements.in --universal --python-version 3.11 --generate-hashes --only-binary :all: --no-python-downloads --config-file uv.toml --exclude-newer <çalıştırma anı, RFC 3339> -o requirements.lock`
  - **Yedek yol:** Kurulu uv 0.11.17 `uv pip compile` komutunda `required-environments` ayarını yok sayarsa (çıktıda
    ilgili platformun tekerleği yoksa), `uv lock` ve
    `uv export --format requirements-txt -o requirements.lock` yoluna geçilir. Bu ayarın `uv lock` için geçerli
    olduğu belgede açıkça yazılıdır (docs.astral.sh/uv/concepts/resolution). Hangi yolun kullanıldığı README'nin
    "Updating dependencies" bölümüne yazılır.
- [ ] **Adım 4: Çıktıyı elle denetle.**
  - av ve numpy `python_version` işaretiyle çatallanır (3.11 için av 18.1.1 ve numpy 2.4.x).
  - colorama yalnız Windows işaretiyle gelir.
  - Hiçbir satır `--hash` olmadan durmaz.
- [ ] **Adım 5: Testleri çalıştır.** Hepsi geçer.
- [ ] **Adım 6: Commit öner:** `Karmalı çalışma ortamı kilit dosyasını ekle`.

---

### Görev 6: Kurulum betiği (ortam, model, denetim)

**Dosyalar:**
- Oluştur: `local_transcribe/models.py`, `local_transcribe/install.py`, `skills/transcribe/scripts/setup_env.py`
- Test: `tests/test_models.py`, `tests/test_install.py`

**Arayüzler:**
- Üretir:
  ```python
  # models.py
  @dataclass(frozen=True)
  class ModelSpec: name: str; repo_id: str; revision: str; size_bytes: int   # o commit'teki izinli dosyaların toplamı
  MODELS: dict[str, ModelSpec]       # Global kısıtlar tablosundaki altı model
  ALLOW_PATTERNS: tuple[str, ...]    # ("config.json","preprocessor_config.json","model.bin","tokenizer.json","vocabulary.*")
  # install.py
  main(argv: Sequence[str] | None = None, *, runner: Callable[[list[str]], int] = subprocess.call,
       downloader: Callable[..., str] | None = None, stdout: TextIO | None = None) -> int
  venv_python(data_dir: Path) -> Path   # Windows: venv\Scripts\python.exe, diğerleri: venv/bin/python
  ```
- `size_bytes` değerleri, uygulama sırasında `https://huggingface.co/api/models/<repo>/tree/<revision>` adresinden
  bir kez okunur ve kaynak ile tarih yorumuyla koda yazılır. Bilinenler: model.bin boyutları small 483.546.902,
  turbo 1.617.884.929, large-v3 3.087.284.237 bayt.

Alt komutlar (her birinde `--data-dir DIR` zorunludur):

- **`env [--yes]`:** Sistem Python'uyla çalışır ve yalnız standart kütüphane kullanır. Python 3.11–3.13 dışındaysa
  USAGE ile çıkar. `--yes` yoksa Python sürümünü, hedef klasörü ve kilit dosyasındaki `ad==sürüm` listesini yazar,
  0 döner, hiçbir şey kurmaz. `--yes` ile `venv.create(<data>/venv, with_pip=True)` ve
  `<venv python> -m pip install --require-hashes --only-binary :all: -r <kök>/requirements.lock` çalıştırır.
  Ardından `<venv python> -c "import faster_whisper"` ile denetler. Kök klasör `Path(__file__)` üzerinden bulunur.
- **`model NAME... [--yes]`:** Sanal ortamın Python'uyla çalışır; `huggingface_hub` yoksa NO_ENV.
  - `--yes` yoksa her modelin adını, deposunu, commit'ini ve `size_bytes` değerini (MB olarak) ve toplamı yazar;
    ağa çıkmaz.
  - `--yes` ile `HF_HUB_DISABLE_TELEMETRY=1` ayarlanır ve
    `snapshot_download(repo_id, revision=..., local_dir=<data>/models/<ad>, allow_patterns=ALLOW_PATTERNS)`
    çalıştırılır.
- **`check NAME`:** Sanal ortamda, çevrimdışı değişkenlerle modeli yükler ve 2 saniyelik sessizliği
  (`numpy.zeros(32000, dtype="float32")`) çevirir. `ok: <ad> loaded and ran on <cihaz>` yazar.

- [ ] **Adım 1: Başarısız testleri yaz.**
  - `test_models_table`: altı ad; her `revision` 40 onaltılık hane; turbo `dropbox-dash/faster-whisper-large-v3-turbo`
  - `test_env_dry_run_installs_nothing`: `runner` hiç çağrılmaz; çıktıda `faster-whisper==1.2.1` geçer; dönüş 0
  - `test_env_yes_runs_pip_with_require_hashes`: kaydedilen komutta `--require-hashes` ve `-r`, kilit yolunda
    `requirements.lock` vardır
  - `test_env_rejects_unsupported_python`: `sys.version_info` 3.10 ve 3.14 yapılır; dönüş 2
  - `test_model_dry_run_lists_sizes_without_network`: socket yaması ile; çıktıda `MB` ve toplam vardır
  - `test_model_yes_calls_downloader_with_pinned_revision`
  - `test_unknown_model_name_is_usage`
  - `test_venv_python_path_per_platform`
- [ ] **Adım 2: Çalıştır, başarısız olduğunu gör.**
- [ ] **Adım 3: Kodu yaz.**
- [ ] **Adım 4: Testleri ve ruff'ı çalıştır.** Hepsi geçer.
- [ ] **Adım 5: Commit öner:** `Kurulum betiğini ve model tablosunu ekle`.

---

### Görev 7: Eklenti dosyaları ve SKILL.md

**Dosyalar:**
- Oluştur: `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `skills/transcribe/SKILL.md`,
  `skills/transcribe/reference.md`
- Test: `tests/test_plugin_files.py`

**Bilinen değerler** (code.claude.com/docs: skills, plugins/manifest-reference, plugins/marketplace-reference):

- `plugin.json`:
  - `name: "local-transcribe"`, `version: "0.1.0"`, `description`, `author: {"name": "alikosee", "url": "https://github.com/alikosee"}`
  - `homepage` ve `repository`: `https://github.com/alikosee/claude-local-transcribe`
  - `license: "MIT"`, `keywords`
- `marketplace.json`: `name: "local-transcribe"`, `owner: {"name": "alikosee"}`, `description`,
  `plugins: [{"name": "local-transcribe", "source": "./", "description": ...}]`. Girdi adı bildirimdeki adla aynıdır.
- `SKILL.md` ön bilgisi:
  ```yaml
  name: transcribe
  description: <§5.2'deki metin>
  argument-hint: <audio-file> [--model small|turbo|large-v3] [--language tr|en|auto]
  disable-model-invocation: true
  allowed-tools: Bash("${CLAUDE_PLUGIN_DATA}/venv/Scripts/python.exe" "${CLAUDE_SKILL_DIR}/scripts/transcribe.py" *) Bash("${CLAUDE_PLUGIN_DATA}/venv/bin/python" "${CLAUDE_SKILL_DIR}/scripts/transcribe.py" *)
  license: MIT
  ```
  `allowed-tools` yalnız çeviri komutunu kapsar. Kurulum komutları bilerek dışarıdadır; Claude Code onlar için
  kullanıcıdan ayrıca izin ister.
- SKILL.md gövdesi (150 satırın altında) sırayla şu kuralları içerir:
  1. `$ARGUMENTS` boşsa dosyayı sor.
  2. Sanal ortamın Python'unun ve modelin varlığını denetle. Yoksa önce `setup_env.py env --data-dir "${CLAUDE_PLUGIN_DATA}"`
     ve `model` komutlarını `--yes` olmadan çalıştır. Çıktıyı (ne inecek, boyut) kullanıcıya göster, onay iste;
     onaydan sonra `--yes` ile çalıştır ve `check` ile doğrula.
  3. Çeviriyi Bash aracının en yüksek zaman aşımıyla çalıştır. Uzun kayıtlarda arka planda çalıştır ve kullanıcının
     seçtiği bir `--out` klasörü kullan; aksi halde çıktı kesilebilir. Yolu tırnak içine al.
  4. Çıkış koduna göre ne yapılacağı `reference.md`'dedir.
  5. Yanıtta söyleneni özetle. `⟨…?⟩` işaretli yerleri ayrıca listele ve tahminle doldurma. Dosya yolunu ve adını
     yazma.
- `reference.md`: seçenekler tablosu, çıkış kodları ve her birinde yapılacak iş, model rehberi (boyutlar §3.1'den;
  hız ve RAM Görev 9'dan), sorun giderme.

- [ ] **Adım 1: Başarısız testleri yaz** (`tests/test_plugin_files.py`):
  - `test_plugin_json_fields`: ad, lisans ve sürüm `local_transcribe.__version__` ile aynı
  - `test_marketplace_lists_plugin_with_same_name`
  - `test_skill_frontmatter`: `disable-model-invocation` `true`; `allowed-tools` içinde `transcribe.py` geçer ve
    `setup_env.py` geçmez
  - `test_skill_body_under_150_lines`
  - `test_skill_mentions_privacy_and_uncertainty_rules`: gövde `⟨` karakterini ve dosya yolunu yazmama kuralını içerir
  - YAML, standart kütüphanede olmadığı için ön bilgi basit `anahtar: değer` satırları olarak ayrıştırılır;
    yeni bağımlılık eklenmez.
- [ ] **Adım 2: Çalıştır, başarısız olduğunu gör.**
- [ ] **Adım 3: Dosyaları yaz.**
- [ ] **Adım 4: Doğrula.** Testler geçer; `claude plugin validate . --strict` "Validation passed" der ve 0 döner.
  Mağaza ve eklenti birlikte denetlenir (v2.1.289 ve sonrası).
- [ ] **Adım 5: Commit öner:** `Eklenti bildirimini ve transcribe skill'ini ekle`.

---

### Görev 8: Gerçek kurulum ve modelli testler (bu bilgisayar)

**Dosyalar:**
- Oluştur: `tests/integration/test_transcribe_integration.py`

- [ ] **Adım 1: A3 ve A4 onayını al.** `setup_env.py env --data-dir .data` ve
  `setup_env.py model small turbo large-v3 --data-dir .data` komutlarını `--yes` olmadan çalıştır. Çıktıyı
  kullanıcıya göster; onay gelmeden devam etme.
- [ ] **Adım 2: Kur.** Komutları `--yes` ile çalıştır, sonra `check small` çalıştır. Beklenen:
  `ok: small loaded and ran on cpu`.
- [ ] **Adım 3: Ölç.** `.data\venv` klasörünün disk boyutunu ölç (§4.3). Python 3.12 ile ayrı bir denemeyi
  kullanıcıya öner (§4.5); onaysız yapma.
- [ ] **Adım 4: Testleri yaz.** Testler `integration` işaretlidir. `LT_DATA_DIR` ayarlı değilse ya da Windows dışında
  atlanır.
  - Ses, test sırasında Windows PowerShell 5.1 ile `System.Speech.Synthesis.SpeechSynthesizer` kullanılarak üretilir.
    Biçim açıkça verilir: `SetOutputToWaveFile(path, SpeechAudioFormatInfo(16000, Sixteen, Mono))`. Cümle:
    `"The quick brown fox jumps over the lazy dog."`. Dosya `tmp_path` içinde kalır; depoya girmez.
  - `test_english_sentence_small_cpu`: `small` modeli ve `--language en` ile çalıştırılır; dönüş 0; küçük harfli
    çıktıda `quick`, `brown`, `fox`, `lazy`, `dog` geçer.
  - `test_runs_with_network_blocked`: Aynı komut
    `python -c "import socket, runpy, sys; <connect, create_connection, getaddrinfo RuntimeError verir>; sys.argv=[...]; runpy.run_path(script, run_name='__main__')"`
    ile çalıştırılır. Dönüş 0 olur, sözcükler bulunur.
  - `test_json_and_srt_formats_real_model`: JSON ayrıştırılır; SRT `1\n` ile başlar.
  - `test_corrupt_audio_exit_5`: rastgele baytlardan bir `.wav`; dönüş 5; stderr'de dosya adı yok.
- [ ] **Adım 5: Çalıştır.** `$env:LT_DATA_DIR=".data"; .venv\Scripts\python -m pytest -m integration`. Beklenen:
  hepsi geçer. Geçmeyen olursa superpowers:systematic-debugging ile kök neden bulunur.
- [ ] **Adım 6: Commit öner:** `Modelli bütünleşik testleri ekle`.

---

### Görev 9: Ölçümler ve varsayılan model (K3, §4)

**Dosyalar:**
- Oluştur: `tools/benchmark.py`, `docs/benchmarks.md`
- Değiştir: `local_transcribe/cli.py` (`--model` varsayılanı), `tests/test_cli.py`

**Arayüzler:**
- `tools/benchmark.py AUDIO --data-dir DIR --models small turbo large-v3 --device cpu|cuda --language tr`:
  - Her model için ayrı bir alt süreç çalıştırır; süreyi ve en yüksek belleği ölçer. Windows'ta `ctypes` ile
    `GetProcessMemoryInfo` kullanılır (`PeakWorkingSetSize`); POSIX'te `resource.getrusage(RUSAGE_CHILDREN).ru_maxrss`.
  - `--device cuda` verilirse `nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits` 0,5 saniyede bir
    yoklanır ve en yüksek değer alınır.
  - Çıktı yalnız sayılardır (süre, RAM, VRAM, kaydın süresi). Metin ve dosya adı yazılmaz.

- [ ] **Adım 1: Kayıt seç.** Kullanıcıdan ölçüm için Türkçe bir kayıt seçmesini iste. Kayıt depo dışında kalır.
- [ ] **Adım 2: İşlemcide ölç.** Benchmark'ı `--device cpu` ile üç modelde çalıştır. Her modelin metnini kullanıcıya
  göster; doğruluğu kullanıcı değerlendirir. Metin hiçbir dosyaya yazılmaz.
- [ ] **Adım 3: Ekran kartını dene.** Benchmark'ı `--device cuda` ile çalıştır. CTranslate2 4.9.1 ve sonrası
  Blackwell (sm_120) hedeflerini içerir (CHANGELOG). Kart çalışırsa ölçüm yazılır. CUDA kütüphaneleri eksik olduğu
  için çalışmazsa "denendi, çalışmadı" ve hata türü yazılır; ek bir CUDA paketi kullanıcı onayı olmadan kurulmaz.
- [ ] **Adım 4: Sonuçları yaz.** `docs/benchmarks.md` her satırda makineyi, kaydın süresini, dili, modeli, cihazı,
  hassasiyeti, süreyi ve en yüksek RAM/VRAM'i içerir.
- [ ] **Adım 5: Varsayılanı seç.** Kullanıcı varsayılan modeli seçer. `test_default_model_is_<seçilen>` testi önce
  başarısız olur, sonra `--model` varsayılanı değiştirilir ve test geçer. §10'a K3 sonucu tarihiyle yazılır.
- [ ] **Adım 6: Commit öner:** `Ölçümleri ve varsayılan modeli ekle`.

---

### Görev 10: Uçtan uca deneme (Claude Code içinde)

- [ ] **Adım 1: A5 onayını al.** Ne yapılacağını yaz: yerel mağaza `claude plugin marketplace add D:\GitHub\claude-local-transcribe`,
  sonra `claude plugin install local-transcribe@local-transcribe`, ardından seçilen varsayılan modelin eklentinin
  veri klasörüne inmesi (boyutuyla).
- [ ] **Adım 2: Yeni bir oturumda dene.** `/local-transcribe:transcribe <kayıt>` çalıştırılır. Beklenen akış:
  - Ortam yoksa Claude kurulum önerir ve onay ister.
  - Kurulumdan sonra çeviri yapılır.
  - Yanıtta dosya adı ve yolu geçmez.
  - `⟨…?⟩` yerleri ayrıca listelenir.
- [ ] **Adım 3: İzni denetle.** `allowed-tools` kuralı Windows'ta çeviri komutunu izin sormadan çalıştırdı mı? Sorduysa
  nedenini bul (yol ayıracı ya da tırnak) ve SKILL.md'yi düzelt. Düzelmezse README'ye "ilk çalıştırmada izin sorulur"
  diye yaz.
- [ ] **Adım 4: Kullanıcı onayı.** Kullanıcı kendi Türkçe kaydının metnini onaylar (§11). Kayıt ve metin depoya girmez.
- [ ] **Adım 5: Düzeltmeler.** Bulunan hatalar önce testle yakalanır, sonra düzeltilir. Commit önerilir.

---

### Görev 11: CI (GitHub Actions)

**Dosyalar:**
- Oluştur: `.github/workflows/test.yml`, `.github/workflows/lock.yml`

**Bilinen değerler** (2026-12-15):

- Eylemler tam commit karmasıyla sabitlenir:
  - `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`
  - `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0`
  - `actions/setup-node`: karma uygulama sırasında GitHub sürümler sayfasından okunur ve aynı biçimde yazılır.
- Çalıştırıcılar: `ubuntu-26.04`, `windows-2025`, `macos-26` (arm64). Sürümlü etiketler `-latest` kaymasını önler.
- Her iş akışında `permissions: contents: read` bulunur (docs.github.com, secure-use).
- `python-version: "3.11"`: Windows ve macOS'ta en yüksek yama 3.11.9'dur, bu yüzden yama numarası sabitlenmez.

İşler:

- `test.yml` (`push`, `pull_request`):
  - `lint` (ubuntu): `ruff check` ve `ruff format --check`.
  - `unit`: 3 işletim sistemi × Python 3.11; `requirements-dev.lock` kurulur, `pytest` çalışır.
  - `validate` (ubuntu): `npm install -g @anthropic-ai/claude-code@2.1.346`, sonra
    `claude plugin validate . --strict`.
- `lock.yml` (`requirements.lock` değişince ve `workflow_dispatch`): 3 işletim sistemi × Python {3.11, 3.12, 3.13}.
  Bir sanal ortam kurulur, `pip install --require-hashes --only-binary :all: -r requirements.lock` çalışır, ardından
  `python -c "import faster_whisper, ctranslate2, av, onnxruntime; print(faster_whisper.__version__)"`.
  Model indirilmez.

Maliyet notu: Depo private olduğu sürece GitHub Free hesabın aylık ücretsiz kotası 12 ABD dolarıdır. macOS dakikası
0,062 $, Linux 2 çekirdek 0,006 $ (docs.github.com, Actions billing). Bu yüzden `lock.yml` yalnız kilit değişince
çalışır. Depo herkese açık olunca standart çalıştırıcılar ücretsizdir.

- [ ] **Adım 1: İş akışlarını yaz.**
- [ ] **Adım 2: Yerelde denetle.** YAML'ı Python'un standart kütüphanesiyle ayrıştırmak mümkün değil. Bunun yerine
  `claude plugin validate` ve ruff yerelde geçer; iş akışları push sonrası CI'da denenir.
- [ ] **Adım 3: Push öner.** Push kullanıcı onayıyla yapılır; CI sonucu `gh run list` ve `gh run view` ile okunur.
- [ ] **Adım 4: `validate` işini değerlendir.** İş oturum açma gerektirdiği için başarısız olursa kaldırılır,
  `validate` yerelde yapılır ve README'de bu yazılır.
- [ ] **Adım 5: Rozet ekle.** CI gerçekten yeşilse README'ye CI rozeti eklenir (§8).

---

### Görev 12: Belgeler ve tasarımın güncellenmesi

**Dosyalar:**
- Oluştur: `README.md` (İngilizce), `README.tr.md`, `CHANGELOG.md` (Keep a Changelog biçimi), `SECURITY.md`
- Değiştir: `docs/design.md`, `CLAUDE.md` (aşama ve komutlar)

- [ ] **Adım 1: README.md ve README.tr.md** §8'deki dokuz bölümle yazılır.
  - Kurulum:
    - İki adım: `/plugin marketplace add alikosee/claude-local-transcribe` ve
      `/plugin install local-transcribe@local-transcribe`.
    - Tek adım: `/plugin install local-transcribe --marketplace alikosee/claude-local-transcribe` (v2.1.275 ve
      sonrası).
  - Desteklenen platformlar tablosu P2 ve P3'e göre yazılır ve test edilen ile edilmeyen açıkça ayrılır.
  - Performans tablosu yalnız `docs/benchmarks.md`'den gelir.
- [ ] **Adım 2: SECURITY.md** §6'daki kuralları anlatır. Açık bildirme yolu GitHub "Private vulnerability
  reporting"tir; depo herkese açık olunca kullanıcı bunu ayarlardan açar. Desteklenen sürüm 1.0.x'tir.
- [ ] **Adım 3: `docs/design.md` güncellenir.**
  - P1, P2 ve P3 kararları §10'a yazılır.
  - §5.1 klasör yapısı ve setup betiğinin yeri düzeltilir.
  - Çıkış kodu 1 eklenir.
  - §4'teki ölçülecek değerler ölçüm sonuçlarıyla değiştirilir.
  - §9 tablosundaki boşluklar ölçümle doldurulur.
- [ ] **Adım 4: CLAUDE.md güncellenir.** Aşama "implementation" yapılır; komutlar (test, lint, validate)
  eklenir.
- [ ] **Adım 5: Sürüm ve commit.** Sürüm `1.0.0` yapılır: `__init__.py`, `plugin.json` ve CHANGELOG'da aynı değer
  kullanılır; test bunu denetler. Commit önerilir.

---

### Görev 13: Bağımsız son inceleme ve kabul

- [ ] **Adım 1: Bağımsız inceleme.** Bütün dal superpowers:requesting-code-review ile, yeni bir bağlamla incelenir.
  Bulgular düzeltilir ya da gerekçesiyle `docs/review-1.0.0.md` dosyasına yazılır.
- [ ] **Adım 2: §11 kabul ölçütleri.** Her madde kanıt komutuyla tek tek denetlenir:
  - `claude plugin validate . --strict`
  - `pytest`
  - `pytest -m integration`
  - CI sonucu
  - `git grep` ile gizlilik taraması
  - README'deki her sayının `docs/benchmarks.md`'de karşılığı olması
- [ ] **Adım 3: Etiket öner.** `v1.0.0` etiketi ve push önerilir. Depoyu herkese açık yapmak kullanıcının işidir.
