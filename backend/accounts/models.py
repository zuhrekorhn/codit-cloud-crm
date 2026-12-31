from typing import Any, ClassVar

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower


class UserManager(BaseUserManager["User"]):
    def create_user(self, email: str, password: str | None = None, **extra: Any) -> "User":
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra: Any) -> "User":
        return self.create_user(email, password, role=User.Role.ADMIN, **extra)


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Yönetici"
        TECHNICIAN = "technician", "Teknik"

    email = models.EmailField("e-posta", unique=True)
    full_name = models.CharField("ad soyad", max_length=150)
    role = models.CharField("yetki", max_length=20, choices=Role, default=Role.TECHNICIAN)
    can_triage = models.BooleanField("eşleşmeyen ticket'ları görebilir", default=False)
    is_active = models.BooleanField(
        "etkin", default=True, help_text="Ayrılan kişiyi silme, bunu kapat."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["full_name"]

    class Meta:
        verbose_name = "kullanıcı"
        verbose_name_plural = "kullanıcılar"
        constraints: ClassVar = [
            models.UniqueConstraint(Lower("email"), name="user_email_ci_unique"),
            models.CheckConstraint(
                condition=models.Q(role__in=["admin", "technician"]), name="user_role_valid"
            ),
        ]

    def __str__(self) -> str:
        return self.full_name

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @property
    def is_admin(self) -> bool:
        return self.is_active and self.role == self.Role.ADMIN

    # Django'nun yönetim ekranı bu üçünü sorar.
    @property
    def is_staff(self) -> bool:
        return self.is_admin

    def has_perm(self, perm: str, obj: object = None) -> bool:
        return self.is_admin

    def has_module_perms(self, app_label: str) -> bool:
        return self.is_admin


class AuditLog(models.Model):
    """Kim ne yaptı. Yalnızca eklenir: veritabanı değiştirmeyi ve silmeyi reddeder."""

    created_at = models.DateTimeField("zaman", auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        User, verbose_name="kişi", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    action = models.CharField("işlem", max_length=60, db_index=True)
    target_type = models.CharField(max_length=60, blank=True)
    target_id = models.CharField(max_length=60, blank=True)
    customer_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField("ayrıntı", default=dict, blank=True)

    class Meta:
        verbose_name = "denetim kaydı"
        verbose_name_plural = "denetim kayıtları"
        ordering: ClassVar = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.action} ({self.created_at:%d.%m.%Y %H:%M})"
