# Yol haritası

| Aşama | İçerik | Bitti sayılması için | Dışarıdan gereken |
| --- | --- | --- | --- |
| 0. Tasarım | Belgeler ve ekranlar | Ekranlar ve ADR'ler onaylı | Onay |
| 1. İskelet | Repo, CI, Docker, iki adımlı giriş | Boş uygulama kendi bilgisayarımda açılıyor, CI yeşil | Yok |
| 2. Müşteriler ve yetki | Firma, yetkili, rol, atama, CSV ile giriş, ilk kurulum | Gerçek müşteriler panelde, teknik kullanıcı yalnızca kendi firmalarını görüyor | İç ağda bir sunucu |
| 3. vCenter | Folder eşleştirme, folder'dan müşteri önerisi, makine listesi | Her makinenin müşterisi görünüyor | Salt okunur hesap |
| 4. IP | Adres haritası, vCenter'dan öneri, CSV | Aynı IP iki kez verilemiyor, liste onaylandı | IP listesi varsa o |
| 5. Ticket (yazma) | Mailden ticket, cevap, iç not, üstlenme | Sahte posta kutusunda bütün akış çalışıyor | Yok |
| 6. Ticket (geçiş) | Gerçek destek kutusu | Bir hafta talepler buradan yürüyor, WHMCS kutuyu okumuyor | IMAP ve SMTP erişimi |

## Şu an nerede

- **1. aşama:** Yerelde çalışıyor. CI dosyası yazılı ama GitHub'da hiç çalışmadı, depo henüz açılmadı.
- **2. aşama:** Müşteri, yetkili, atama ve CSV yerelde çalışıyor. CSV yükleme otomatik testlerden geçti, gerçek tarayıcıda dosya seçerek henüz denenmedi. Kalan ilk kurulum, iç ağda bir sunucu istiyor: Caddy (HTTPS, CSP, istek boyutu sınırı), imaj üretimi, yedek ve geri dönme denemesi, uygulama ve migration için ayrı veritabanı hesapları. Gerçek müşteri verisi bundan sonra girilir.

- **3. aşama:** Sahte vCenter ile çalışıyor: folder ve makineleri okuma, folder'ı müşteriye bağlama, öneri, folder'dan yeni müşteri, müşteri sayfasında makineler. Kalan, gerçek vCenter'da denemek. Bunun için salt okunur bir hesap ve vCenter'ın sertifikası gerekiyor. Müşteri listesindeki makine ve CPU toplamları genel bakış ekranıyla birlikte gelecek.

## İlk sürümde hepsi var

Yönetici müşteri, makine, IP ve ticket'ı ilk sürümde birlikte istiyor. Bu yüzden ekip sistemi 6. aşama bitince kullanmaya başlar. Yukarıdaki sıra benim yazma sıram.

Ticket'ı sona koydum, çünkü müşteri, makine ve IP bilgisini yanında gösteriyor, önce onların hazır olması gerekiyor. Her aşamanın sonunda çalışan halini yöneticiye gösteririm, yorumlar sona birikmez.

Her aşamanın güvenlik kapısı [GUVENLIK.md](GUVENLIK.md) içinde. vCenter ve ticket aşamalarını sahte vCenter ve sahte posta kutusu ile geliştiririm, erişim gelene kadar iş durmaz.

## Açık sorular

| Soru | Cevap gelene kadar varsayımım |
| --- | --- |
| Aynı 10.0.0.x iki müşteride olabilir mi? | Model ikisini de destekliyor |
| IP listesi nerede? | vCenter'dan doldurulur, eksiği CSV ile tamamlanır |
| Posta sunucusu Exchange mi, taklit kontrolü yapıyor mu? | Yapmıyor sayarım, DKIM'i kendim doğrularım |
| Ticket'lar ne kadar saklanacak? | Silinmez, süre belli olunca otomatik silme eklenir |

## Sonraya bıraktıklarım

Müşteri portalı, SLA hesapları, hazır cevaplar, raporlar, CRM'den makine yönetimi, faturalama. Kullanım sırasında gerçekten istenen önce gelir.
