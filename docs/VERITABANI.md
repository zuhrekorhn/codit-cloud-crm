# Veritabanı tabloları

PostgreSQL. Her tabloda `id`, `created_at` ve `updated_at` bulunur, aşağıda tekrar yazmadım. Tabloları elle açmam: Django modelini yazarım, migration tabloyu oluşturur. Bir tablo, ait olduğu aşamada yazılır.

`*` zorunlu alan demek.

## Tablolar arası bağlar

```mermaid
erDiagram
  user ||--o{ assignment : "atanır"
  customer ||--o{ assignment : "kime görünür"
  customer ||--o{ contact : "yetkilileri"
  customer ||--o{ customer_domain : "mail alan adları"
  customer ||--o{ vc_folder : "folder"
  vc_folder ||--o{ vm : "makineler"
  address_space ||--o{ network : "bloklar"
  network ||--o{ ip_address : "adresler"
  customer ||--o{ ip_address : "kullanır"
  customer ||--o{ ticket : "açar"
  user ||--o{ ticket : "üstlenir"
  ticket ||--o{ message : "yazışma"
  ticket ||--o{ ticket_event : "geçmiş"
  message ||--o{ attachment : "ekler"
```

Bir firmanın istediği kadar yetkilisi (`contact`) olabilir. `sync_run`, `inbound_mail` ve `audit_log` tek başına duran kayıt tablolarıdır.

## Kullanıcılar (`accounts`, 1. aşama)

### `user`: panele giren kişi
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `email` * | metin, tekil | Girişte kullanılır, büyük küçük harf ayırmaz |
| `full_name` * | metin | |
| `role` * | `admin`, `technician` | |
| `can_triage` * | evet/hayır | Eşleşmeyen ticket'ları görebilir mi |
| `is_active` * | evet/hayır | Ayrılan kişi silinmez, kapatılır |
| `password` * | özet | Parolanın kendisi hiçbir yerde durmaz |

Telefon kodu ve kurtarma kodları django-allauth'un kendi tablolarında, `MFA_KEY` ile şifreli durur.

### `audit_log`: kim ne yaptı
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `actor` | `user` | Sistem yaptıysa boş |
| `action` * | metin | Örnek: `login`, `customer.view`, `ip.assign` |
| `target_type`, `target_id` | metin | Hangi kayıt |
| `customer_id` | sayı | Müşteriye göre süzmek için, bağ değil düz sayı |
| `ip` | `inet` | İsteğin geldiği adres |
| `details` | JSON | Durum, tarih ve evet/hayır alanlarında eski ve yeni değer. Ad, telefon, e-posta, vergi numarası gibi alanlarda yalnızca "değişti" yazar. Şifre ve mail içeriği yazılmaz |

Yalnızca eklenir. Güncellemeyi ve silmeyi veritabanındaki tetikleyici reddeder. Bu tabloda `updated_at` yok.

## Müşteriler (`customers`, 2. aşama)

### `customer`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `name` * | metin, tekil | Listede görünen kısa ad |
| `legal_name` | metin | Ticari unvan |
| `tax_office`, `tax_number` | metin | Numara yalnızca yöneticiye görünür |
| `phone`, `address` | metin | Adres en çok 500 harf |
| `status` * | `active`, `trial`, `suspended`, `left` | |
| `support_level` * | `business_hours`, `always` | |
| `backup` * | `none`, `daily`, `weekly` | |
| `contract_start`, `contract_end` | tarih | Bitiş, başlangıçtan önce olamaz |
| `notes` | metin | En çok 5000 harf |

### `customer_domain`: mail alan adı
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `customer` * | `customer` | |
| `domain` * | metin, tekil | `gmail.com` gibi ortak adresler kabul edilmez |

Ayrı tablo, çünkü bir firmanın birden çok alan adı olabilir.

### `contact`: yetkili kişi
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `customer` * | `customer` | |
| `full_name` *, `email` * | metin | Aynı adres aynı müşteride bir kez |
| `job_title`, `phone` | metin | |
| `can_approve_access` * | evet/hayır | Şifre ve erişim talebi onaylayabilir mi. Ayrılan kişide açık olamaz |
| `is_active` * | evet/hayır | Firmada çalışıyor mu |

### `assignment`: hangi teknik hangi müşteriyi görür
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `user` *, `customer` * | bağ | İkisi birlikte tekil |
| `assigned_by` | `user` | |

## vCenter (`vcenter`, 3. aşama)

### `vc_folder`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `moid` * | metin, tekil | vCenter'ın verdiği kimlik, ad değişse de aynı kalır |
| `name` *, `path` * | metin | Ad ve ekranda gösterilen yol: `Müşteriler / Kuzey Lojistik` |
| `parent` | `vc_folder` | Üst folder |
| `customer` | `customer` | Yönetici onaylayana kadar boş. Boşsa en yakın eşleşmiş üst folder'ın müşterisi geçerli |
| `missing_since` | zaman | vCenter'da artık görünmüyorsa |

### `vm`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `instance_uuid` * | uuid, tekil | Makine adı değişse de aynı kalır |
| `moid` * | metin | Bilgisi geçici olarak okunamayan makineyi tanımak için |
| `folder` | `vc_folder` | Folder dışındaki makinede boş |
| `customer` | `customer` | Folder'dan hesaplanır, elle yazılmaz. Boşsa yalnızca yönetici görür |
| `name` *, `is_on` * | | |
| `cpu` *, `memory_mb` *, `disk_gb` * | sayı | |
| `seen_ips` | `inet` listesi | Makinenin kendisinin bildirdiği IP'ler |
| `missing_since` | zaman | vCenter'da artık görünmüyorsa |

### `sync_run`: her okumanın kaydı
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `started_at` *, `finished_at` | zaman | Ekrandaki "6 dk önce okundu" buradan gelir |
| `status` * | `running`, `ok`, `failed` | |
| `error` | metin | Yalnızca yönetici görür |

30 günden eski okuma kayıtları silinir. Bekleyen işler Procrastinate'in kendi tablolarında durur (`procrastinate_` ile başlayanlar).

## IP adresleri (`ipam`, 4. aşama)

### `address_space`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `name` * | metin, tekil | Örnek: `Genel`, `İç` |

### `network`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `space` * | `address_space` | |
| `cidr` * | `cidr` | Örnek: `193.33.164.0/24` |
| `name`, `gateway` | metin, `inet` | |

### `ip_address`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `space` *, `network` * | bağ | |
| `address` * | `inet` | `space` ile birlikte tekil. Çift atamayı bu engeller |
| `kind` * | `assigned`, `reserved` | |
| `customer` | `customer` | `assigned` ise zorunlu |
| `vm_uuid` | uuid | Bağ değil düz değer, modüller ayrı kalsın diye |
| `note` | metin | |

Boş adres için kayıt tutmam. Tabloda yoksa boştur.

## Ticket (`tickets`, 5. aşama)

### `ticket`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `number` * | sayı, tekil | Müşterinin gördüğü numara |
| `customer` | `customer` | Boşsa "Eşleşmeyenler"de |
| `subject` * | metin | |
| `status` * | `open`, `waiting_customer`, `solved` | |
| `assignee` | `user` | Üstlenen |
| `requester_email` *, `requester_name` | metin | İlk yazan |
| `last_message_at` * | zaman | Sıralama için |

### `message`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `ticket` * | `ticket` | |
| `kind` * | `incoming`, `outgoing`, `note` | |
| `author` | `user` | Gelen mailde boş |
| `from_email`, `to_emails`, `cc_emails` | metin | |
| `body_text` *, `body_html` | metin | HTML temizlenmiş hali |
| `message_id`, `in_reply_to` | metin | Mail başlıkları |
| `sender_check` | `pass`, `fail`, `unknown` | Taklit kontrolü |
| `delivery` | `queued`, `sending`, `sent`, `uncertain` | Yalnızca giden mailde |

### `attachment`
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `message` * | `message` | |
| `file_name` *, `content_type` *, `size` * | | Dosyanın kendisi diskte durur |
| `sha256` * | metin | |
| `scan` * | `pending`, `clean`, `infected`, `failed` | Yalnızca `clean` indirilebilir |

### `ticket_event`: durum ve üstlenen değişiklikleri
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `ticket` *, `actor` | bağ | |
| `field` *, `old_value`, `new_value` | metin | |

### `inbound_mail`: kutudan okunan her mail
| Alan | Tür | Açıklama |
| --- | --- | --- |
| `mailbox` *, `uid_validity` *, `uid` * | | Üçü birlikte tekil, aynı mail iki kez işlenmez |
| `message` | `message` | |
| `status` * | `new`, `done`, `quarantined` | |
| `attempts` *, `error` | sayı, metin | Üç denemede olmazsa karantina |

## Ortak kurallar

- Müşterisi olan bir kayıt varken müşteri silinemez, durumu `left` yapılır.
- Zamanlar UTC saklanır, ekranda Türkiye saati gösterilir.
- Kısıtlar yalnızca kodda değil veritabanında da durur.
- Müşterilerin sunucu şifreleri hiçbir tabloda tutulmaz.
