"""vCenter'ın kopyası (ADR 0007). Bu tabloları eşitleme worker'ı doldurur."""

from typing import ClassVar

from django.contrib.postgres.fields import ArrayField
from django.db import models

from customers.models import Customer
from customers.scoping import CustomerOwned


class Folder(CustomerOwned):
    # Adı değişse de aynı kalan vCenter kimliği.
    moid = models.CharField(max_length=100, unique=True)
    name = models.CharField("ad", max_length=255)
    path = models.TextField("yol")  # ekranda gösterilir: "Müşteriler / Kuzey Lojistik"
    parent = models.ForeignKey("self", null=True, on_delete=models.SET_NULL, related_name="+")
    # Yönetici onaylayana kadar boş. Alt folder'lar en yakın üsttekinin müşterisine aittir.
    customer = models.ForeignKey(Customer, null=True, on_delete=models.SET_NULL, related_name="+")
    missing_since = models.DateTimeField("vCenter'da görünmüyor", null=True)

    class Meta(CustomerOwned.Meta):
        ordering: ClassVar = ["path"]

    def __str__(self) -> str:
        return self.path


class VirtualMachine(CustomerOwned):
    # Makine adı değişse de aynı kalır.
    instance_uuid = models.UUIDField(unique=True)
    moid = models.CharField(max_length=100)
    name = models.CharField("ad", max_length=255)
    folder = models.ForeignKey(
        Folder, null=True, on_delete=models.SET_NULL, related_name="machines"
    )
    # Folder'dan hesaplanır (services.assign_owners), elle yazılmaz. Boşsa yalnızca yönetici görür.
    customer = models.ForeignKey(Customer, null=True, on_delete=models.SET_NULL, related_name="+")
    is_on = models.BooleanField("çalışıyor")
    cpu = models.PositiveIntegerField()
    memory_mb = models.PositiveIntegerField()
    disk_gb = models.PositiveIntegerField()
    # Bunu makinenin kendisi söyler, yanlış olabilir. IP kaydı sayılmaz, yalnızca öneridir.
    seen_ips = ArrayField(models.GenericIPAddressField(), default=list)
    missing_since = models.DateTimeField("vCenter'da görünmüyor", null=True)

    class Meta(CustomerOwned.Meta):
        ordering: ClassVar = ["name"]

    def __str__(self) -> str:
        return self.name


class SyncRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Okunuyor"
        OK = "ok", "Tamam"
        FAILED = "failed", "Başarısız"

    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.RUNNING)
    error = models.TextField(blank=True)

    class Meta:
        ordering: ClassVar = ["-id"]

    def __str__(self) -> str:
        return f"{self.started_at} {self.status}"
