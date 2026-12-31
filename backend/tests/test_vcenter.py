import subprocess
import sys
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.utils import timezone
from procrastinate.contrib.django.models import ProcrastinateJob
from pyVmomi import vim

from accounts.models import AuditLog, User
from customers.models import Assignment, Customer
from tests.conftest import signed_in
from vcenter import client, sync
from vcenter.client import (
    FIELDS,
    FolderInfo,
    MachineInfo,
    Snapshot,
    VcenterError,
    build,
    check_privileges,
    clean_ips,
)
from vcenter.models import Folder, SyncRun, VirtualMachine
from vcenter.services import suggest
from vcenter.sync import save_snapshot


def folder(moid: str, parent: str | None = None, name: str = "") -> FolderInfo:
    return FolderInfo(moid=moid, name=name or moid, path=name or moid, parent=parent)


def machine(name: str, folder: str | None = None, uuid: UUID | None = None) -> MachineInfo:
    return MachineInfo(
        uuid=uuid or uuid4(),
        moid=f"vm-{name}",
        name=name,
        folder=folder,
        is_on=True,
        cpu=2,
        memory_mb=4096,
        disk_gb=50,
        ips=("10.0.0.5",),
    )


def customer(name: str) -> Customer:
    return Customer.unscoped.create(name=name)


def owner(name: str) -> str | None:
    found = VirtualMachine.unscoped.select_related("customer").get(name=name).customer
    return found.name if found else None


# --- Ham bilgiyi çevirmek ---


def ref(moid: str) -> Any:
    return SimpleNamespace(_GetMoId=lambda: moid)


def raw(**kinds: dict[str, dict[str, Any]]) -> Any:
    names = {"dc": vim.Datacenter, "folder": vim.Folder, "app": vim.VirtualApp}
    names["vm"] = vim.VirtualMachine
    return {kind: kinds.get(name, {}) for name, kind in names.items()}


def raw_vm(**props: Any) -> dict[str, Any]:
    return {"name": "vm", "summary.config.instanceUuid": str(uuid4()), **props}


def test_iki_datacenterda_ayni_adli_folder_ayirt_edilir() -> None:
    result = build(
        raw(
            dc={
                "dc-1": {"name": "Ankara", "vmFolder": ref("root-1")},
                "dc-2": {"name": "İzmir", "vmFolder": ref("root-2")},
            },
            folder={
                "a": {"name": "Kuzey", "parent": ref("root-1")},
                "b": {"name": "Kuzey", "parent": ref("root-2")},
                "root-1": {"name": "vm", "parent": ref("dc-1")},
                "root-2": {"name": "vm", "parent": ref("dc-2")},
                "host": {"name": "host", "parent": ref("dc-1")},
            },
        )
    )
    assert {f.path for f in result.folders} == {"Ankara / Kuzey", "İzmir / Kuzey"}


def test_vapp_icindeki_makine_vappin_folderina_aittir() -> None:
    result = build(
        raw(
            dc={"dc": {"name": "DC", "vmFolder": ref("root")}},
            folder={"f": {"name": "Kuzey", "parent": ref("root")}},
            app={
                "ust": {"parentFolder": ref("f")},
                "alt": {"parentFolder": None, "parentVApp": ref("ust")},
            },
            vm={"vm": raw_vm(parentVApp=ref("alt"))},
        )
    )
    assert result.machines[0].folder == "f"


def test_bilgisi_okunamayan_makine_ayri_sayilir() -> None:
    result = build(raw(vm={"vm-1": {"name": "bozuk"}, "vm-2": raw_vm()}))
    assert [m.moid for m in result.machines] == ["vm-2"]
    assert result.unreadable == {"vm-1"}


def test_makinenin_bildirdigi_bozuk_ip_okumayi_durdurmaz() -> None:
    values = ["10.0.0.9", "bozuk", "", "127.0.0.1", "169.254.1.1", "fe80::1", "2001:db8::1%eth0"]
    values += ["203.0.113.4", "10.0.0.9", "2001:db8::5", "0.0.0.0", "999.1.1.1"]  # noqa: S104
    assert clean_ips(values) == ("10.0.0.9", "203.0.113.4", "2001:db8::5")
    assert len(clean_ips(f"10.0.{n // 250}.{n % 250 + 1}" for n in range(5000))) == client.MAX_IPS


def test_izin_verilen_alanlar() -> None:
    """Liste büyürse bu test kırılır: eklenen alanda şifre olabilir mi diye önce düşün."""
    paths = {path for paths in FIELDS.values() for path in paths}
    assert not {p for p in paths if "annotation" in p or "extraConfig" in p}
    assert not paths & {"config", "summary", "summary.config", "guest"}
    assert len(FIELDS[vim.VirtualMachine]) == 11


def test_yalnizca_okuyan_hesap_kabul_edilir() -> None:
    check_privileges(["System.Anonymous", "System.Read", "System.View"])
    with pytest.raises(VcenterError, match=r"VirtualMachine\.Interact\.PowerOff"):
        check_privileges(["System.Read", "VirtualMachine.Interact.PowerOff"])


# --- Kopyayı kaydetmek ---


def test_adi_ve_yeri_degisen_folder_musterisini_kaybetmez() -> None:
    save_snapshot(Snapshot((folder("f1", name="Kuzey"),), (machine("web", "f1"),)))
    Folder.unscoped.update(customer=customer("Kuzey Lojistik"))
    moved = (folder("ust"), folder("f1", "ust", name="Kuzey (yeni)"))
    save_snapshot(Snapshot(moved, (machine("yeni", "f1"),)))
    assert owner("yeni") == "Kuzey Lojistik"


def test_baska_foldera_tasinan_makine_eski_musteride_gorunmez() -> None:
    uuid = uuid4()
    folders = (folder("a"), folder("b"))
    save_snapshot(Snapshot(folders, (machine("web", "a", uuid),)))
    Folder.unscoped.filter(moid="a").update(customer=customer("A"))
    save_snapshot(Snapshot(folders, (machine("web", "a", uuid),)))
    assert owner("web") == "A"
    save_snapshot(Snapshot(folders, (machine("web", "b", uuid),)))
    assert owner("web") is None


def test_gorunmeyen_makine_silinmez_donunce_isareti_kalkar() -> None:
    web, db = machine("web"), machine("db")
    save_snapshot(Snapshot((), (web, db)))
    save_snapshot(Snapshot((), (web,)))
    first = VirtualMachine.unscoped.get(name="db").missing_since
    assert first is not None
    save_snapshot(Snapshot((), (web,)))
    assert VirtualMachine.unscoped.get(name="db").missing_since == first
    save_snapshot(Snapshot((), (web, db)))
    assert VirtualMachine.unscoped.get(name="db").missing_since is None


def test_bilgisi_okunamayan_makine_kayip_sayilmaz() -> None:
    web, db = machine("web"), machine("db")
    save_snapshot(Snapshot((), (web, db)))
    save_snapshot(Snapshot((), (web,), frozenset({"vm-db"})))
    assert VirtualMachine.unscoped.get(name="db").missing_since is None


def test_bos_liste_eski_kopyayi_bozmaz(monkeypatch: pytest.MonkeyPatch) -> None:
    save_snapshot(Snapshot((folder("f1"),), (machine("web", "f1"),)))
    monkeypatch.setattr(sync, "read", lambda: Snapshot((), ()))
    sync.run()
    assert "hiç makine göstermedi" in SyncRun.objects.get().error
    assert VirtualMachine.unscoped.get().missing_since is None
    assert Folder.unscoped.get().missing_since is None


def test_beklenmeyen_hata_kayda_gecer_ve_gizlenmez(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> Snapshot:
        raise RuntimeError("sunucunun iç ayrıntısı")

    monkeypatch.setattr(sync, "read", broken)
    with pytest.raises(RuntimeError):
        sync.run()
    result = SyncRun.objects.get()
    assert result.status == SyncRun.Status.FAILED
    assert "iç ayrıntı" not in result.error


def test_yarida_kalan_okuma_kapatilir_eski_kayitlar_silinir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sync, "read", lambda: Snapshot((), (machine("web"),)))
    crashed = SyncRun.objects.create()
    old = SyncRun.objects.create(status=SyncRun.Status.OK)
    SyncRun.objects.filter(pk=old.pk).update(started_at=timezone.now() - timedelta(days=31))
    sync.run()
    crashed.refresh_from_db()
    assert crashed.status == SyncRun.Status.FAILED
    assert not SyncRun.objects.filter(pk=old.pk).exists()


# --- Öneri ---


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Kuzey Lojistik", 1),
        ("KUZEY-LOJISTIK", 1),
        ("Kuzey Lojistik San. ve Tic. A.Ş.", 1),
        ("kuzey", 1),
        ("Çınar Hukuk - Test", 2),
        ("cinar hukuk", 2),
        ("Ege", None),  # iki aday var
        ("Ege Yapı", 3),
        ("Müşteriler", None),
        ("A.Ş.", None),
    ],
)
def test_oneri_yalnizca_tek_aday_varsa_yapilir(name: str, expected: int | None) -> None:
    customers = [(1, "Kuzey Lojistik"), (2, "Çınar Hukuk"), (3, "Ege Yapı"), (4, "Ege Tarım")]
    assert suggest(name, customers) == expected


# --- Uçlar ---


@pytest.fixture
def tree() -> dict[str, Folder]:
    """Müşteriler / Kuzey / Test. Her birinde bir makine, bir makine de klasörsüz."""
    save_snapshot(
        Snapshot(
            (folder("ust"), folder("kuzey", "ust"), folder("test", "kuzey")),
            (
                machine("m-ust", "ust"),
                machine("m-kuzey", "kuzey"),
                machine("m-test", "test"),
                machine("m-bos"),
            ),
        )
    )
    return {f.moid: f for f in Folder.unscoped.all()}


def match(user_client: Any, target: Folder, to: Customer | None) -> Any:
    body = {"customer_id": to.pk if to else None}
    return user_client.put(f"/api/vcenter/folders/{target.pk}", body, "application/json")


def test_eslestirme_alt_folderlari_da_kapsar(admin_user: User, tree: dict[str, Folder]) -> None:
    kuzey, other = customer("Kuzey"), customer("Diğer")
    browser = signed_in(admin_user)
    before = browser.get("/api/vcenter/folders").json()
    assert {m["name"] for m in before["loose_machines"]} == {"m-ust", "m-kuzey", "m-test", "m-bos"}
    suggested = {f["path"]: f["suggested_customer_id"] for f in before["folders"]}
    assert suggested == {"ust": None, "kuzey": kuzey.pk, "test": None}

    result = match(browser, tree["kuzey"], kuzey).json()
    assert {m["name"] for m in result["loose_machines"]} == {"m-ust", "m-bos"}
    rows = {f["path"]: f for f in result["folders"]}
    assert rows["kuzey"]["customer_id"] == kuzey.pk
    assert rows["test"]["inherited_customer_id"] == kuzey.pk
    assert rows["ust"]["inherited_customer_id"] is None

    # Alt folder ayrıca bağlanırsa kendi eşleşmesi geçerli olur.
    match(browser, tree["test"], other)
    assert [owner(n) for n in ("m-kuzey", "m-test", "m-ust", "m-bos")] == [
        "Kuzey",
        "Diğer",
        None,
        None,
    ]
    match(browser, tree["test"], None)
    assert owner("m-test") == "Kuzey"
    log = AuditLog.objects.filter(action__startswith="folder.").order_by("id")
    assert [(entry.action, entry.customer_id) for entry in log] == [
        ("folder.matched", kuzey.pk),
        ("folder.matched", other.pk),
        ("folder.unmatched", other.pk),
    ]


def test_ayni_eslesme_ikinci_kez_kayda_gecmez(admin_user: User, tree: dict[str, Folder]) -> None:
    kuzey, browser = customer("Kuzey"), signed_in(admin_user)
    for _ in range(2):
        assert match(browser, tree["kuzey"], kuzey).status_code == 200
    assert AuditLog.objects.filter(action="folder.matched").count() == 1


def test_olmayan_musteriye_baglanamaz(admin_user: User, tree: dict[str, Folder]) -> None:
    browser = signed_in(admin_user)
    path = f"/api/vcenter/folders/{tree['kuzey'].pk}"
    assert browser.put(path, {"customer_id": 999999}, "application/json").status_code == 400
    assert browser.put(path, {}, "application/json").status_code == 422  # sessizce kaldırmaz


def test_teknik_kullanici_onaylanmamis_makineyi_gormez(
    admin_user: User, technician: User, tree: dict[str, Folder]
) -> None:
    kuzey = customer("Kuzey")
    Assignment.unscoped.create(user=technician, customer=kuzey)
    browser, path = signed_in(technician), f"/api/customers/{kuzey.pk}/machines"
    assert browser.get(path).json() == []
    assert not VirtualMachine.objects.for_user(technician).exists()
    match(signed_in(admin_user), tree["kuzey"], kuzey)
    assert [m["name"] for m in browser.get(path).json()] == ["m-kuzey", "m-test"]


def test_okuma_durumu_ve_hata_yalnizca_yoneticiye(admin_user: User, technician: User) -> None:
    done = timezone.now() - timedelta(minutes=6)
    SyncRun.objects.create(status=SyncRun.Status.OK, finished_at=done)
    SyncRun.objects.create(status=SyncRun.Status.FAILED, finished_at=done, error="ulaşılamadı")
    seen = signed_in(admin_user).get("/api/vcenter/state").json()
    assert seen["error"] == "ulaşılamadı"
    assert seen["last_read_at"] is not None
    assert signed_in(technician).get("/api/vcenter/state").json() == {**seen, "error": None}


def test_yenile_dugmesine_art_arda_basilsa_da_tek_okuma_siraya_girer(technician: User) -> None:
    browser = signed_in(technician)
    assert browser.get("/api/vcenter/state").json()["reading"] is False
    for _ in range(3):
        assert browser.post("/api/vcenter/sync").json()["reading"] is True
    assert ProcrastinateJob.objects.count() == 1


def test_api_vcenter_kutuphanesini_yuklemez() -> None:
    """vCenter'a yalnızca worker bağlanır (MIMARI.md)."""
    code = (
        "import sys, django; django.setup(); import config.urls; "
        "sys.exit('pyVmomi' in sys.modules or 'vcenter.tasks' not in sys.modules)"
    )
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0  # noqa: S603
