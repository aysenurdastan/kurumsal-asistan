# Güvenlik Mimarisi ve Tehdit Modeli (v4)

## Veri izolasyonu katmanları
1. **Uygulama katmanı:** Tüm veri erişimi `TenantRepository` üzerinden yapılır; `org_id` oturumdan gelir ve her SQL'de zorunludur. Oturum her çalıştırmada `get_active_user` ile DB'den yeniden doğrulanır.
2. **Kriptografik katman:** Her kurumun kendi veri anahtarı (DEK) vardır. DEK, ana anahtar (KEK, `MASTER_ENCRYPTION_KEYS`) ile sarılıp veritabanında saklanır. Başka kurumun DEK'i olmadan veri okunamaz; veritabanı dosyası sızsa bile KEK olmadan DEK açılamaz.
3. **Kör indeks:** Arama, kelimelerin kurum DEK'iyle HMAC-SHA256 token'ları üzerinden yapılır; düz metin indekste yoktur. *Bilinen ödünleşim:* token'lar deterministik olduğundan, veritabanını ele geçiren biri hangi bloklarda aynı kelimelerin geçtiğini (kelimenin kendisini değil) görebilir.
4. **Testler:** `tests/test_tenant_isolation.py` veritabanı dump'ında düz metin aranmadığını, kurumlar arası okuma/yazma/yorum/atama denemelerinin engellendiğini ve var olmayan kayıtla başka kurum kaydının aynı hatayı verdiğini doğrular.

## Şifrelenen veriler
Bilgi bankası blokları, ticket notu/özeti/çözümü/kılavuz referansı, ekli görseller, yorumlar, önbellek, kurum API anahtarı, webhook adresi. Düz kalanlar: kullanıcı adı, ad soyad, rol, kategori, öncelik, durum, zaman damgaları, denetim kayıtları (kişisel içerik taşımaz).

## Kimlik doğrulama
scrypt (N=2^16, r=8, p=2; parametreler hash içinde, eski hash'ler girişte yükseltilir), parola politikası, 5 hatalı denemede 15 dk kilit (yönetici kilidi açabilir), var olmayan kullanıcıda zamanlama eşitleme, genel hata mesajı, zorunlu ilk parola değişimi, hareketsizlik zaman aşımı, davet kodlu kurum kaydı (tek kullanımlık, süreli, hash'li).

## Bilinen sınırlar (v4)
- Streamlit'te istemci IP'si güvenilir alınamadığından IP bazlı hız sınırı yoktur; hesap kilidi bu yüzden yönetici kilit açma ile birlikte gelir. Canlıda ters vekil seviyesinde (Nginx/Caddy/WAF) hız sınırı ekleyin.
- SQLite tek sunucu içindir. Çok sunuculu ölçek için PostgreSQL + Row-Level Security önerilir (v5).
- Kullanıcı görseli metin olarak yorumlanır; prompt injection'a karşı sınırlayıcı etiket temizleme, `system_instruction` ve şema doğrulama vardır, ancak hiçbir LLM savunması mutlak değildir. Bu yüzden model yalnızca kılavuza dayanır ve çıktı her zaman kaçışlanarak gösterilir.
- Webhook: SSRF'ye karşı yalnızca https, genel IP, yönlendirme yok. DNS rebinding'e karşı tam koruma için çıkış trafiğini ağ düzeyinde de kısıtlayın.
- TLS uygulamada değil ters vekilde sonlandırılmalıdır.

## Operasyon
- **Yedek:** `python scripts/backup.py [klasör]`. Yedek şifreli veri içerir; ana anahtarı **ayrı** yedekleyin.
- **Anahtar rotasyonu:** `MASTER_ENCRYPTION_KEYS="YENI,ESKI"` → `python scripts/rewrap_deks.py` → ESKİ'yi kaldır.
- **Kurum davet kodu:** `python scripts/create_invite.py --hours 72`.
