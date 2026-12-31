from typing import Any

from allauth.account.adapter import get_adapter
from django.http import HttpRequest

from accounts.models import AuditLog, User


def record(
    action: str,
    *,
    actor: User | None = None,
    request: HttpRequest | None = None,
    target: Any = None,
    customer_id: int | None = None,
    **details: Any,
) -> None:
    """Denetim kaydına bir satır ekler. details içine şifre ya da mail içeriği yazma."""
    AuditLog.objects.create(
        action=action,
        actor=actor,
        target_type=target._meta.model_name if target is not None else "",
        target_id=str(target.pk) if target is not None else "",
        customer_id=customer_id,
        ip=get_adapter().get_client_ip(request) if request is not None else None,
        details=details,
    )
