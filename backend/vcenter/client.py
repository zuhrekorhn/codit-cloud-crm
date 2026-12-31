"""vCenter'ı okur. Hiçbir şey değiştirmez, veritabanına da dokunmaz.

pyVmomi'yi yalnızca bu dosya kullanır.
"""

import ipaddress
import ssl
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote
from uuid import UUID

from django.conf import settings
from pyVim.connect import Disconnect, SmartConnect
from pyVmomi import vim, vmodl

# vCenter'dan istenen alanların tamamı. Makine notu (annotation) ve ek ayarlar (extraConfig)
# bilerek yok, içlerinde şifre olabilir. Buraya alan eklemek ADR 0007'yi değiştirmek demektir.
FIELDS: dict[type, tuple[str, ...]] = {
    vim.Datacenter: ("name", "vmFolder"),
    vim.Folder: ("name", "parent"),
    vim.VirtualApp: ("parentFolder", "parentVApp"),
    vim.VirtualMachine: (
        "name",
        "parent",
        "parentVApp",
        "runtime.powerState",
        "summary.config.instanceUuid",
        "summary.config.template",
        "summary.config.numCpu",
        "summary.config.memorySizeMB",
        "config.hardware.device",  # yalnızca disk boyutu için
        "guest.net",
        "guest.ipAddress",
    ),
}
PAGE_SIZE = 200
TIMEOUT_SECONDS = 60
MAX_IPS = 64
SIMULATOR = "govmomi simulator"


class VcenterError(Exception):
    """Okuma yapılamadı. Metni yöneticiye gösterilir, içine şifre ya da sunucu cevabı yazma."""


@dataclass(frozen=True)
class FolderInfo:
    moid: str
    name: str
    path: str
    parent: str | None


@dataclass(frozen=True)
class MachineInfo:
    uuid: UUID
    moid: str
    name: str
    folder: str | None
    is_on: bool
    cpu: int
    memory_mb: int
    disk_gb: int
    ips: tuple[str, ...]


@dataclass(frozen=True)
class Snapshot:
    folders: tuple[FolderInfo, ...]  # üst folder her zaman altındakinden önce gelir
    machines: tuple[MachineInfo, ...]
    # vCenter'ın gösterdiği ama bilgisini veremediği makineler. Yok sayılmazlar.
    unreadable: frozenset[str] = frozenset()


Objects = Mapping[type, Mapping[str, Mapping[str, Any]]]


def read() -> Snapshot:
    if not settings.VCENTER_HOST:
        raise VcenterError("vCenter adresi ayarlanmamış.")
    service = _connect()
    try:
        content = service.RetrieveContent()
        objects = _collect(content)
        _require_read_only(content, objects)
        return build(objects)
    finally:
        Disconnect(service)


def _connect() -> Any:
    # sslContext her zaman verilir: pyVmomi, localhost'a bağlanırken verilmezse doğrulamayı
    # sessizce kapatıyor.
    context = ssl.create_default_context(cafile=settings.VCENTER_CA_FILE or None)
    try:
        return SmartConnect(
            host=settings.VCENTER_HOST,
            port=settings.VCENTER_PORT,
            user=settings.VCENTER_USER,
            pwd=settings.VCENTER_PASSWORD,
            sslContext=context,
            httpConnectionTimeout=TIMEOUT_SECONDS,
        )
    except vim.fault.InvalidLogin as error:
        raise VcenterError("vCenter kullanıcı adını ya da parolayı kabul etmedi.") from error
    except ssl.SSLCertVerificationError as error:
        raise VcenterError(
            "vCenter'ın sertifikası doğrulanamadı. VCENTER_CA_FILE ayarını kontrol et."
        ) from error
    except OSError as error:
        raise VcenterError("vCenter'a ulaşılamadı.") from error


def _collect(content: Any) -> dict[type, dict[str, dict[str, Any]]]:
    collector = vmodl.query.PropertyCollector
    view = content.viewManager.CreateContainerView(content.rootFolder, list(FIELDS), True)
    query = collector.FilterSpec(
        objectSet=[
            collector.ObjectSpec(
                obj=view,
                skip=True,
                selectSet=[
                    collector.TraversalSpec(
                        name="view", path="view", skip=False, type=vim.view.ContainerView
                    )
                ],
            )
        ],
        propSet=[
            collector.PropertySpec(type=kind, pathSet=list(paths)) for kind, paths in FIELDS.items()
        ],
    )
    objects: dict[type, dict[str, dict[str, Any]]] = {kind: {} for kind in FIELDS}
    page = content.propertyCollector.RetrievePropertiesEx(
        [query], collector.RetrieveOptions(maxObjects=PAGE_SIZE)
    )
    while page is not None:
        for item in page.objects:
            kind = next(kind for kind in FIELDS if isinstance(item.obj, kind))
            objects[kind][_moid(item.obj)] = {p.name: p.val for p in item.propSet}
        if not page.token:
            break
        page = content.propertyCollector.ContinueRetrievePropertiesEx(page.token)
    return objects


def _require_read_only(content: Any, objects: Objects) -> None:
    """Hesap vCenter'da bir şey değiştirebiliyorsa okumayı reddeder (GUVENLIK.md, 3. aşama)."""
    if SIMULATOR in content.about.fullName:
        return  # sahte sunucu yetki sorusuna herkes için "hepsi var" diyor
    stub = content.rootFolder._stub
    entities = [content.rootFolder] + [
        kind(moid, stub) for kind in (vim.Datacenter, vim.Folder) for moid in objects[kind]
    ]
    results = content.authorizationManager.FetchUserPrivilegeOnEntities(
        entities, content.sessionManager.currentSession.userName
    )
    check_privileges(privilege for result in results for privilege in result.privileges)


def check_privileges(privileges: Iterable[str]) -> None:
    # Salt okunur rolde yalnızca System.Anonymous, System.Read ve System.View bulunur.
    extra = sorted({p for p in privileges if not p.startswith("System.")})
    if extra:
        raise VcenterError(
            f"Bu hesap vCenter'da değişiklik yapabiliyor (örnek: {extra[0]}). "
            "Yalnızca okuyan bir hesap tanımla."
        )


def build(objects: Objects) -> Snapshot:
    """Ham nesneleri folder ağacına ve makine listesine çevirir."""
    # Her datacenter'ın görünmez bir kök folder'ı var. Müşteriye bağlanamaz, listeye girmez.
    datacenters = {
        _moid(d["vmFolder"]): unquote(d["name"])
        for d in objects[vim.Datacenter].values()
        if "vmFolder" in d
    }
    tree = sorted(_folders(objects[vim.Folder], datacenters), key=lambda item: item[0])
    folders = {info.moid: info for _, info in tree}
    machines, unreadable = [], set()
    for moid, raw in objects[vim.VirtualMachine].items():
        if raw.get("summary.config.template"):
            continue
        if not raw.get("summary.config.instanceUuid"):
            unreadable.add(moid)
            continue
        folder = _folder_of(raw, objects[vim.VirtualApp])
        machines.append(
            MachineInfo(
                uuid=UUID(raw["summary.config.instanceUuid"]),
                moid=moid,
                name=unquote(raw["name"]),
                folder=folder if folder in folders else None,
                is_on=raw.get("runtime.powerState") == "poweredOn",
                cpu=raw.get("summary.config.numCpu") or 0,
                memory_mb=raw.get("summary.config.memorySizeMB") or 0,
                disk_gb=_disk_gb(raw.get("config.hardware.device") or []),
                ips=clean_ips(_reported_ips(raw)),
            )
        )
    return Snapshot(tuple(folders.values()), tuple(machines), frozenset(unreadable))


def _folders(
    raw: Mapping[str, Mapping[str, Any]], datacenters: Mapping[str, str]
) -> Iterator[tuple[int, FolderInfo]]:
    """Makine folder'larını, ağaçtaki derinlikleriyle birlikte verir."""
    for moid in raw:
        names: list[str] = []
        current = moid
        while current in raw and current not in datacenters:
            names.insert(0, unquote(raw[current]["name"]))
            current = _moid(raw[current].get("parent"))
        # Kökü makine folder'ı olmayanlar sunucu, ağ ve disk folder'ları.
        if current not in datacenters or not names:
            continue
        parent = _moid(raw[moid]["parent"])
        # Aynı müşterinin iki datacenter'da aynı adlı folder'ı olabilir.
        prefix = [datacenters[current]] if len(datacenters) > 1 else []
        yield (
            len(names),
            FolderInfo(
                moid=moid,
                name=names[-1],
                path=" / ".join(prefix + names),
                parent=None if parent in datacenters else parent,
            ),
        )


def _folder_of(machine: Mapping[str, Any], apps: Mapping[str, Mapping[str, Any]]) -> str:
    """vApp içindeki makinenin kendi folder'ı yoktur, vApp'inkine bakılır."""
    parent, app = _moid(machine.get("parent")), _moid(machine.get("parentVApp"))
    while not parent and app in apps:
        parent, app = _moid(apps[app].get("parentFolder")), _moid(apps[app].get("parentVApp"))
    return parent


def _moid(ref: Any) -> str:
    """Nesnenin vCenter kimliği. Bağ boşsa boş metin."""
    return "" if ref is None else str(ref._GetMoId())


def _disk_gb(devices: Iterable[Any]) -> int:
    kilobytes = sum(d.capacityInKB for d in devices if isinstance(d, vim.vm.device.VirtualDisk))
    return round(kilobytes / 1024**2)


def _reported_ips(raw: Mapping[str, Any]) -> Iterator[str]:
    if raw.get("guest.ipAddress"):
        yield raw["guest.ipAddress"]
    for card in raw.get("guest.net") or []:
        yield from card.ipAddress or []
        if card.ipConfig:
            yield from (address.ipAddress for address in card.ipConfig.ipAddress)


def clean_ips(values: Iterable[str]) -> tuple[str, ...]:
    """Bu listeyi müşterinin makinesi yazar. Bozuk bir değer bütün okumayı durdurmamalı."""
    found: dict[ipaddress.IPv4Address | ipaddress.IPv6Address, None] = {}
    for value in values:
        try:
            ip = ipaddress.ip_address(value.strip())
        except ValueError:
            continue
        if ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast:
            continue
        if getattr(ip, "scope_id", None):  # "2001:db8::1%eth0" biçimini PostgreSQL kabul etmiyor
            continue
        found[ip] = None
    ordered = sorted(found, key=lambda ip: (ip.version, int(ip)))
    return tuple(str(ip) for ip in ordered[:MAX_IPS])
