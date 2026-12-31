# 0010 — Giriş ve iki adım: django-allauth

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
İki adımlı giriş herkes için zorunlu. Django parola ve oturumu hazır veriyor, ikinci adımı ve deneme sınırını vermiyor. Django'nun yönetim ekranı da varsayılan haliyle yalnızca parola soruyor.

## Karar
django-allauth kullanıyorum. Telefon uygulaması kodunu, kurtarma kodlarını, deneme sınırını ve React arayüzünün kullanacağı API'yi içeriyor. Yönetim ekranını da `secure_admin_login` ile aynı girişe bağlarım.

- Dışarıdan kayıt kapalı, hesabı yalnızca yönetici açar.
- Telefonunu kaybeden kişi kurtarma koduyla girer.
- Yöneticinin kurtarma kodu da kayıpsa sıfırlama yalnızca sunucuda bir komutla yapılır ve denetim kaydına yazılır.

## Seçenekler
- **Keycloak:** Birçok uygulama tek girişi paylaşacaksa doğru seçim. Tek uygulama ve iki kullanıcı için ayrıca bakılacak bir sunucu demek.
- **Elle yazmak:** Girişte yapılan küçük bir hata bütün önlemleri boşa çıkarır.

## Sonuçlar
- Artı: Tek kütüphane girişin tamamını karşılıyor.
- Eksi: Codit'in ortak hesaplarıyla giriş (örneğin Active Directory) ilk sürümde yok.
