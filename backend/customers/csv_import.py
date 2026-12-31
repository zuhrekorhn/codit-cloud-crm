"""CSV ile toplu giriş. Ya dosyanın tamamı girer ya hiçbiri.

Aynı firma adı birden çok satırda geçebilir: firma bilgisi ilk satırdan alınır, her satır o
firmaya bir yetkili ekler.
"""

import csv
import io
from datetime import date, datetime
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest

from accounts.models import User
from customers.models import Contact, Customer
from customers.services import create_customer, save_contact

MAX_BYTES = 1024 * 1024
MAX_ROWS = 2000

CUSTOMER_COLUMNS = {
    "Firma adı": "name",
    "Ticari unvan": "legal_name",
    "Vergi dairesi": "tax_office",
    "Vergi numarası": "tax_number",
    "Telefon": "phone",
    "Adres": "address",
    "Durum": "status",
    "Destek": "support_level",
    "Yedekleme": "backup",
    "Sözleşme başlangıcı": "contract_start",
    "Sözleşme bitişi": "contract_end",
    "Not": "notes",
}
DOMAINS = "Mail alan adları"
CONTACT_COLUMNS = {
    "Yetkili adı": "full_name",
    "Yetkili görevi": "job_title",
    "Yetkili e-postası": "email",
    "Yetkili telefonu": "phone",
}
APPROVES = "Şifre onayı"
COLUMNS = [*CUSTOMER_COLUMNS, DOMAINS, *CONTACT_COLUMNS, APPROVES]
REQUIRED = ["Firma adı", "Yetkili adı", "Yetkili e-postası"]
CHOICES = {
    "Durum": Customer.Status,
    "Destek": Customer.SupportLevel,
    "Yedekleme": Customer.Backup,
}

Errors = list[dict[str, Any]]


class CsvImportError(Exception):
    def __init__(self, errors: Errors) -> None:
        self.errors = errors
        super().__init__("CSV alınamadı")


def fold(value: str) -> str:
    """Türkçe büyük küçük harfi ayırmadan karşılaştırmak için."""
    return " ".join(value.replace("I", "ı").replace("İ", "i").lower().split())


def template() -> str:
    # Baştaki işaret Excel'in Türkçe harfleri doğru açması için.
    return "\ufeff" + ";".join(COLUMNS) + "\r\n"


def _read(content: bytes) -> list[tuple[int, dict[str, str]]]:
    def stop(message: str, line: int = 1) -> CsvImportError:
        return CsvImportError([{"line": line, "message": message}])

    if len(content) > MAX_BYTES:
        raise stop("Dosya 1 MB'tan büyük.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1254", errors="replace")  # Excel'in Türkçe CSV'si
    if "\x00" in text:
        raise stop("Bu bir CSV dosyası değil. Excel'de CSV olarak kaydedip yeniden dene.")
    header = text.split("\n", 1)[0]
    reader = csv.reader(io.StringIO(text), delimiter=";" if ";" in header else ",")
    known = {fold(c): c for c in COLUMNS}
    try:
        names = [known.get(fold(n), n.strip()) for n in next(reader, [])]
        unknown = [n for n in names if n and n not in COLUMNS]
        missing = [n for n in REQUIRED if n not in names]
        if missing:
            raise stop("Eksik sütun: " + ", ".join(missing))
        if unknown:
            raise stop("Tanımadığım sütun: " + ", ".join(unknown))
        rows = []
        for values in reader:
            if any(v.strip() for v in values[len(names) :]):
                raise stop("Bu satırda başlıktan fazla sütun var.", reader.line_num)
            if any(v.strip() for v in values):
                cells = {n: v.strip() for n, v in zip(names, values, strict=False) if n}
                rows.append((reader.line_num, cells))
    except csv.Error as error:
        raise stop("Dosya okunamadı. Excel'de CSV olarak kaydedip yeniden dene.") from error
    if not rows:
        raise stop("Dosyada müşteri yok.")
    if len(rows) > MAX_ROWS:
        raise stop(f"Dosyada en çok {MAX_ROWS} satır olabilir.")
    return rows


def _date(value: str) -> date:
    for pattern in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, pattern).date()  # noqa: DTZ007
        except ValueError:
            continue
    raise ValueError(f"Tarih anlaşılmadı: {value}. Örnek: 31.12.2026")


def _customer(row: dict[str, str]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for column, field in CUSTOMER_COLUMNS.items():
        value = row.get(column, "")
        if not value:
            continue
        if column in CHOICES:
            options = {fold(str(label)): key for key, label in CHOICES[column].choices}
            if fold(value) not in options:
                labels = ", ".join(str(label) for label in CHOICES[column].labels)
                raise ValueError(f"{column} anlaşılmadı: {value}. Yazılabilenler: {labels}")
            data[field] = options[fold(value)]
        elif field.startswith("contract_"):
            data[field] = _date(value)
        else:
            data[field] = value
    return data


def _contact(row: dict[str, str]) -> dict[str, Any]:
    answer = fold(row.get(APPROVES, ""))
    if answer not in {"", "evet", "hayır"}:
        raise ValueError(f"{APPROVES} sütununa Evet ya da Hayır yazılmalı.")
    data: dict[str, Any] = {f: row.get(c, "") for c, f in CONTACT_COLUMNS.items()}
    return {**data, "can_approve_access": answer == "evet"}


def import_customers(
    request: HttpRequest, actor: User, content: bytes, *, dry_run: bool
) -> tuple[int, int]:
    """Eklenen firma ve yetkili sayısını döner. dry_run her şeyi dener ama kaydetmez."""
    groups: dict[str, list[tuple[int, dict[str, str]]]] = {}
    errors: Errors = []
    for line, row in _read(content):
        if row.get("Firma adı"):
            groups.setdefault(fold(row["Firma adı"]), []).append((line, row))
        else:
            errors.append({"line": line, "message": "Firma adı boş."})
    contact_count = 0
    with transaction.atomic():
        for rows in groups.values():
            line = rows[0][0]
            try:
                data = _customer(rows[0][1])
                domains = rows[0][1].get(DOMAINS, "").replace(",", " ").split()
                with transaction.atomic():
                    first = _contact(rows[0][1])
                    customer = create_customer(request, actor, data, domains, [first], "csv")
                    # `line` hata çıkarsa kişinin doğru satırı görmesi için ilerler.
                    for line, row in rows[1:]:  # noqa: B007
                        save_contact(request, actor, Contact(customer=customer), _contact(row))
                contact_count += len(rows)
            except ValueError as error:
                errors.append({"line": line, "message": str(error)})
            except ValidationError as error:
                errors += [{"line": line, "message": m} for m in describe(error)]
        if errors or dry_run:
            transaction.set_rollback(True)
    if errors:
        raise CsvImportError(sorted(errors, key=lambda e: e["line"]))
    return len(groups), contact_count


def describe(error: ValidationError) -> list[str]:
    """Doğrulama hatasını, hangi alan olduğu anlaşılan cümlelere çevirir."""
    if not hasattr(error, "error_dict"):
        return list(error.messages)
    result = []
    for field, items in error.error_dict.items():
        for item in items:
            text = " ".join(item.messages)
            generic = item.code in {"blank", "null", "invalid", "max_length", "invalid_choice"}
            result.append(f"{FIELD_LABELS.get(field, field)}: {text}" if generic else text)
    return result


FIELD_LABELS = {
    **{field: column for column, field in CUSTOMER_COLUMNS.items()},
    "full_name": "Ad soyad",
    "email": "E-posta",
    "job_title": "Görev",
    "domain": "Mail alan adı",
}
