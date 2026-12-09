# v3 → v4: Yapılan düzeltmeler ve eklemeler

## 🔴 Kritik düzeltmeler
| Sorun (v3) | v4 çözümü |
|---|---|
| Docker'da volume yok, anahtar+DB aynı klasörde → veri kaybı | Dockerfile `VOLUME`, `docker-compose.yml` (kalıcı volume), non-root kullanıcı, yönetici ekranında "anahtar dosyada" uyarısı, `scripts/backup.py`, `scripts/generate_master_key.py` |
| Görsel-only sorguda bilgi bankası hiç kullanılmıyordu | İki adımlı akış: ucuz görsel→metin çıkarımı → arama → eşleşirse tek çağrı; eşleşmezse LLM'siz uzmana yönlendirme |
| Fallback + "Çözüldü" → ticket "Açık" kuyruğa düşüyordu | `add_ticket(status=...)`; kullanıcı çözüldü derse durum `Çözüldü`, `resolved_by_ai` yalnızca gerçek YZ cevabında 1 |
| Başka kurum ticket'ına yorum yazılabiliyor, ID varlığı sızıyordu | `_require_ticket`: tüm ticket işlemlerinde kurum doğrulaması; var olmayan/başka kurum aynı hatayı verir; atanan kullanıcı doğrulanır |
| Oturumda rol/aktiflik bayatlıyor, `password_hash` oturumda | Her çalıştırmada `get_active_user` ile DB'den yeniden doğrulama, hash/salt oturuma girmez, hareketsizlik zaman aşımı |
| Doküman güncelleme eski sürümü silmiyordu | Aynı kaynak adı yeniden yüklenince eski bloklar değiştirilir; doküman silme eklendi |
| Tek, global, varsayılanı açık davet kodu | Tek kullanımlık, süreli, hash'li davet kodları (`scripts/create_invite.py`) |
| scrypt n=16384 | N=2^16, r=8, p=2; parametreler hash içinde; eski hash girişte otomatik yükseltilir |

## 🟠 Önemli düzeltmeler
- Arama: stopword + genel kelime temizliği, payda tavanı (uzun log yapıştırma eşiği geçer), 2 harfli teknik kelimeler (`ağ`, `pc`, `ip`), göreli blok kesme (zayıf bloklar token harcamaz), tokenizer değişince otomatik yeniden indeksleme.
- DOCX: başlıklar ve **tablolar** okunur; TXT/MD cp1254 desteği; PDF sayfa tavanı, parolalı/taranmış PDF uyarısı; `[KILAVUZ-xx]` başlıktan ayrılmaz.
- Son yönetici koruması, rol doğrulama, kilit açma, yönetici parola sıfırlama (zorunlu değişim), hesap kilidi DoS'una karşı yönetici kilit açma.
- KVKK silme gerçekten **anonimleştirir** (KPI korunur); KVKK metni sürümlü, yurt dışı aktarım açık; saklama süresi ve otomatik temizlik.
- AI: hatalar loglanır, başarısız denemeler kotaya yazılır, kullanıcı başı saatlik limit, giriş uzunluğu tavanı, sınırlayıcı etiket temizleme, 👎 geri bildirimi önbelleği siler, görsel yalnızca uzmana aktarımda saklanır.
- Markdown/HTML enjeksiyonu: ticket/AI metinleri `escape_markdown`, HTML'de `safe_html`; API anahtarı artık arayüze açık yazılmaz (yalnızca son 4 hane).
- Görsel: EXIF yön düzeltme, şeffaflık beyaza, içerik doğrulama (`verify`), serbest dikdörtgen siyah kutu.
- SQLite: `foreign_keys=ON`, WAL, indeksler, UTC.

## 🟢 Yeni özellikler
Ticket görseli (şifreli), atama, yorum, sayfalama, webhook bildirimi (SSRF korumalı), kullanıcı yönetimi arayüzü, denetim kayıtları, KPI: çözüm süresi, önbellek oranı, token/çağrı, geri bildirim, en sık kılavuz maddeleri, CSV dışa aktarma, ana anahtar rotasyonu, CI, 62 test (izolasyon, kimlik, RAG, AI akışı, bildirim, arayüz duman testleri).

## Geçiş (v3 veritabanı)
`data/` klasörünüzü olduğu gibi kullanın: şema sütunları otomatik eklenir, arama indeksi ilk açılışta yeniden kurulur, parolalar ilk girişte yükseltilir. Eski `.master.key` dosyası aynen çalışır. **Davet kodu artık `ORG_INVITE_CODE` değil, `scripts/create_invite.py` ile üretilir.** Geçişten önce `scripts/backup.py` ile yedek alın.
