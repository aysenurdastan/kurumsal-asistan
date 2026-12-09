# 🛡️ Akıllı Kurumsal Destek ve Görsel Arıza Çözüm Asistanı (v4)

Her kurumun kendi kullanıcılarıyla, **kendi şifreli bilgi bankasıyla** çalıştığı, kurumlar arası veri erişiminin kriptografik olarak engellendiği, token dostu bir BT/operasyon destek asistanı. Çalışan sorunu metin veya ekran görüntüsüyle bildirir; sistem yalnızca kendi kurumunun kılavuzuna dayanarak çözüm önerir, çözülmezse kaydı görseliyle birlikte uzmana aktarır.

## Hızlı başlangıç (geliştirme)
Kolay yol: Windows için `baslat.bat`, Linux/Mac için `./baslat.sh` (kurulum + başlatma). Elle kurulum:
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                     # Windows: copy .env.example .env
# .env içinde DEBUG=true yapın (demo kurum) ve GEMINI_API_KEY ekleyin (opsiyonel)
pytest -q                                                # 60+ test yeşil olmalı
streamlit run app.py
```
DEBUG modunda `DEMO-KURUM` / `calisan1`, `uzman1`, `yonetici1` / parola `Demo1234`. **Canlıda `DEBUG=false`.**

## Canlıya alma
1. `python scripts/generate_master_key.py` → çıktıyı gizli yöneticisine/`.env` içine `MASTER_ENCRYPTION_KEYS` olarak koyun, **veritabanından ayrı yedekleyin**.
2. `docker compose up -d --build` (veritabanı `asistan_data` volume'unda kalıcıdır; **volume'suz `docker run` yapmayın**).
3. TLS sonlandıran bir ters vekil (Caddy/Nginx) arkasında yayınlayın.
4. Yeni müşteri kurum: `python scripts/create_invite.py` ile tek kullanımlık kod üretip müşteriye iletin; müşteri "Davet Koduyla Yeni Kurum Oluştur" sekmesinden kendi yöneticisini oluşturur.
5. Kurum yöneticisi panelden kendi Gemini API anahtarını, günlük kotasını ve (opsiyonel) Slack/Teams webhook'unu tanımlar.
6. KVKK metnini (`docs/KVKK_AYDINLATMA_TASLAGI.md`) hukuk danışmanınıza onaylatın.

## Özellikler
- **İzolasyon:** kurum başı veri anahtarı (DEK) + ana anahtar (KEK) sarmalama, FTS5 kör indeks, RBAC (backend), kurumlar arası erişim testleri.
- **Token dostu AI:** Türkçe normalizasyon + stopword + kök eşleme, eşik altında LLM çağrılmaz, şifreli TTL'li önbellek, `thinking_budget=0`, JSON şema, giriş uzunluğu tavanı, kurum günlük kotası + kullanıcı saatlik limiti, token/önbellek raporu.
- **Görsel-only akış:** görselden ucuz metin çıkarımı → kılavuzda ara → eşleşirse tek yapılandırılmış çağrı; eşleşmezse LLM'e gitmeden uzmana yönlendir.
- **Görsel gizlilik:** EXIF temizliği + yön düzeltme, içerik doğrulama, geri döndürülemez siyah kutu (üst/alt şerit + serbest dikdörtgen).
- **Ticket yaşam döngüsü:** şifreli görsel ekleme, atama, yorum, durum, webhook bildirimi, uzman çözümünün **yönetici onayıyla** bilgi bankasına eklenmesi, 👍/👎 geri bildirim (👎 önbelleği siler).
- **Bilgi bankası:** PDF/DOCX (başlık ve tablo korunur)/TXT/MD, sürümleme (yeniden yükleme eski sürümü değiştirir), silme.
- **Yönetim:** kullanıcı ekleme/rol/pasifleştirme, kilit açma, parola sıfırlama, KVKK silme (anonimleştirme), denetim kayıtları, KPI + CSV dışa aktarma.
- **Güvenlik:** scrypt, kilitleme, oturum yeniden doğrulama + zaman aşımı, XSS/Markdown/prompt injection temizliği, SSRF korumalı webhook.

Ayrıntı: `docs/GUVENLIK_MIMARISI.md` • Faz planı: `FAZ_PLANI_VE_ANTIGRAVITY_PROMPTLARI.md`

## Proje yapısı
```
app.py                      Yönlendirme, oturum yeniden doğrulama, rol sekmeleri
core/                       config, database(şema), security(kripto, parola, tokenizer, görsel)
repositories/platform_repo  davet kodu, kurum kaydı, giriş, demo veri, bakım görevleri
repositories/tenant_repo    kuruma özel + rol kontrollü tüm veri erişimi
services/                   ai_service, rag_service, notify_service
ui/                         assistant / tickets / knowledge / analytics / auth görünümleri
scripts/                    master key üretimi, davet kodu, anahtar rotasyonu, yedek
tests/                      izolasyon, kimlik, RAG, AI akışı, bildirim, arayüz duman testleri
```

## Bilinen sınırlar ve yol haritası
SQLite tek sunucu içindir; çok sunuculu ölçek için PostgreSQL + RLS, kurumsal SSO (Azure AD/Google Workspace), e-posta bildirimi, taranmış PDF için OCR ve gerçek SaaS arayüzü için FastAPI + React/Next.js sonraki adımlardır. Streamlit'te IP bazlı hız sınırı yoktur; ters vekil katmanında ekleyin.
