# Akıllı Kurumsal Destek ve Görsel Arıza Çözüm Asistanı

Kurumların teknik destek, doküman tabanlı bilgi erişimi (RAG), talep (ticket) takibi ve görsel arıza çözüm süreçlerini tek merkezden yönetmesi için geliştirilen, çok kiracılı (multi-tenant) ve katmanlı güvenliğe sahip yapay zekâ destekli kurumsal asistan uygulaması.

## Faz İlerleme Durumu

- [x] **Faz 0 — İskelet ve Yapılandırma:** Proje dizin yapısı, yapılandırma (`core/config.py`), SQLite veritabanı şeması (`core/database.py`) ve test altyapısı (`tests/conftest.py`).
- [x] **Faz 1 — Kripto ve İzolasyon:** Zarf şifreleme, parola politikası (`scrypt`), Türkçe normalizasyon, kör indeksleme (HMAC) ve çok kiracılı veri izolasyonu (`core/security.py`, `repositories/tenant_repo.py` — 66 test geçti).
- [x] **Faz 2 — Kimlik ve Oturum Yönetimi:** Kullanıcı girişi, oturum yönetimi ve platform veri katmanı (`repositories/platform_repo.py`, `app.py`, `scripts/create_invite.py`, `tests/test_auth_and_sessions.py` — 66 test geçti).
- [x] **Faz 3 — RAG ve Bilgi Tabanı:** Kurumsal doküman indeksleme ve bağlamsal arama (`services/rag_service.py`, `docs/ornek_kurumsal_kilavuz.txt`, `tests/test_rag_and_knowledge.py` — 69 test geçti).
- [x] **Faz 4 — AI Motoru:** Yapay zekâ destekli yanıt ve görsel arıza çözüm akışı (`services/ai_service.py`, `tests/test_ai_flow.py` — 72 test geçti).
- [x] **Faz 5 — Ticket Yaşam Döngüsü:** Talep takibi ve bildirim servisi (`services/notify_service.py`, `ui/tickets_view.py`, `tests/test_notify.py`, `tests/test_ticket_lifecycle.py` — 84 test geçti).
- [x] **Faz 6 — Arayüz:** Kimlik, asistan, bilgi tabanı ve analitik ekranları (`ui/`, `tests/test_ui_smoke.py` — 89 test geçti).
- [x] **Faz 7 — KVKK ve Operasyon:** Güvenlik ve KVKK dokümantasyonu, yedekleme/anahtar betikleri, Docker ve CI akışı (`docs/`, `scripts/`, `Dockerfile`, `docker-compose.yml`, `tests/test_kvkk_ops_and_docker.py` — 99 test geçti).

## Temel Özellikler

- **Çok Kiracılı (Multi-Tenant) İzolasyon:** Her kurumun verileri, ayarları ve arama kayıtları kendi kiracı kimliği altında birbirinden izole şekilde tutulur.
- **Katmanlı Güvenlik ve Şifreleme:** Zarf şifreleme (envelope encryption), parola politikası ve `scrypt` parola özetleme, kör indeksleme (HMAC) ile güvenli arama ve anahtar döndürme (key rotation) desteği.
- **Kimlik ve Oturum Yönetimi:** Kullanıcı girişi, davet tabanlı kayıt ve oturum kontrolü.
- **Kurumsal Bilgi Tabanı ve RAG:** Kurum içi kılavuz ve dokümanlardan bağlamsal bilgi erişimi.
- **Yapay Zekâ Destekli Arıza Çözümü:** Metin ve görsel destekli arıza/destek akışları.
- **Talep (Ticket) Yönetimi ve Bildirim:** Destek taleplerinin yaşam döngüsü takibi, bildirim servisi ve analitik görünüm.
- **Operasyon ve KVKK Hazırlığı:** Yedekleme, anahtar üretimi/yenileme betikleri, Docker desteği ile güvenlik ve KVKK dokümantasyonu.

## Depo Yapısı

```text
kurumsal-asistan/
├── akilli-kurumsal-asistan/     # Ana uygulama kaynak kodları
│   ├── app.py                   # Uygulama giriş noktası
│   ├── core/                    # Yapılandırma, veritabanı ve güvenlik (config, database, security)
│   ├── repositories/            # Platform ve kiracı veri erişim katmanı
│   ├── services/                # AI, RAG ve bildirim servisleri
│   ├── ui/                      # Kimlik, asistan, bilgi tabanı, talep ve analitik ekranları
│   ├── scripts/                 # Anahtar üretimi, DEK yenileme, davet ve yedekleme betikleri
│   ├── tests/                   # Birim, izolasyon, oturum, RAG, AI ve arayüz testleri
│   ├── docs/                    # Güvenlik mimarisi, KVKK taslağı ve örnek kılavuz
│   ├── Dockerfile               # Konteyner imaj tanımı
│   └── docker-compose.yml       # Docker Compose yapılandırması
└── fazlar/                      # Geliştirme fazlarına göre ayrılmış modül klasörleri (Faz 0 – Faz 7)
```

## Kullanılan Teknolojiler

- **Dil:** Python 3.11+
- **Veritabanı:** SQLite
- **Güvenlik:** `cryptography` (Fernet), `scrypt`, HMAC
- **Test:** `pytest`
- **Dağıtım / Operasyon:** Docker, Docker Compose, GitHub Actions CI

## Kurulum ve Çalıştırma

### 1. Depoyu klonlayın ve uygulama klasörüne geçin
```bash
git clone https://github.com/aysenurdastan/kurumsal-asistan.git
cd kurumsal-asistan/akilli-kurumsal-asistan
```

### 2. Sanal ortam oluşturun ve bağımlılıkları yükleyin
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
```

### 3. Ortam değişkenlerini hazırlayın
```bash
copy .env.example .env
```
Gerekli anahtarları üretmek için `scripts/generate_master_key.py` betiğini kullanabilir, oluşan değeri `.env` dosyasına ekleyebilirsiniz.

### 4. Uygulamayı başlatın
- **Windows:** `baslat.bat`
- **Linux / macOS:** `./baslat.sh`
- **Docker:** `docker compose up --build`

## Canlı Test ve Değerlendirme Rehberi

Uygulama varsayılan olarak **Demo Modu (`ENABLE_DEMO_MODE=true`)** açık şekilde başlar ve ilk çalıştırmada `DEMO-KURUM` çalışma alanını, `demo_kilavuzlar/` altındaki kurumsal kılavuzları ve örnek destek kayıtlarını otomatik olarak hazırlar.

### Hazır Demo Hesapları (`DEMO-KURUM`)

Giriş ekranının altındaki **"🎓 Değerlendirme / Hızlı Demo Girişi"** kartından **parola yazmadan tek tıkla** ("Yönetici Olarak Dene" veya "Çalışan Olarak Dene") giriş yapabilir ya da aşağıdaki bilgileri kullanabilirsiniz:

| Rol | Kurum Kodu | Kullanıcı Adı | Parola | Yetki Kapsamı |
| :--- | :--- | :--- | :--- | :--- |
| **Yönetici** | `DEMO-KURUM` | `demo-yonetici` | `Demo2026!` | Kılavuz yükleme, onay kuyruğu, personel/AI ayarları, tüm kayıtlar ve KPI raporları |
| **Çalışan** | `DEMO-KURUM` | `demo-calisan` | `Demo2026!` | KVKK sansürlü görsel/metin analizi, uzmana aktarım ve kendi destek kayıtları |

### 5 Adımlık Hızlı Test Akışı

1. **Tek Tıkla Demo Girişi veya Yeni Kurum Açılışı:** Giriş ekranından **"Yönetici Olarak Dene"** butonuna tıklayın (veya **"🏢 Yeni Kurum Kaydı"** sekmesinden davet kodu gerekmeden kendi test kurumunuzu oluşturun). Sayfayı yenilediğinizde (`F5`) oturumunuz URL tabanlı süreli oturum anahtarıyla korunur.
2. **Kurumsal Kılavuzları İnceleme / Yükleme:** **⚙️ Yönetim → 📚 Kurumsal Dokümanlar** sekmesinden hazır yüklenmiş `demo_kilavuzlar/` dokümanlarını görün veya yeni bir `.txt` / `.md` prosedür dosyası yükleyin.
3. **KVKK Siyah Kutu Sansürleme ve AI Analizi:** **🤖 Asistan** sekmesinde bir hata ekran görüntüsü yükleyin, kişisel veri alanlarını **siyah kutu / şerit sansürleme** kaydırıcılarıyla kapatın veya *"VPN bağlantısında Hata 809 alıyorum"* yazarak **Analiz Et** butonuna basın.
4. **Uzmana Aktarım ve Kayıt Takibi:** Analiz sonucunu **"Sorunum Çözüldü"** ile kapatın ya da **"Uzmana Aktar"** butonuyla şifreli destek kaydı oluşturup **🎫 Destek Kayıtları / Kayıtlarım** sekmesinden durumu ve yorumları inceleyin.
5. **Raporlar ve Rol Bazlı Rehber:** **📊 Raporlar** sekmesinden YZ çözüm oranı ve token/önbellek metriklerini kontrol edin; sağdaki **📖 Nasıl Kullanılır?** sekmesinden aktif rolünüze özel adım adım rehberi görüntüleyin.

### GitHub ve Canlı Ortam Kurulum Notları

- **Gizli Anahtarlar ve Veritabanı:** `.env`, `data/*.db` ve `data/.master.key` dosyaları `.gitignore` ile dışlanmıştır; GitHub'a **asla** yüklenmez.
- **Canlı Ortam Değişkenleri (Streamlit Cloud / Docker / VPS):**
  - `MASTER_ENCRYPTION_KEYS`: `python scripts/generate_master_key.py` ile üretilen Fernet anahtarı (zorunlu; veritabanından ayrı yedeklenmelidir).
  - `GEMINI_API_KEY`: Multimodal analiz için Google Gemini API anahtarı (yoksa sistem güvenli ekstraktif kılavuz modunda çalışmaya devam eder).
  - `ENABLE_DEMO_MODE=true`: Değerlendirme ortamında tek tıkla demo girişini aktif tutar (kapalı kurumsal canlı ortamda `false` yapılabilir).
  - `REQUIRE_INVITE_CODE=false`: Kurum yöneticilerinin davet kodu olmadan doğrudan kurum kaydı açabilmesini sağlar (kısıtlı mod için `true` yapılabilir).

## Testleri Çalıştırma

`akilli-kurumsal-asistan` dizininde tüm test paketini çalıştırmak için:

```bash
pytest -q
```

## Dokümantasyon

- `akilli-kurumsal-asistan/docs/GUVENLIK_MIMARISI.md` — Güvenlik mimarisi
- `akilli-kurumsal-asistan/docs/KVKK_AYDINLATMA_TASLAGI.md` — KVKK aydınlatma taslağı

## Geliştirici

- **Ayşenur Daştan** — [GitHub](https://github.com/aysenurdastan)