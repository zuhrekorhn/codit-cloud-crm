from datetime import datetime
from typing import Any

from django.db.models import Count, Q
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError
from procrastinate.contrib.django.models import ProcrastinateJob

from accounts.auth import AdminSession, session_user
from accounts.models import User
from customers.models import Customer
from vcenter import services, tasks
from vcenter.models import Folder, SyncRun, VirtualMachine

router = Router(tags=["vcenter"])
ADMIN_ONLY = AdminSession()


class SyncState(Schema):
    last_read_at: datetime | None  # son başarılı okuma
    reading: bool  # okuma sırada ya da sürüyor
    error: str | None  # son okuma başarısızsa nedeni, yalnızca yöneticiye


class Machine(Schema):
    id: int
    name: str
    is_on: bool
    cpu: int
    memory_mb: int
    disk_gb: int
    seen_ips: list[str]
    missing_since: datetime | None


class FolderRow(Schema):
    id: int
    path: str
    name: str
    machines: int  # yalnızca doğrudan içindekiler
    customer_id: int | None  # yöneticinin bağladığı müşteri
    inherited_customer_id: int | None  # kendisi bağlı değilse üst folder'dan gelen
    suggested_customer_id: int | None


class LooseMachine(Schema):
    id: int
    name: str
    folder: str | None


class FolderList(Schema):
    folders: list[FolderRow]
    loose_machines: list[LooseMachine]  # müşterisi belli olmayan makineler


class FolderMatch(Schema):
    customer_id: int | None


def _state(user: User) -> dict[str, Any]:
    good = SyncRun.objects.filter(status=SyncRun.Status.OK).first()
    last = SyncRun.objects.exclude(status=SyncRun.Status.RUNNING).first()
    waiting = ProcrastinateJob.objects.filter(
        task_name=tasks.sync.name, status__in=["todo", "doing"]
    )
    return {
        "last_read_at": good.finished_at if good else None,
        "reading": waiting.exists(),
        "error": last.error or None if last and user.is_admin else None,
    }


@router.get("/vcenter/state", response=SyncState)
def sync_state(request: HttpRequest) -> dict[str, Any]:
    return _state(session_user(request))


@router.post("/vcenter/sync", response=SyncState)
def sync_now(request: HttpRequest) -> dict[str, Any]:
    """Okumayı sıraya koyar. vCenter'a API değil, eşitleme worker'ı bağlanır."""
    tasks.request_sync()
    return _state(session_user(request))


@router.get("/customers/{int:customer_id}/machines", response=list[Machine])
def customer_machines(request: HttpRequest, customer_id: int) -> Any:
    user = session_user(request)
    customer = get_object_or_404(Customer.objects.for_user(user), pk=customer_id)
    return VirtualMachine.objects.for_user(user).filter(customer=customer)


@router.get("/vcenter/folders", response=FolderList, auth=ADMIN_ONLY)
def list_folders(request: HttpRequest) -> dict[str, Any]:
    user = session_user(request)
    customers = list(Customer.objects.for_user(user).values_list("pk", "name"))
    owners = services.owners()
    folders = (
        Folder.objects.for_user(user)
        .filter(missing_since=None)
        .annotate(count=Count("machines", filter=Q(machines__missing_since=None)))
    )
    loose = (
        VirtualMachine.objects.for_user(user)
        .filter(customer=None, missing_since=None)
        .select_related("folder")
    )
    return {
        "folders": [
            {
                "id": f.pk,
                "path": f.path,
                "name": f.name,
                "machines": f.count,
                "customer_id": f.customer_id,
                "inherited_customer_id": None if f.customer_id else owners[f.pk],
                "suggested_customer_id": None
                if owners[f.pk]
                else services.suggest(f.name, customers),
            }
            for f in folders
        ],
        "loose_machines": [
            {"id": m.pk, "name": m.name, "folder": m.folder.path if m.folder else None}
            for m in loose
        ],
    }


@router.put("/vcenter/folders/{int:folder_id}", response=FolderList, auth=ADMIN_ONLY)
def match_folder(request: HttpRequest, folder_id: int, payload: FolderMatch) -> dict[str, Any]:
    user = session_user(request)
    folder = get_object_or_404(Folder.objects.for_user(user), pk=folder_id)
    customer = None
    if payload.customer_id is not None:
        customer = Customer.objects.for_user(user).filter(pk=payload.customer_id).first()
        if customer is None:
            raise HttpError(400, "Bu müşteri artık yok. Sayfayı yenile.")
    services.match_folder(request, user, folder, customer)
    return list_folders(request)
