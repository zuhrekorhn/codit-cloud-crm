# Tasarım incelemesi

Tarih: 2026-12-31. Kod yazmadan önce belgeleri iki ayrı gözle inceledim: saldırgan gözüyle güvenlik ve baş mimar gözüyle bütün. İnceleme yapay zekâ araçlarıyla yapıldı, bir güvenlik firmasının denetiminin yerini tutmaz.

| Bulgu | Karar |
| --- | --- |
| Asıl değer (makine ve IP) en sonda geliyordu | Sıra değişti, ticket sona alındı |
| Canlı kapısı, gerçek veriden sonra geliyordu | Kapı 2. aşamanın sonuna alındı |
| Tek worker hem zararlı maili açıyor hem vCenter şifresini tutuyordu | İki worker'a bölündü |
| WHMCS ve vCenter'dan gelen veriye güveniliyordu | vCenter'dan gelen önce öneri oluyor, WHMCS bağlantısı sonradan tamamen kalktı |
| Taklit kontrolünün dayandığı bilgi hiç olmayabilir | Üç durum tanımlandı, gerçek mail başlıkları incelenecek |
| Otomatik cevapla yabancılara mail attırılabiliyordu | Yalnızca kayıtlı kişiye gidiyor, saatlik sınır var |
| Üst üste binen bloklardan aynı IP iki kez verilebiliyordu | Tekillik adres alanına taşındı |
| Makine adı değişince IP bağı kopuyordu | vCenter kimliği kullanılıyor |
| Worker çökerse cevap iki kez gidebiliyordu | "Belirsiz" durumu eklendi |
| İki adımlı giriş ve virüs taraması isim olarak vardı, aracı yoktu | django-allauth ve ClamAV seçildi |
| Denetim kaydını uygulama silebilirdi | Ayrı veritabanı hesapları |
| Aynı firmaya bakan iki teknik kimin ilgilendiğini göremiyordu | Ticket'ı üstlenme eklendi |

## İlk kodla kanıtlanacaklar

- Procrastinate'in Python 3.12 ve Django 5.2 ile birlikte çalıştığı. **Kanıtlandı** (3. aşama): okuma ortasında öldürülen worker'ın kilidi bırakılıyor, sonraki okuma tamamlanıyor.
- pyVmomi sürümünün vCenter 8.0.3 ile çalıştığı. Sahte vCenter'da çalışıyor, gerçeğinde henüz denenmedi.
