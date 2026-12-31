from typing import Any, ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import DomainNameValidator, MaxLengthValidator
from django.db import models

from accounts.models import User
from customers.scoping import CustomerOwned

# Herkesin açabildiği adresler bir firmayı göstermez.
PUBLIC_MAIL_DOMAINS = frozenset(
    [
        "gmail.com",
        "googlemail.com",
        "hotmail.com",
        "hotmail.com.tr",
        "outlook.com",
        "outlook.com.tr",
        "live.com",
        "msn.com",
        "windowslive.com",
        "yahoo.com",
        "yahoo.com.tr",
        "ymail.com",
        "icloud.com",
        "me.com",
        "mac.com",
        "yandex.com",
        "yandex.com.tr",
        "yandex.ru",
        "mail.ru",
        "mynet.com",
        "superonline.com",
        "ttmail.com",
        "proton.me",
        "protonmail.com",
        "gmx.com",
        "gmx.de",
        "gmx.net",
        "aol.com",
        "zoho.com",
        "tutanota.com",
        "mail.com",
    ]
)


class Customer(CustomerOwned):
    customer_path = "pk"

    class Status(models.TextChoices):
        ACTIVE = "active", "Aktif"
        TRIAL = "trial", "Deneme"
        SUSPENDED = "suspended", "Askıda"
        LEFT = "left", "Ayrıldı"

    class SupportLevel(models.TextChoices):
        BUSINESS_HOURS = "business_hours", "Mesai saatleri"
        ALWAYS = "always", "7/24"

    class Backup(models.TextChoices):
        NONE = "none", "Yok"
        DAILY = "daily", "Günlük"
        WEEKLY = "weekly", "Haftalık"

    name = models.CharField("firma adı", max_length=150)
    legal_name = models.CharField("ticari unvan", max_length=250, blank=True)
    tax_office = models.CharField("vergi dairesi", max_length=100, blank=True)
    tax_number = models.CharField("vergi numarası", max_length=20, blank=True)
    phone = models.CharField("telefon", max_length=40, blank=True)
    address = models.TextField("adres", blank=True, validators=[MaxLengthValidator(500)])
    status = models.CharField("durum", max_length=20, choices=Status, default=Status.ACTIVE)
    support_level = models.CharField(
        "destek", max_length=20, choices=SupportLevel, default=SupportLevel.BUSINESS_HOURS
    )
    backup = models.CharField("yedekleme", max_length=20, choices=Backup, default=Backup.NONE)
    contract_start = models.DateField("sözleşme başlangıcı", null=True, blank=True)
    contract_end = models.DateField("sözleşme bitişi", null=True, blank=True)
    notes = models.TextField("not", blank=True, validators=[MaxLengthValidator(5000)])

    class Meta(CustomerOwned.Meta):
        verbose_name = "müşteri"
        ordering: ClassVar = ["name"]
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["name"],
                name="customer_name_unique",
                violation_error_message="Bu adla bir müşteri zaten var.",
            ),
            models.CheckConstraint(
                condition=models.Q(contract_end__gte=models.F("contract_start"))
                | models.Q(contract_start=None)
                | models.Q(contract_end=None),
                name="customer_contract_dates",
                violation_error_message="Sözleşme bitişi başlangıçtan önce olamaz.",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class CustomerDomain(CustomerOwned):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="domains")
    domain = models.CharField(
        "mail alan adı",
        max_length=253,
        validators=[DomainNameValidator(message="Geçerli bir mail alan adı değil.")],
    )

    class Meta(CustomerOwned.Meta):
        ordering: ClassVar = ["domain"]
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["domain"],
                name="customer_domain_unique",
                violation_error_message="Bu mail alan adı başka bir müşteride kayıtlı.",
            )
        ]

    def __str__(self) -> str:
        return self.domain

    def clean(self) -> None:
        if self.domain in PUBLIC_MAIL_DOMAINS:
            raise ValidationError(
                {"domain": f"{self.domain} herkese açık bir adres, bir firmaya bağlanamaz."}
            )


class Contact(CustomerOwned):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="contacts")
    full_name = models.CharField("ad soyad", max_length=150)
    job_title = models.CharField("görev", max_length=100, blank=True)
    email = models.EmailField("e-posta")
    phone = models.CharField("telefon", max_length=40, blank=True)
    can_approve_access = models.BooleanField("şifre ve erişim talebi onaylayabilir", default=False)
    is_active = models.BooleanField("firmada çalışıyor", default=True)

    class Meta(CustomerOwned.Meta):
        verbose_name = "yetkili"
        ordering: ClassVar = ["-is_active", "id"]
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["customer", "email"],
                name="contact_email_unique",
                violation_error_message="Bu e-posta bu müşteride zaten kayıtlı.",
            ),
            models.CheckConstraint(
                condition=models.Q(is_active=True) | models.Q(can_approve_access=False),
                name="contact_left_cannot_approve",
                violation_error_message="Firmadan ayrılan kişi şifre ve erişim onayı veremez.",
            ),
        ]

    def __str__(self) -> str:
        return self.full_name

    def clean_fields(self, exclude: Any = None) -> None:
        self.email = self.email.strip().lower()
        super().clean_fields(exclude=exclude)


class Assignment(CustomerOwned):
    """Teknik kullanıcı yalnızca burada adı geçen firmaları görür."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="assignments")
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="assignments")
    assigned_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta(CustomerOwned.Meta):
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["user", "customer"], name="assignment_unique")
        ]

    def __str__(self) -> str:
        return f"{self.user_id} → {self.customer_id}"
