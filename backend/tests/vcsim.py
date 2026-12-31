"""Sahte vCenter'ı uydurma firmalarla doldurur. Testler de geliştirme ortamı da bunu kullanır.

docker compose up -d vcsim
uv run python -m tests.vcsim ../vcsim.pem
"""

import ssl
import sys
from pathlib import Path
from typing import Any

from pyVim.connect import SmartConnect
from pyVim.task import WaitForTask
from pyVmomi import vim

HOST, PORT = "127.0.0.1", 8989
SECRET = "makine-notundaki-sifre"

# folder yolu -> (makine, CPU, bellek GB, IP, çalışıyor mu)
INVENTORY: dict[tuple[str, ...], list[tuple[str, int, int, str, bool]]] = {
    ("Kuzey Lojistik",): [
        ("kuzey-web", 4, 8, "203.0.113.10", True),
        ("kuzey-db", 8, 32, "10.10.0.11", True),
    ],
    ("Müşteriler", "Çınar Hukuk"): [("cinar-dosya", 2, 4, "10.20.0.5", True)],
    ("Müşteriler", "Çınar Hukuk", "Test"): [("cinar-test", 1, 2, "", False)],
    # vCenter "/" işaretini adın içinde %2f diye saklıyor.
    ("Müşteriler", "Ege Yapı / Şantiye"): [("ege-kamera", 2, 4, "198.51.100.7", True)],
    (): [("klasorsuz-yedek", 2, 4, "", True)],
}
TEMPLATE = "sablon-ubuntu"


def certificate() -> str:
    return ssl.get_server_certificate((HOST, PORT), timeout=3)


def seed(pem: str) -> None:
    """İkinci kez çalıştırılırsa bir şey yapmaz."""
    service: Any = SmartConnect(
        host=HOST,
        port=PORT,
        user="kurulum",
        pwd="sahte",
        sslContext=ssl.create_default_context(cadata=pem),
    )
    content = service.RetrieveContent()
    # Bu dosya makineleri değiştirir. Gerçek bir vCenter'a karşı asla çalışmamalı.
    if "govmomi simulator" not in content.about.fullName:
        raise SystemExit("Bu sunucu sahte vCenter değil, dokunmuyorum.")
    root = content.rootFolder.childEntity[0].vmFolder
    if any(child.name == "Müşteriler" for child in root.childEntity):
        return
    spare = sorted(
        (vm for vm in root.childEntity if isinstance(vm, vim.VirtualMachine)), key=lambda v: v.name
    )
    folders: dict[tuple[str, ...], Any] = {(): root}
    for path, machines in INVENTORY.items():
        for depth in range(1, len(path) + 1):
            if path[:depth] not in folders:
                parent = folders[path[: depth - 1]]
                folders[path[:depth]] = parent.CreateFolder(path[depth - 1])
        for name, cpu, memory, ip, is_on in machines:
            vm = spare.pop()
            _configure(vm, name, cpu, memory, ip)
            if path:
                WaitForTask(folders[path].MoveIntoFolder_Task([vm]))
            if not is_on:
                WaitForTask(vm.PowerOffVM_Task())
    template = spare.pop()
    _configure(template, TEMPLATE, 1, 1, "")
    WaitForTask(template.PowerOffVM_Task())
    template.MarkAsTemplate()


def _configure(vm: Any, name: str, cpu: int, memory: int, ip: str) -> None:
    option = vim.option.OptionValue
    spec = vim.vm.ConfigSpec(
        name=name,
        numCPUs=cpu,
        memoryMB=memory * 1024,
        annotation=SECRET,
        extraConfig=[option(key="guestinfo.parola", value=SECRET)]
        + ([option(key="SET.guest.ipAddress", value=ip)] if ip else []),
    )
    WaitForTask(vm.ReconfigVM_Task(spec))


if __name__ == "__main__":
    pem = certificate()
    seed(pem)
    Path(sys.argv[1]).write_text(pem, encoding="ascii")
    print(f"Sahte vCenter hazır, sertifikası {sys.argv[1]} dosyasında.")  # noqa: T201
