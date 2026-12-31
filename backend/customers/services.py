"""Müşteri kayıtlarını değiştiren işler. Panel de CSV de buradan geçer, kurallar tek yerde."""

from collections.abc import Iterable
from typing import Any

from django.db import models, transaction
from django.http import HttpRequest

from accounts.audit import record
from accounts.models import User
from customers.models import Assignment, Contact, Customer, CustomerDomain

# Denetim kaydı silinemez. Bu yüzden kişisel bilginin kendisini değil, yalnızca hangi alanın
# değiştiğini yazarım. Değeri yazılan alanlar bunlar:
LOGGED_VALUES = {
    "status",
    "support_level",
    "backup",
    "contract_start",
    "contract_end",
    "can_approve_access",
    "is_active",
}


def _apply(instance: models.Model, data: dict[str, Any]) -> dict[str, Any]:
    """Alanları yazar, denetim kaydı için neyin değiştiğini döner."""
    changes: dict[str, Any] = {}
    for name, value in data.items():
        old = getattr(instance, name)
        if old == value:
            continue
        setattr(instance, name, value)
        changes[name] = [_plain(old), _plain(value)] if name in LOGGED_VALUES else "değişti"
    return changes


def _plain(value: Any) -> Any:
    return value if value is None or isinstance(value, bool) else str(value)


def normalize_domain(value: str) -> str:
    return value.strip().lower().removeprefix("@").rstrip(".")


def _set_domains(customer: Customer, domains: Iterable[str]) -> bool:
    wanted = {d for d in map(normalize_domain, domains) if d}
    current = set(customer.domains.values_list("domain", flat=True))
    customer.domains.filter(domain__in=current - wanted).delete()
    for domain in sorted(wanted - current):
        row = CustomerDomain(customer=customer, domain=domain)
        row.full_clean()
        row.save()
    return wanted != current


@transaction.atomic
def create_customer(
    request: HttpRequest,
    actor: User,
    data: dict[str, Any],
    domains: Iterable[str],
    contacts: Iterable[dict[str, Any]],
    source: str = "panel",
) -> Customer:
    customer = Customer(**data)
    customer.full_clean()
    customer.save()
    _set_domains(customer, domains)
    for contact in contacts:
        save_contact(request, actor, Contact(customer=customer), contact)
    record(
        "customer.created",
        actor=actor,
        request=request,
        target=customer,
        customer_id=customer.pk,
        source=source,
    )
    return customer


@transaction.atomic
def update_customer(
    request: HttpRequest,
    actor: User,
    customer: Customer,
    data: dict[str, Any],
    domains: Iterable[str],
) -> None:
    changes = _apply(customer, data)
    customer.full_clean()
    customer.save()
    if _set_domains(customer, domains):
        changes["domains"] = "değişti"
    if changes:
        record(
            "customer.updated",
            actor=actor,
            request=request,
            target=customer,
            customer_id=customer.pk,
            **changes,
        )


@transaction.atomic
def save_contact(request: HttpRequest, actor: User, contact: Contact, data: dict[str, Any]) -> None:
    created = contact.pk is None
    changes = _apply(contact, data)
    contact.full_clean()
    contact.save()
    if created:
        changes = {"can_approve_access": contact.can_approve_access}
    if changes:
        record(
            "contact.created" if created else "contact.updated",
            actor=actor,
            request=request,
            target=contact,
            customer_id=contact.customer_id,
            **changes,
        )


@transaction.atomic
def set_assignments(
    request: HttpRequest, actor: User, user: User, customer_ids: Iterable[int]
) -> None:
    User.objects.select_for_update().get(pk=user.pk)  # aynı anda iki atama karışmasın
    wanted = set(customer_ids)
    current = set(Assignment.unscoped.filter(user=user).values_list("customer_id", flat=True))
    Assignment.unscoped.filter(user=user, customer_id__in=current - wanted).delete()
    Assignment.unscoped.bulk_create(
        Assignment(user=user, customer_id=pk, assigned_by=actor) for pk in wanted - current
    )
    for action, ids in (
        ("assignment.added", wanted - current),
        ("assignment.removed", current - wanted),
    ):
        for pk in sorted(ids):
            record(action, actor=actor, request=request, target=user, customer_id=pk)
