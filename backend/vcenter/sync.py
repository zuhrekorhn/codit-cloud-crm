"""vCenter'dan okunanı veritabanına yazar. Yalnızca eşitleme worker'ı kullanır."""

import logging
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from vcenter.client import Snapshot, VcenterError, read
from vcenter.models import Folder, SyncRun, VirtualMachine
from vcenter.services import assign_owners, lock_owners

logger = logging.getLogger(__name__)

KEEP_RUNS = timedelta(days=30)


def run() -> None:
    """Aynı anda bir tane çalışır, bunu tasks.py'deki kilit sağlar."""
    now = timezone.now()
    SyncRun.objects.filter(status=SyncRun.Status.RUNNING).update(
        status=SyncRun.Status.FAILED, finished_at=now, error="Okuma yarıda kesildi."
    )
    current = SyncRun.objects.create()
    try:
        save_snapshot(read())
    except VcenterError as error:
        logger.warning("vCenter okunamadı: %s", error)
        _finish(current, SyncRun.Status.FAILED, str(error))
    except Exception:
        _finish(current, SyncRun.Status.FAILED, "Beklenmeyen bir hata oldu, ayrıntısı log'da.")
        raise
    else:
        _finish(current, SyncRun.Status.OK)
        SyncRun.objects.filter(started_at__lt=now - KEEP_RUNS).delete()


def _finish(current: SyncRun, status: SyncRun.Status, error: str = "") -> None:
    current.status, current.error, current.finished_at = status, error, timezone.now()
    current.save()


@transaction.atomic
def save_snapshot(snapshot: Snapshot) -> None:
    """Ya hepsi yazılır ya hiçbiri. Görünmeyen kayıt silinmez, ne zamandır görünmediği yazılır."""
    lock_owners()
    if not snapshot.machines and VirtualMachine.unscoped.filter(missing_since=None).exists():
        # Yetkisi alınan hesap hata almaz, boş liste görür.
        raise VcenterError("vCenter hiç makine göstermedi. Hesabın yetkisi değişmiş olabilir.")
    now = timezone.now()
    folders = _save_folders(snapshot, now)
    _save_machines(snapshot, folders, now)
    assign_owners()


def _save_folders(snapshot: Snapshot, now: datetime) -> dict[str, int]:
    ids: dict[str, int] = {}
    for info in snapshot.folders:
        folder, _ = Folder.unscoped.update_or_create(
            moid=info.moid,
            defaults={
                "name": info.name,
                "path": info.path,
                "parent_id": ids[info.parent] if info.parent else None,
                "missing_since": None,
            },
        )
        ids[info.moid] = folder.pk
    Folder.unscoped.filter(missing_since=None).exclude(moid__in=ids).update(missing_since=now)
    return ids


def _save_machines(snapshot: Snapshot, folders: dict[str, int], now: datetime) -> None:
    rows = [
        VirtualMachine(
            instance_uuid=m.uuid,
            moid=m.moid,
            name=m.name,
            folder_id=folders[m.folder] if m.folder else None,
            is_on=m.is_on,
            cpu=m.cpu,
            memory_mb=m.memory_mb,
            disk_gb=m.disk_gb,
            seen_ips=list(m.ips),
        )
        for m in snapshot.machines
    ]
    # customer yazılmaz, assign_owners hesaplar.
    kept = {"id", "instance_uuid", "customer", "created_at"}
    VirtualMachine.unscoped.bulk_create(
        rows,
        update_conflicts=True,
        unique_fields=["instance_uuid"],
        update_fields=[f.name for f in VirtualMachine._meta.fields if f.name not in kept],
    )
    seen = [m.uuid for m in snapshot.machines]
    VirtualMachine.unscoped.filter(missing_since=None).exclude(instance_uuid__in=seen).exclude(
        moid__in=snapshot.unreadable
    ).update(missing_since=now)
