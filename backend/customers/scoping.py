"""Kim hangi firmanın kaydını görür (ADR 0005). Firmaya bağlı her tablo buradan türer."""

from typing import Any, ClassVar, Self

from django.db import models

from accounts.models import User


class ScopedManager(models.Manager[Any]):
    """`for_user` yazılmadan sorgulanırsa boş döner: süzgeç unutulursa veri sızmaz."""

    def get_queryset(self) -> models.QuerySet[Any]:
        return super().get_queryset().none()

    def for_user(self, user: User) -> models.QuerySet[Any]:
        rows = super().get_queryset()
        if user.is_admin:
            return rows
        if not user.is_active:
            return rows.none()
        return rows.filter(**{f"{self.model.customer_path}__in": assigned_customer_ids(user)})


def assigned_customer_ids(user: User) -> models.QuerySet[Any, Any]:
    from customers.models import Assignment

    return Assignment.unscoped.filter(user=user).values("customer_id")


class CustomerOwned(models.Model):
    # Bu tablodan firmaya giden yol.
    customer_path: ClassVar[str] = "customer"

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects: ClassVar[ScopedManager] = ScopedManager()
    # Süzgeçsiz erişim. Yalnızca kullanıcıya veri dönmeyen yerde kullan.
    unscoped: ClassVar[models.Manager[Self]] = models.Manager()

    class Meta:
        abstract = True
        # Tekillik kontrolü ve yetkisi zaten sorulmuş firmanın alt kayıtları bunu kullanır.
        default_manager_name = "unscoped"
