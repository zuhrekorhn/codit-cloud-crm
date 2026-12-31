# Tasarım

Tıklanabilir ekranlar: [ekranlar.html](ekranlar.html). İçindeki bütün firmalar, kişiler ve atamalar uydurma.

## İkinci taslak neden farklı

İlk taslağı yönetici karmaşık buldu ve profesyonel bulmadı. Ticket ekranında menü, liste, yazışma ve müşteri bilgisi aynı anda duruyordu. İkinci taslakta her ekran tek iş yapıyor.

| Yorum | Yaptığım |
| --- | --- |
| Sayfalar, özellikle ticket, çok karmaşık | Liste ve yazışma ayrı sayfalar oldu. Beş ticket durumu üçe indi |
| IP'nin tablosu da olmalı | Açılışta liste geliyor. Arama, süzme, sıralama ve Excel'e aktarma var, harita ikinci görünüm |
| Her şeyi görmek istiyorum | Genel bakış ekranı ve her sayfadan firma, IP, makine, ticket araması eklendi |
| Daha profesyonel olmalı | Yan menü, renkli kutular ve etiketler gitti. Üst menü, düz tablo ve tek vurgu rengi kaldı |

## Renk ve yazı

Codit'in koyu üst bandı, logosu ve IBM Plex Sans yazı tipi. İçerik beyaz zeminde.

| Ad | Değer | Kullanım |
| --- | --- | --- |
| Mürekkep | `#16181D` | Yazı |
| Üst bant | `#12100B` | Menü |
| Mavi | `#0068B8` | Bağlantı, ana düğme, dolu IP |
| Kırmızı | `#B3261E` | Cevap bekleyen iş ve güvenlik uyarısı |
| Not sarısı | `#FFF8E1` | Yalnızca iç not |

Codit'in parlak mavisi `#0093F3` yalnızca üst menüde seçili sayfayı gösterir. Beyaz zeminde yazı için yeterince okunaklı değil.

## Ticket durumları

- **Cevap bekliyor:** Sıra bizde.
- **Müşteride:** Cevap verdik, müşteriyi bekliyoruz. Cevap gönderilince kendiliğinden bu duruma geçer.
- **Çözüldü:** Müşteri yeniden yazarsa "Cevap bekliyor"a döner.

## Kurallar

1. Bir sayfada tek ana iş, tek mavi düğme olur.
2. Listeler tablo olur. Sütun başlığına basınca sıralanır.
3. Durum yazıyla anlatılır, renk yalnızca destek olur.
4. Not ile cevap karışmaz: not sarı zeminde durur ve "müşteri görmez" yazar.
5. Cevap kutusunda mailin kime gideceği her zaman yazar.
6. Her liste için dört hal tasarlanır: yükleniyor, boş, hata, dolu. Taslakta boş ve dolu hali var.
7. vCenter'dan gelen bilginin yanında son okuma saati yazar.
8. Her şey klavyeyle yapılabilir. Telefonda az önemli sütunlar gizlenir.
