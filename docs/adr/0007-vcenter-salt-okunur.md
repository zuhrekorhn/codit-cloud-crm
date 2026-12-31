# 0007 — vCenter'a salt okunur bağlantı

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
vCenter 8.0.3 kullanılıyor ve genelde her müşterinin bir folder'ı var. Bugün yönetici hesabıyla giriliyor.

## Karar
pyVmomi ile, yalnızca okuma yetkisi olan ayrı bir hesapla bağlanırım. Worker 15 dakikada bir folder'ları ve makineleri okuyup kendi veritabanıma yazar. Ekranlar bu kopyayı ve son okuma saatini gösterir. "Şimdi yenile" düğmesi de olur.

Folder'ı adından değil vCenter'daki kimliğinden tanırım. Adı değişse de eşleşme bozulmaz. Alt folder'lar, ayrıca bağlanmadıkça üst folder'ın müşterisine aittir. Müşteri eşleştirmesini sistem önerir, yönetici onaylar. Onaylanmamış folder'ı teknik kullanıcı görmez.

Yalnızca listelediğim alanları okurum: ad, kimlik, folder, durum, işlemci, bellek, disk, IP. Makine notlarını ve ek ayarları okumam, içlerinde şifre olabilir.

Hesabın yetkilerini her okumada vCenter'a sorarım. Kök, datacenter ve folder'larda okuma dışında yetkisi varsa okumayı reddederim.

Sertifika doğrulamasını kapatmam. Tarama yarıda kesilirse eski kopyayı silmem, çünkü bağlantı hatası "müşterinin makinesi yok" gibi görünmemeli.

## Seçenekler
- **Her ekranda vCenter'a sormak:** Veri anlık olur, ama vCenter yavaşsa ya da kapalıysa ekran da açılmaz.
- **CRM'den makine açıp kapatmak:** Kullanışlı, ama bir hata müşterinin makinesini durdurabilir. İlk sürümde yok.

## Sonuçlar
- Artı: CRM ele geçirilse bile bu hesapla makineler değiştirilemez. VMware Tools çalışan makinelerin IP'leri de okunur, IP listesi için buradan öneri çıkar, yönetici onaylar.
- Eksi: Bilgi yaklaşık 15 dakika eski olabilir.
