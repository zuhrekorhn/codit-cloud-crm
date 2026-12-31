# CI/CD

**CI**, her değişiklikte kodu otomatik kontrol eden adımlar. **CD**, kontrolden geçen kodun sunucuya çıkması. CI dosyası [ci.yml](../.github/workflows/ci.yml). CD'yi ilk kurulumla birlikte (2. aşama) yazacağım.

## Her PR'da (GitHub Actions)

Üç iş aynı anda çalışır, biri kırmızıysa birleştirme kapalıdır.

| İş | Kontroller |
| --- | --- |
| Backend | ruff, mypy, import-linter (modül sınırı), eksik migration, pytest (gerçek PostgreSQL ve sahte vCenter ile) |
| Arayüz | biçim, ESLint, tür kontrolü, API türleri güncel mi, Vitest, derleme |
| Güvenlik | gitleaks (repoya kaçan şifre), bağımlılık açıkları, kod taraması, imaj taraması |

Tablodakilerden henüz eklenmeyenler:

- **ESLint:** typescript-eslint henüz TypeScript 7'yi desteklemiyor, destekleyince eklerim.
- **Kod ve imaj taraması:** İmaj üretimiyle birlikte gelecek.

### API türleri nasıl güncel kalıyor

Arayüz, sunucunun hangi alanları döndürdüğünü elle yazılmış bir listeden değil, API'den üretilen dosyadan bilir. Zincir iki adım, ikisini de CI denetler:

1. `frontend/openapi.json`: API'nin tarifi. Güncel olduğunu backend'deki `test_schema.py` denetler.
2. `frontend/src/api-types.ts`: Tariften üretilen türler. Güncel olduğunu arayüz işi denetler.

İkisini birden yenileyen komut `npm run api`. Üretici (`openapi-typescript`) yalnızca TypeScript 5 ile çalışıyor, proje TypeScript 7 kullanıyor. Bu yüzden üretici `frontend/tools/api-types` içinde kendi TypeScript'iyle duruyor. Paket Aralık 2026'da bakıma alındı, yeni sürüm çıkmayacak. Yalnızca geliştirmede ve kendi şemamızı okumak için çalıştığından bugün risk oluşturmuyor. Değiştirmek gerekirse o klasör ve `package.json`'daki `api:types` satırı değişir.

`main`'e girince bunlara ek olarak Playwright uçtan uca testi çalışır: giriş yap, sahte posta kutusuna mail at, ticket'ı cevapla.

## Mutlaka test edeceklerim

- Teknik kullanıcı, atanmadığı firmanın hiçbir kaydına ulaşamıyor. Yeni bir API ucu bu teste eklenmezse CI kırmızı olur.
- vCenter'dan makine notu ve ek ayar istenmiyor, okuma dışında bir işlem çağrılmıyor, tanınmayan sertifika ve değişiklik yapabilen hesap reddediliyor.
- Yarım kalan ya da boş dönen vCenter okuması eldeki listeyi bozmuyor.
- Aynı mail iki kez okununca tek ticket açılıyor.
- Otomatik cevap döngüye girmiyor.
- Aynı IP, üst üste binen bloklar üzerinden bile iki kez verilemiyor.
- Ticket modülü, `ipam` ve `vcenter` kurulu değilken de çalışıyor.
- Cevap gönderilirken worker çökerse mail iki kez gitmiyor, "belirsiz" olarak işaretleniyor.

## Yayın

1. `main`'e giren kod için imaj üretilir, etiketi commit numarasıdır. Sunucu imajı değişmeyen özetinden (digest) tanıyıp çeker.
2. İmaj deneme ortamına çıkar. Deneme ortamında gerçek müşteri verisi ve gerçek destek kutusu yoktur.
3. Canlıya çıkışı elle başlatırım: yedek al, migration çalıştır, yeni imaja geç, sağlık adresini kontrol et.
4. Sorun çıkarsa önceki etikete dönerim. Bunun için migration'ları bir önceki sürümle de çalışacak şekilde yazarım.

Sunucu imajı kendisi çeker. GitHub'a iç ağdan kapı açılmaz.

## İzleme

- Sağlık adresi: veritabanı, son mail okuma ve son vCenter okuma zamanı.
- 10 dakikadır mail okunamıyorsa panelde uyarı çıkar. Sağlık adresine başka bir makineden bakılır, çünkü bozulan posta sunucusu kendi arızasını mail atamaz.
- Gecelik şifreli yedek alınır, ayda bir geri yükleme denenir.
