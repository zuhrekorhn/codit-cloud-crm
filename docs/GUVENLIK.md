# Güvenlik

## Neyi koruyorum

Bu uygulama müşterilerin makinelerine dokunamaz, ama hepsinin haritasını tutar: hangi firma, hangi makine, hangi IP, kim yetkili, hangi sorunu yaşıyor. Bu listeyi alan biri Codit'in bütün müşterilerine hedefli saldırı hazırlayabilir. Bu yüzden "iç araç, kimse uğraşmaz" demiyorum.

Dışarıdan iki yoldan veri girer ve ikisine de güvenmem:

- **Mail:** Ağ ne kadar kapalı olursa olsun herkes destek adresine yazabilir. En dikkatli olduğum yer burası.
- **vCenter:** Makinenin bildirdiği IP'yi müşterinin kendi makinesi söyler, yanlış söyleyebilir.

Bu yüzden mailden gelen yeni kişi ve vCenter'dan gelen IP önce **öneri** olur, yönetici onaylayınca kayda geçer. `gmail.com` gibi ortak alan adları bir firmaya bağlanamaz.

## Tehditler ve önlemler

| No | Ne olabilir | Önlem |
| --- | --- | --- |
| T1 | Teknik kullanıcı adresteki numarayı değiştirip başka firmanın kaydını açar | Varsayılan sorgu boş döner, veri almak için `for_user` yazmak gerekir. Yetkisiz kayıt 404 döner. Test, OpenAPI'deki bütün uçları kendisi bulup dener: ek, arama, sayı ve dışa aktarma dahil. Kimin göreceği yazılmamış yeni bir uç testi kırar (`tests/test_permissions.py`) |
| T2 | Mailin içindeki kod panelde çalışır | HTML izin listesiyle temizlenir, ayrıca betiği kapalı iframe'de gösterilir. Sayfada sıkı CSP |
| T3 | Biri müşteri adresini taklit edip "şifremi sıfırlayın" yazar | Üç durum var: doğrulandı, taklit, doğrulanamadı. Yalnızca kendi posta sunucumun yazdığı sonuca güvenirim, sonuç yoksa "doğrulanamadı" derim. **Codit'in sunucusu bu kontrolü yapmıyor olabilir**, 6. aşamadan önce gerçek bir mailin başlıklarına bakacağım. Yapmıyorsa DKIM'i mail worker doğrular |
| T4 | Biri konuya `#1042` yazıp başkasının yazışmasına girer | Numara yetmez, gönderen o firmanın kişisi olmalı. Cevap yalnızca kayıtlı kişilere gider, yeni alıcı ayrıca onaylanır |
| T5 | Zararlı ek açılır | Tür ve boyut sınırı, ayrı konteynerde ClamAV. Tarama bitmeden, tarayıcı kapalıyken de, ek indirilemez. Ekler tarayıcıda açılmaz |
| T6 | Mail yağmuru sistemi ya da kutuyu doldurur | "Talebiniz alındı" yalnızca kayıtlı ve doğrulanmış kişiye gider, yoksa saldırgan sahte adreslerle bizi yabancılara mail attırır. Saatlik toplam gönderim sınırı ve gelen mail alarmı var |
| T7 | Kullanıcının parolası çalınır | Herkes için iki adımlı giriş ve deneme sınırı ([ADR 0010](adr/0010-giris-ve-iki-adim.md)), VPN dışından erişim yok |
| T8 | Uygulama sunucusu ele geçirilir | vCenter hesabı yalnızca okur. Worker her okumada hesabın yetkilerini vCenter'a sorar, değişiklik yapabiliyorsa okumayı reddeder. Mail worker ile eşitleme worker'ı birbirinin şifresini görmez, her biri yalnızca kendi hedefine çıkar. Konteynerler root olarak çalışmaz, veritabanı dışarıya açılmaz |
| T9 | vCenter ile arama girilir | Sertifika doğrulaması kapatılmaz. İç sertifika kullanılıyorsa o sertifika tanıtılır (`VCENTER_CA_FILE`). pyVmomi `localhost` için doğrulamayı kendiliğinden kapatabiliyor, bunu test engelliyor |
| T10 | Şifre repoya ya da log'a kaçar | gitleaks, log'da mail içeriği ve şifre yok, `.env` repoya girmez |
| T11 | Müşteri ticket'a şifresini yazar | Yönetici o bölümü karartabilir. Karartma panelden siler, posta kutusundaki asıl mail ayrıca silinmeli, yedeklerdeki kopya yedeğin süresi dolunca gider. Ekran bunu açıkça söyler |
| T12 | Kullanılan bir paket zararlı çıkar | Sürümler kilitli, Actions adımları commit numarasıyla sabit, açık taraması |
| T13 | Yedek çalınır ya da geri dönmez | Veritabanı ve ekler birlikte yedeklenir, şifrelenir. Yedeği başka makine çeker, uygulama sunucusu eski yedeği silemez. Ayda bir geri yükleme denenir |
| T14 | İşten ayrılan biri girmeye devam eder | Hesap kapatılınca bütün açık oturumları aynı anda düşer |
| T15 | Kim baktı, kim değiştirdi bilinmez | Denetim kaydı: giriş, müşteri kaydını açma, ek indirme, yetki, atama, kişi, IP, folder eşleştirme, karartma. Kayıt silinemediği için kişisel bilginin değeri değil, hangi alanın değiştiği yazılır. Uygulama bu tabloya yalnızca ekler ve okur. Tablonun sahibi, migration'da kullanılan ayrı bir veritabanı hesabıdır |
| T16 | Django yönetim ekranı yetki süzgecini atlar | Aynı iki adımlı girişten geçer ve yalnızca yöneticiye açıktır. Günlük iş için kullanılmaz |
| T17 | Bozuk ya da dev bir mail worker'ı her dakika çökertir | Boyuta indirmeden önce bakılır. Üç denemede işlenemeyen mail karantinaya alınır ve haber verilir |
| T18 | Teknik kullanıcı kendi adresini yetkili diye ekleyip yazışmayı dışarı yollar | Kişi, alan adı ve firma değişikliği yalnızca yöneticide |
| T19 | Biri giriş yapmadan dev dosya gönderip diski doldurur | Django, CSRF kontrolü için isteğin gövdesini girişten önce okuyor. Bu yüzden boyut sınırını ilk kurulumda Caddy koyacak. CSV için uygulamanın kendi sınırı 1 MB ve 2000 satır |
| T20 | Aynı bilgisayarda sonra giren kişi, öncekinin müşterilerini görür | Çıkışta tarayıcıdaki müşteri bilgisi silinir |
| T21 | Makine notundaki şifre CRM'e kopyalanır | vCenter'dan istenen alanlar kodda sabit bir liste, not ve ek ayarlar içinde yok. Test, sahte vCenter'daki nota bir şifre koyup gelmediğine bakar |
| T22 | Yönetici yanlış folder'ı bağlar, bir firma başkasının makinelerini görür | Öneri yalnızca tek aday varsa çıkar ve onay ister. Eşleştirme denetim kaydına yazılır, geri alınınca erişim hemen biter |

## Kişisel veri (KVKK)

Yetkili kişilerin adı, telefonu, maili ve yazışmaları kişisel veri. İki şeyi Codit karar vermeli, ben teknik karşılığını yazarım:

- Kapanan ticket'lar ve ekleri ne kadar saklanacak?
- Bu sistem Codit'in aydınlatma metninde ve veri envanterinde yer alacak mı?

Uygulamayı Codit'in içinde çalıştırıyorum, veriler dışarıdaki bir servise gitmiyor.

## Aşama kapıları

**Canlı**, sisteme ilk gerçek müşteri verisinin girdiği an demek. Bu 2. aşamada, ilk müşteriler girilince olur. Canlı kapısı da o yüzden orada, en sonda değil. Kapı geçilmeden sonraki aşama canlıya çıkmaz. Sunucu beklerken 3. aşamanın kodunu sahte vCenter ile yazıyorum, gerçek veri yok.

| Aşama | Güvenlik kapısı |
| --- | --- |
| 1. İskelet | gitleaks ve açık taraması çalışıyor, iki adımlı giriş var, güvenlik başlıkları açık (CSP ilk kurulumda Caddy ile gelecek) |
| 2. Müşteriler | T1 testleri bütün uçlarda yeşil, denetim kaydı yazılıyor. **Geçti (yerelde)** |
| **Canlı** (2. aşamanın sonu) | Yedekten geri dönüldü, şifreler yenilendi, bağımsız inceleme yapıldı |
| 3. vCenter | Hesabın yetki listesinde değiştirme yetkisi yok, yalnızca izin verdiğim alanlar okunuyor. **Sahte vCenter'da geçti**, gerçek hesapla bir kez daha bakılacak |
| 4. IP | Aynı anda iki atama denemesinde biri reddediliyor |
| 5. Ticket (yazma) | Zararlı mail örnekleri (betik, taklit, döngü, dev ek, bozuk mail) testte yakalanıyor |
| 6. Ticket (geçiş) | Gerçek mail başlıkları incelendi, worker'ların ağ sınırı denendi |

## Bir şey olursa

1. İlgili hesabı kapat, oturumları düşür.
2. vCenter ve posta şifrelerini yenile.
3. Denetim kaydını ve log'ları başka bir yere kopyala, sunucuyu hemen silme.
4. Yöneticiye haber ver. Kişisel veri sızdıysa KVKK bildirimi için hukuk danışmanına aynı gün ulaşılmalı.
