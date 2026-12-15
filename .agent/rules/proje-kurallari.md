# Antigravity IDE Geliştirme, Güvenlik ve Mimari Kuralları (v4)

1. **Modüler Mimari:** Kod `core/`, `repositories/`, `services/`, `ui/` ve `tests/` katmanlarına bölünmüştür. `app.py` yalnızca yönlendirme yapar.
2. **Kurum İzolasyonu ve Envelope Encryption:**
   - Her kurumun kendi veri anahtarı (DEK) vardır; ana anahtar (KEK / MultiFernet) yalnızca kurum anahtarlarını şifreler.
   - Veritabanındaki tüm hassas metinler (bilgi bankası, ticket özeti/notu/çözümü, görseller, cache, kurum API anahtarı) kurumun kendi anahtarıyla şifrelenir.
   - Bilgi bankası araması düz metin saklamaz; `HMAC-SHA256` tabanlı kör indeks (blind-index) tokenları üzerinden FTS5 ile yapılır.
3. **Backend Yetkilendirme (RBAC):** Rol kontrolleri yalnızca arayüzde değil, doğrudan `TenantRepository` içinde zorunlu kılınır. `Çalışan` yalnızca kendi kayıtlarını görebilir.
4. **XSS ve Prompt Injection Koruması:** HTML içine gömülen tüm dinamik metinler (`org_name`, `full_name`, AI çıktısı) `html.escape()` ile temizlenir.
5. **Token Dostu AI ve Türkçe RAG:**
   - Türkçe karakter normalizasyonu (`İ`->`i`, `I`->`ı`) ve 5 harflik önek (stem) kullanılır.
   - Eşik değerin altında kalan sorgularda LLM çağrılmaz.
   - `thinking_budget=0`, `response_mime_type="application/json"` ve `system_instruction` kullanılır; token kullanımı (`usage_metadata`) kaydedilir.
6. **Görsel Gizlilik:** `ImageOps.exif_transpose` sonrası EXIF temizlenir, magic bytes doğrulanır, geri döndürülemez **siyah kutu** sansür uygulanır.
7. **Test ve Doğrulama:** Her değişiklik sonrası `pytest -q` çalıştırılarak izolasyon ve güvenlik testleri doğrulanır.
8. **Davet kodu ve oturum:** Kurum kaydı yalnızca tek kullanımlık, süreli, hash'li davet koduyla yapılır (`scripts/create_invite.py`). Oturum her çalıştırmada DB'den yeniden doğrulanır; rol/aktiflik değişikliği anında etkilidir.
9. **Parola:** scrypt (N=2^16, r=8, p=2), parametreler hash içinde saklanır; eski hash girişte otomatik yükseltilir.
10. **Ticket durumu:** Kullanıcı "çözüldü" dediyse durum her zaman `Çözüldü`; `resolved_by_ai` yalnızca gerçek YZ cevabı için 1 olur (fallback KPI'yı şişirmez).
11. **Token disiplini:** Eşleşme yoksa LLM çağrılmaz; görsel-only akışta önce ucuz metin çıkarımı yapılır; her çağrı (başarısız dahil) kayda geçer.
12. **Her kural değişikliğinde** `pytest -q` yeşil olmalıdır; yeni özellik = yeni test.
- Bir fazın testleri (`pytest`) geçtiğinde kök dizindeki `README.md` dosyasında ilgili fazın `[ ]` işaretini otomatik `[x]` yap.