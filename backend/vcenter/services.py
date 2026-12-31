"""Hangi makine hangi müşterinin: folder eşleştirme."""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable

from django.db import connection, transaction
from django.http import HttpRequest

from accounts.audit import record
from accounts.models import User
from customers.models import Customer
from vcenter.models import Folder, VirtualMachine

LOCK_ID = 7_000_001
# Firma adını ayırt etmeyen parçalar: "Kuzey Lojistik San. ve Tic. A.Ş." ile "kuzey-lojistik" aynı.
FILLER = frozenset("a as s san sanayi sti sirketi anonim limited ltd tic ticaret ve".split())  # noqa: SIM905


def lock_owners() -> None:
    """Okuma ile eşleştirme aynı anda çalışıp eski bilgiyle sahip yazmasın. İşlem bitince kalkar."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [LOCK_ID])


def owners() -> dict[int, int | None]:
    """Folder'ın müşterisi: kendisininki, yoksa en yakın eşleşmiş üst folder'ınki."""
    rows = Folder.unscoped.values_list("pk", "parent_id", "customer_id")
    folders = {pk: (parent, customer) for pk, parent, customer in rows}

    def owner(pk: int | None) -> int | None:
        while pk is not None:
            pk, customer = folders[pk]
            if customer is not None:
                return customer
        return None

    return {pk: owner(pk) for pk in folders}


def assign_owners() -> None:
    folder_owner = owners()
    changed: dict[int | None, list[int]] = defaultdict(list)
    machines = VirtualMachine.unscoped.values_list("pk", "folder_id", "customer_id")
    for pk, folder_id, customer_id in machines:
        owner = folder_owner[folder_id] if folder_id is not None else None
        if owner != customer_id:
            changed[owner].append(pk)
    for owner, ids in changed.items():
        VirtualMachine.unscoped.filter(pk__in=ids).update(customer_id=owner)


@transaction.atomic
def match_folder(
    request: HttpRequest, actor: User, folder: Folder, customer: Customer | None
) -> None:
    """customer boşsa eşleşmeyi kaldırır."""
    lock_owners()
    folder.refresh_from_db()
    old, new = folder.customer_id, customer.pk if customer else None
    if old == new:
        return
    folder.customer = customer
    folder.save()
    assign_owners()
    for action, customer_id in (("folder.unmatched", old), ("folder.matched", new)):
        if customer_id is not None:
            record(action, actor=actor, request=request, target=folder, customer_id=customer_id)


def _words(name: str) -> tuple[str, ...]:
    plain = unicodedata.normalize("NFD", name.replace("ı", "i").replace("İ", "i").lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return tuple(word for word in re.findall(r"[a-z0-9]+", plain) if word not in FILLER)


def suggest(folder_name: str, customers: Iterable[tuple[int, str]]) -> int | None:
    """Adı uyan tek müşteri varsa onu önerir. İki aday varsa susar, yanlış öneri onaylanabilir."""
    wanted = _words(folder_name)
    if not wanted:
        return None
    exact, close = [], []
    for pk, name in customers:
        words = _words(name)
        if words == wanted:
            exact.append(pk)
        elif words and (words[: len(wanted)] == wanted or wanted[: len(words)] == words):
            close.append(pk)
    found = exact or close
    return found[0] if len(found) == 1 else None
