# Faz Planı ve Antigravity Prompt Seti (v4)

Kullanım: Her fazı **ayrı bir oturumda** çalıştırın; ajana yalnızca ilgili katmanın dosyalarını okutun (token tasarrufu). Faz bitince `pytest -q` yeşil olmalıdır. `.antigravity/rules.md` (ve `.agent/rules/`) kuralları her fazda geçerlidir — Antigravity'nin kural/workflow klasörünü okuduğunu güncel dokümandan doğrulayın.

| Faz | Durum | Katman | Kabul kriteri (test) |
|---|---|---|---|
| 0 İskelet ve yapılandırma | ✅ | core/config, database | Şema oluşur, v3 DB'si sütun eklenerek yükseltilir |
| 1 Kripto ve izolasyon | ✅ | core/security, tenant_repo | DB dump'ında düz metin yok; kurumlar arası okuma/yazma engelli (`test_tenant_isolation`) |
| 2 Kimlik ve oturum | ✅ | platform_repo, app.py | Davet kodu tek kullanımlık, kilit, rehash, oturum yeniden doğrulama (`test_auth_and_sessions`) |
| 3 RAG | ✅ | rag_service, tenant_repo | Kısa/uzun sorgu eşiği geçer, alakasız geçmez, yeniden yüklemede sürüm değişir (`test_rag_and_knowledge`) |
| 4 AI motoru | ✅ | ai_service | Eşleşme yoksa LLM yok, görsel-only akış, önbellek, kota, fallback (`test_ai_flow`) |
| 5 Ticket yaşam döngüsü | ✅ | tenant_repo, ui | Çözüldü≠Açık hatası yok, atama/yorum/görsel, onaylı bilgi bankası |
| 6 Arayüz | ✅ | ui/ | Rol sekmeleri, XSS kaçışı, AppTest duman testleri (`test_ui_smoke`) |
| 7 KVKK ve operasyon | ✅ | docs, scripts | Anonimleştirme, rotasyon, yedek, Docker volume, CI |
| 8 Ölçek ve SaaS (sıradaki) | ⏳ | — | Aşağıdaki promptlar |

## Sıradaki fazlar için hazır promptlar

**Faz 8A — PostgreSQL + Row-Level Security**
> `repositories/` katmanını değiştirmeden `core/database.py` içine PostgreSQL desteği ekle (psycopg). Her tabloda `org_id` için RLS politikası yaz, bağlantıda `SET app.org_id` kullan. `tests/test_tenant_isolation.py` her iki motorda da geçmeli. Kapsam dışı: arayüz.

**Faz 8B — Kurumsal SSO (OIDC)**
> `repositories/platform_repo.py` içine kurum başı OIDC yapılandırması ekle (Azure AD / Google Workspace). Parola girişi opsiyonel kalsın. İlk girişte kullanıcı rolü `Çalışan` olarak oluşsun. Testler: sahte OIDC sağlayıcısıyla başarı ve başarısızlık.

**Faz 8C — OCR ve çoklu görsel**
> `ai_service._extract_image_text` yanına yerel OCR (pytesseract) seçeneği ekle; OCR sonucu yeterliyse görsel LLM'e hiç gönderilmesin. Test: iki görsel, birisi kılavuzla eşleşir.

**Faz 8D — E-posta bildirimi ve SLA**
> `services/notify_service.py` içine SMTP bildirimi ekle; `tickets` tablosuna `due_at` ekle; önceliğe göre SLA süreleri `.env`'den gelsin; süresi geçen kayıtları uzman kuyruğunda kırmızı göster. Test: süre hesaplama ve bildirim çağrısı (SMTP sahte).

**Faz 8E — Arayüz taşıma (FastAPI + React)**
> Mevcut `repositories/` ve `services/` katmanını değiştirmeden FastAPI uç noktaları yaz (JWT, kurum bilgisi token içinde). Streamlit arayüzü referans alınarak Next.js istemcisini oluştur. Her uç nokta için kurumlar arası erişim testi ekle.

## Genel prompt şablonu (token dostu)
> Yalnızca `<katman>` klasörünü ve `tests/test_<konu>.py` dosyasını oku. Önce başarısız test yaz, sonra uygula. Kapsam dışına çıkma. Bitince `pytest -q` çıktısını ve değiştirdiğin dosya listesini ver.
