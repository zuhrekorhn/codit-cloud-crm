# Mimari

## Çözdüğü sorun

Bir müşteri yazdığında teknik kişi ticket için bir programa, makine için vCenter'a, IP için başka bir listeye bakıyor. Bu uygulama üçünü müşterinin etrafında birleştirir.

## Genel görünüm

```mermaid
flowchart LR
  T[Teknik ekip<br>tarayıcı] -->|VPN + HTTPS| C[Caddy]
  C --> UI[React arayüzü]
  C --> API[Django API]
  API --> DB[(PostgreSQL)]
  WM[Mail worker] --> DB
  WS[Eşitleme worker] --> DB
  WM <-->|IMAP / SMTP| M[Posta sunucusu]
  WM --> AV[Virüs tarayıcı]
  WS -->|salt okunur| V[vCenter 8]
```

- **Django API:** Ekranların konuştuğu taraf. Yetki kontrolü burada yapılır. vCenter'ın ve posta kutusunun şifresini bilmez.
- **Mail worker:** Aynı kodun arka planda mail okuyup gönderen hali. Yalnızca posta şifresini bilir.
- **Eşitleme worker:** vCenter'ı okur. Yalnızca onun şifresini bilir.
- **PostgreSQL:** Veriler ve bekleyen işler burada durur.

İki worker'ı ayırdım, çünkü dışarıdan gelen zararlı bir mail en fazla mail worker'ı ele geçirebilmeli, vCenter'a uzanamamalı. Her worker yalnızca kendi hedefine çıkabilir.

## Modüller

| Modül | Sorumluluğu | Bağlı olduğu |
| --- | --- | --- |
| `accounts` | Kullanıcılar, roller, denetim kaydı | yok |
| `customers` | Firmalar, yetkili kişiler, firma atama | `accounts` |
| `tickets` | Ticket, mesaj, mail | `customers`, `accounts` |
| `ipam` | Ağlar ve IP atamaları | `customers`, `accounts` |
| `vcenter` | Folder ve makine kopyası | `customers`, `accounts` |
| `overview` | Müşteri özetini diğerlerinden toplar | hepsi |

`accounts`, `customers`'ı tanımaz. `tickets`, `ipam` ve `vcenter` birbirini import edemez. Bunu CI denetler. Ticket tek başına satılırsa `accounts`, `customers` ve `tickets` birlikte gider. CI'da ayrı bir iş, yalnızca bu üçü kuruluyken testlerin geçtiğini gösterir.

## Veri modeli

```mermaid
erDiagram
  USER ||--o{ ASSIGNMENT : "atanır"
  CUSTOMER ||--o{ ASSIGNMENT : ""
  CUSTOMER ||--o{ CONTACT : "yetkilisi"
  CUSTOMER |o--o{ TICKET : ""
  USER |o--o{ TICKET : "üstlenir"
  TICKET ||--o{ MESSAGE : ""
  TICKET ||--o{ TICKET_EVENT : "geçmişi"
  MESSAGE ||--o{ ATTACHMENT : ""
  CUSTOMER |o--o{ VC_FOLDER : "eşleşir"
  VC_FOLDER ||--o{ VM : ""
  ADDRESS_SPACE ||--o{ NETWORK : ""
  NETWORK ||--o{ IP_ADDRESS : ""
  CUSTOMER |o--o{ IP_ADDRESS : "kullanır"
```

- **Bir müşteriye birden çok folder** bağlanabilir. Genelde bir tane olur, istisna çıkarsa model değişmez.
- **IP tekilliği adres alanı içindedir.** Genel IP'lerin hepsi tek alandadır, aynı adres üst üste binen iki bloktan da iki kez verilemez. Aynı `10.0.0.5` iki müşteride olabiliyorsa onlar için ayrı alan açılır.
- **Müşterisi belli olmayan ticket olabilir.** Bilinmeyen bir adresten gelen talep "Eşleşmeyenler"e düşer.
- **`IP_ADDRESS` makineyi vCenter'daki değişmeyen kimliğiyle (UUID) yazı olarak tutar.** Makine adı değişebildiği ve tekrar edebildiği için ada güvenmem.
- **Atanan IP ile makinede görülen IP ayrı durur.** İkisi farklıysa ekranda uyarı çıkar.
- **Ticket'ı üstlenen kişi** ve ilk yazanın adresi ticket'ta saklanır.

### Müşteri kaydında tutulanlar

| Grup | Alanlar |
| --- | --- |
| Firma | Firma adı, ticari unvan, vergi dairesi ve numarası, telefon, adres, mail alan adı |
| Hizmet | Durum (aktif, deneme, askıda, ayrıldı), destek türü, sözleşme başlangıcı ve bitişi, vCenter folder'ı, yedekleme, not |
| Yetkililer | İstendiği kadar kişi: ad, görev, e-posta, telefon, şifre ve erişim talebi onaylayabilir mi |
| Kendiliğinden gelenler | Makineler, CPU, bellek, disk (vCenter), IP adresleri, ticket'lar |

- Firma adı ile ilk yetkilinin adı ve e-postası zorunlu, gerisi sonradan doldurulabilir.
- Firmadan ayrılan yetkili silinmez, kapatılır. Kapatılınca onay hakkı da düşer.
- Mail alan adı, `@firma.com` adresinden gelen talebin hangi müşteriye ait olduğunu bulmak için.
- "Onaylayabilir" işareti, şifre isteyen kişinin buna yetkili olup olmadığını teknik kişiye gösterir.
- Müşteri şifreleri hiçbir alanda tutulmaz. Şahıs firmasında vergi numarası kimlik numarası olduğu için bu alanı yalnızca yönetici görür.

## Mailden ticket

```mermaid
sequenceDiagram
  participant M as Müşteri
  participant P as Posta kutusu
  participant W as Worker
  participant T as Teknik
  M->>P: destek adresine yazar
  W->>P: her dakika yeni mail var mı
  W->>W: bu mail daha önce işlendi mi
  W->>W: hangi ticket, hangi müşteri
  W->>M: kayıtlı kişiyse "Talebiniz alındı #1042"
  T->>W: panelden cevap
  W->>M: SMTP ile cevap
```

Kurallar [ADR 0006](adr/0006-mail-imap-smtp.md) içinde.

## Bilinçli olarak yapmadıklarım

Mikroservis, Kubernetes, ayrı mesaj kuyruğu, müşteri portalı, faturalama ve çok kiracılı yapı ilk sürümde yok. İki kişinin kullandığı bir araçta bunlar bakım yükü getirir. Dışarıya ilk satış, her firmaya ayrı kurulumla yapılabilir. Bu, iki firmanın verisini aynı veritabanına koymaktan daha güvenli.
