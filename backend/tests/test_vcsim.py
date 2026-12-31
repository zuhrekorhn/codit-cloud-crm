"""Sahte vCenter'a gerçekten bağlanan testler. Önce: docker compose up -d vcsim"""

import os
import re
from pathlib import Path
from typing import Any

import pytest
from pytest_django import Settings
from pyVmomi.SoapAdapter import SoapStubAdapter

from tests import vcsim
from vcenter import client
from vcenter.client import VcenterError
from vcenter.models import Folder, SyncRun, VirtualMachine
from vcenter.sync import run


@pytest.fixture(scope="module")
def pem() -> str:
    try:
        pem = vcsim.certificate()
    except OSError:
        if os.environ.get("CI"):
            raise  # CI'da atlanırsa kimse fark etmez
        pytest.skip("Sahte vCenter kapalı: docker compose up -d vcsim")
    vcsim.seed(pem)
    return pem


@pytest.fixture(autouse=True)
def server(pem: str, settings: Settings, tmp_path: Path) -> None:
    ca_file = tmp_path / "vcsim.pem"
    ca_file.write_text(pem, encoding="ascii")
    settings.VCENTER_HOST = vcsim.HOST
    settings.VCENTER_PORT = vcsim.PORT
    settings.VCENTER_USER = "okur"
    settings.VCENTER_PASSWORD = "sahte"
    settings.VCENTER_CA_FILE = str(ca_file)


def test_folder_agaci_ve_makineler_okunur(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client, "PAGE_SIZE", 3)  # cevap birçok parçada gelsin
    run()
    assert SyncRun.objects.get().status == SyncRun.Status.OK
    assert set(Folder.unscoped.values_list("path", flat=True)) == {
        "Kuzey Lojistik",
        "Müşteriler",
        "Müşteriler / Çınar Hukuk",
        "Müşteriler / Çınar Hukuk / Test",
        "Müşteriler / Ege Yapı / Şantiye",
    }
    web = VirtualMachine.unscoped.select_related("folder").get(name="kuzey-web")
    assert (web.cpu, web.memory_mb, web.disk_gb, web.is_on) == (4, 8192, 10, True)
    assert web.seen_ips == ["203.0.113.10"]
    assert web.folder is not None
    assert web.folder.name == "Kuzey Lojistik"
    assert not VirtualMachine.unscoped.get(name="cinar-test").is_on
    assert VirtualMachine.unscoped.get(name="klasorsuz-yedek").folder is None
    assert not VirtualMachine.unscoped.filter(name=vcsim.TEMPLATE).exists()


def test_ikinci_okuma_ayni_kayitlari_gunceller() -> None:
    run()
    before = set(VirtualMachine.unscoped.values_list("pk", "instance_uuid"))
    VirtualMachine.unscoped.update(name="eski ad")
    run()
    assert set(VirtualMachine.unscoped.values_list("pk", "instance_uuid")) == before
    assert not VirtualMachine.unscoped.filter(name="eski ad").exists()


def test_makine_notu_ve_ek_ayarlar_hic_gelmez(monkeypatch: pytest.MonkeyPatch) -> None:
    """Güvenlik kapısı (GUVENLIK.md, 3. aşama): notlarda müşterinin şifresi olabilir."""
    received: list[Any] = []
    collect = client._collect

    def spy(content: Any) -> Any:
        received.append(collect(content))
        return received[0]

    monkeypatch.setattr(client, "_collect", spy)
    client.read()
    assert "kuzey-web" in repr(received)
    assert vcsim.SECRET not in repr(received)


def test_vcenter_uzerinde_yalnizca_okuyan_islemler_cagrilir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: set[str] = set()
    invoke = SoapStubAdapter.InvokeMethod

    def spy(self: Any, mo: Any, info: Any, args: Any, *rest: Any) -> Any:
        called.add(info.wsdlName)
        return invoke(self, mo, info, args, *rest)

    monkeypatch.setattr(SoapStubAdapter, "InvokeMethod", spy)
    client.read()
    session = {"Login", "Logout", "CreateContainerView"}  # son ikisi yalnızca kendi oturumunda
    assert session < called
    assert all(re.match(r"(Continue)?Retrieve|Fetch", name) for name in called - session), called


def failed() -> str:
    run()
    result = SyncRun.objects.get()
    assert result.status == SyncRun.Status.FAILED
    assert not VirtualMachine.unscoped.exists()
    return result.error


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost"])
def test_taninmayan_sertifika_reddedilir(settings: Settings, host: str) -> None:
    """pyVmomi bu iki adreste doğrulamayı kendiliğinden kapatabiliyor."""
    settings.VCENTER_HOST = host
    settings.VCENTER_CA_FILE = ""
    assert "sertifikası doğrulanamadı" in failed()


def test_yanlis_parola(settings: Settings) -> None:
    settings.VCENTER_PASSWORD = ""  # sahte sunucu yalnızca boş parolayı reddediyor
    assert "parolayı kabul etmedi" in failed()


def test_ulasilamayan_sunucu(settings: Settings) -> None:
    settings.VCENTER_PORT = 1
    assert "ulaşılamadı" in failed()


def test_degisiklik_yapabilen_hesap_reddedilir(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sahte sunucudaki herkes yönetici. Onu gerçek sanınca okuma durmalı."""
    monkeypatch.setattr(client, "SIMULATOR", "baska bir sunucu")
    with pytest.raises(VcenterError, match="değişiklik yapabiliyor"):
        client.read()
