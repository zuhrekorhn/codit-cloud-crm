"""Eşitleme worker'ının işleri (ADR 0004). Çalıştırmak için:

uv run manage.py procrastinate worker --queues=vcenter --concurrency=1 --delete-jobs=successful
"""

from contextlib import suppress

from django.db import transaction
from procrastinate import JobContext
from procrastinate.contrib.django import app
from procrastinate.exceptions import AlreadyEnqueued
from procrastinate.jobs import Status

QUEUE = "vcenter"


# lock: aynı anda bir okuma. queueing_lock: sırada en çok bir okuma, düğmeye art arda basılsa da.
@app.periodic(cron="*/15 * * * *")
@app.task(queue=QUEUE, lock="vcenter.sync", queueing_lock="vcenter.sync")
def sync(timestamp: int | None = None) -> None:
    # Burada import edilir: API de bu dosyayı yükler ama vCenter kütüphanesine ihtiyacı yok.
    from vcenter.sync import run

    run()


@app.periodic(cron="*/5 * * * *")
@app.task(queue=QUEUE, queueing_lock="vcenter.release_stalled", pass_context=True)
async def release_stalled(context: JobContext, timestamp: int) -> None:
    """Çöken worker'ın yarım bıraktığı okuma kilidi tutar ve sonrakileri bekletir. Onu bırakır.

    Yarım okumayı yeniden denemem, sıradaki okuma zaten her şeyi baştan okur.
    """
    manager = context.app.job_manager
    for job in await manager.get_stalled_jobs(queue=QUEUE):
        await manager.finish_job(job, status=Status.FAILED, delete_job=False)


def request_sync() -> None:
    # Sırada zaten bir okuma varsa ikincisi eklenmez.
    with suppress(AlreadyEnqueued), transaction.atomic():
        sync.defer()
