# Akıllı Kurumsal Destek ve Görsel Arıza Çözüm Asistanı

Kurumların teknik destek, doküman tabanlı bilgi erişimi (RAG), talep (ticket) takibi ve görsel arıza çözüm süreçlerini tek merkezden yönetmesi için geliştirilen, çok kiracılı (multi-tenant) ve katmanlı güvenliğe sahip yapay zekâ destekli kurumsal asistan uygulaması.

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
├── belgeler/                    # Proje yol haritası ve Gantt şeması (PDF)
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
git clone [https://github.com/aysenurdastan/kurumsal-asistan.git](https://github.com/aysenurdastan/kurumsal-asistan.git)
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

## Testleri Çalıştırma

`akilli-kurumsal-asistan` dizininde tüm test paketini çalıştırmak için:

```bash
pytest -q
```

## Dokümantasyon

- `belgeler/` — Proje yol haritası ve Gantt şeması
- `akilli-kurumsal-asistan/docs/GUVENLIK_MIMARISI.md` — Güvenlik mimarisi
- `akilli-kurumsal-asistan/docs/KVKK_AYDINLATMA_TASLAGI.md` — KVKK aydınlatma taslağı

## Geliştirici

- **Ayşenur Daştan** — [GitHub](https://github.com/aysenurdastan)
