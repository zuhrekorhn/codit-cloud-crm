import { screen, within } from "@testing-library/react";

import type { FolderList, FolderRow, SyncState } from "./api-types";
import { admin, kuzey, machine, mockServer, open, row, sync, technician } from "./testing";

const button = (name: string | RegExp) => screen.getByRole("button", { name });
const line = (text: string) => within(screen.getByText(text).closest("tr")!);

const folder = (id: number, path: string, extra: Partial<FolderRow> = {}): FolderRow => ({
  id,
  path,
  name: path.split(" / ").at(-1)!,
  machines: 2,
  customer_id: null,
  inherited_customer_id: null,
  suggested_customer_id: null,
  ...extra,
});
const list = (...folders: FolderRow[]): FolderList => ({
  folders,
  loose_machines: [{ id: 9, name: "yedek-1", folder: null }],
});
const CUSTOMERS = [row(3, "Çınar Hukuk"), row(7, "Kuzey Lojistik")];

test("müşterinin makineleri ve son okuma saati görünür", async () => {
  mockServer({
    "GET /api/session": [technician],
    "GET /api/customers/7": [[200, kuzey]],
    "GET /api/customers/7/machines": [
      [
        200,
        [
          machine(1, "kuzey-web"),
          { ...machine(2, "kuzey-db"), is_on: false, memory_mb: 1536 },
          { ...machine(3, "kuzey-eski"), missing_since: "2026-12-01T10:00:00Z" },
        ],
      ],
    ],
    "GET /api/vcenter/state": [sync(6)],
  });
  const actor = open("/musteriler/7");
  // Artık olmayan makine sayıya girmez ama listede durur.
  await actor.click(await screen.findByRole("button", { name: "Makineler (2)" }));
  expect(await screen.findByText("vCenter'dan 6 dk önce okundu.")).toBeTruthy();
  expect(line("kuzey-web").getByText("Çalışıyor")).toBeTruthy();
  expect(line("kuzey-web").getByText("8 GB")).toBeTruthy();
  expect(line("kuzey-db").getByText("Kapalı")).toBeTruthy();
  expect(line("kuzey-db").getByText("1,5 GB")).toBeTruthy();
  expect(screen.getByText("(vCenter'da artık görünmüyor)", { exact: false })).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("okuma uzun süredir yapılamıyorsa uyarır", async () => {
  mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, CUSTOMERS]],
    "GET /api/vcenter/folders": [[200, list()]],
    "GET /api/vcenter/state": [sync(180, { error: "vCenter'a ulaşılamadı." })],
  });
  open("/vcenter");
  expect(await screen.findByText("vCenter'dan 3 saat önce okundu.")).toBeTruthy();
  expect(screen.getAllByRole("alert").map((alert) => alert.textContent)).toEqual([
    "Bu bilgi eski olabilir, vCenter bir süredir okunamıyor.",
    "Son okuma başarısız: vCenter'a ulaşılamadı.",
  ]);
});

test("şimdi yenile bitince liste kendiliğinden tazelenir", async () => {
  const old = sync(20);
  mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, CUSTOMERS]],
    "GET /api/vcenter/folders": [
      [200, list()],
      [200, list(folder(1, "Yeni gelen"))],
    ],
    "GET /api/vcenter/state": [old, sync(0)],
    "POST /api/vcenter/sync": [[200, { ...(old[1] as SyncState), reading: true }]],
  });
  const actor = open("/vcenter");
  await actor.click(await screen.findByRole("button", { name: "Şimdi yenile" }));
  expect(await screen.findByRole("button", { name: "Okunuyor" })).toHaveProperty("disabled", true);
  expect(screen.queryByText("Yeni gelen")).toBeNull();
  expect(await screen.findByText("Yeni gelen", {}, { timeout: 4000 })).toBeTruthy();
  expect(screen.getByText("vCenter'dan az önce okundu.")).toBeTruthy();
});

test("öneri onaylanınca folder müşteriye bağlanır", async () => {
  const calls = mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, CUSTOMERS]],
    "GET /api/vcenter/state": [sync(1)],
    "GET /api/vcenter/folders": [
      [
        200,
        list(
          folder(1, "Kuzey", { suggested_customer_id: 7 }),
          folder(2, "Kuzey / Test"),
          folder(4, "Çınar", { customer_id: 3 }),
        ),
      ],
    ],
    "PUT /api/vcenter/folders/1": [
      [
        200,
        list(
          folder(1, "Kuzey", { customer_id: 7 }),
          folder(2, "Kuzey / Test", { inherited_customer_id: 7 }),
        ),
      ],
    ],
  });
  const actor = open("/vcenter");
  await screen.findByText("Öneri: Kuzey Lojistik");
  expect(line("Çınar").getByRole("link", { name: "Çınar Hukuk" })).toBeTruthy();
  await actor.click(button("Kuzey önerisini onayla"));
  expect(await screen.findByRole("link", { name: "Kuzey Lojistik" })).toBeTruthy();
  expect(line("Kuzey / Test").getByText("Kuzey Lojistik (üst folder'dan)")).toBeTruthy();
  expect(calls.findLast((call) => call.key.startsWith("PUT"))?.body).toEqual({ customer_id: 7 });
});

test("eşleşme listeden seçilir ve kaldırılabilir", async () => {
  const calls = mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, CUSTOMERS]],
    "GET /api/vcenter/state": [sync(1)],
    "GET /api/vcenter/folders": [[200, list(folder(1, "Depo"))]],
    "PUT /api/vcenter/folders/1": [
      [400, { detail: "Bu müşteri artık yok. Sayfayı yenile." }],
      [200, list(folder(1, "Depo", { customer_id: 3 }))],
      [200, list(folder(1, "Depo"))],
    ],
  });
  const sent = () => calls.filter((c) => c.key.startsWith("PUT")).map((c) => c.body);
  const actor = open("/vcenter");
  await actor.click(await screen.findByRole("button", { name: "Depo için müşteri seç" }));
  const options = within(screen.getByLabelText("Müşteri")).getAllByRole("option");
  expect(options.map((o) => o.textContent)).toEqual([
    "Bağlı değil",
    "Çınar Hukuk",
    "Kuzey Lojistik",
  ]);
  await actor.selectOptions(screen.getByLabelText("Müşteri"), "Çınar Hukuk");
  await actor.click(button("Kaydet"));
  expect((await screen.findByRole("alert")).textContent).toContain("Bu müşteri artık yok");
  await actor.click(button("Kaydet"));
  expect(await screen.findByRole("link", { name: "Çınar Hukuk" })).toBeTruthy();

  await actor.click(button("Depo için müşteri seç"));
  await actor.selectOptions(screen.getByLabelText("Müşteri"), "Bağlı değil");
  await actor.click(button("Kaydet"));
  expect(await screen.findByText("–")).toBeTruthy();
  expect(sent()).toEqual([{ customer_id: 3 }, { customer_id: 3 }, { customer_id: null }]);
});

test("folder'dan yeni müşteri eklenince hemen bağlanır", async () => {
  const calls = mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, CUSTOMERS]],
    "GET /api/vcenter/state": [sync(1)],
    "GET /api/vcenter/folders": [[200, list(folder(1, "Müşteriler / Ege Yapı"))]],
    "POST /api/customers": [[201, { ...kuzey, id: 12, name: "Ege Yapı" }]],
    "PUT /api/vcenter/folders/1": [
      [200, list(folder(1, "Müşteriler / Ege Yapı", { customer_id: 12 }))],
    ],
  });
  const actor = open("/vcenter");
  await actor.click(
    await screen.findByRole("button", { name: "Müşteriler / Ege Yapı için müşteri seç" }),
  );
  await actor.click(button("yeni müşteri ekle"));
  expect(screen.getByLabelText<HTMLInputElement>("Firma adı *").value).toBe("Ege Yapı");
  await actor.type(screen.getByLabelText("Ad soyad *"), "Seda Koç");
  await actor.type(screen.getByLabelText("E-posta *"), "seda@ege.example");
  await actor.click(button("Ekle"));
  expect(await screen.findByRole("button", { name: /için müşteri seç/ })).toBeTruthy();
  expect(calls.findLast((c) => c.key.startsWith("PUT"))?.body).toEqual({ customer_id: 12 });
});

test("müşterisi olmayan makineler ayrı listede durur", async () => {
  mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, CUSTOMERS]],
    "GET /api/vcenter/state": [sync(1)],
    "GET /api/vcenter/folders": [[200, list()]],
  });
  const actor = open("/vcenter");
  await actor.click(await screen.findByRole("button", { name: "Müşterisi olmayan makineler (1)" }));
  expect(line("yedek-1").getByText("Folder dışında")).toBeTruthy();
});

test("alt folder kendi üst folder'ının hemen altında durur", async () => {
  const paths = [
    "Müşteriler",
    "Müşteriler / Çınar",
    "Müşteriler / Çınar / Test",
    "Müşteriler / Ege",
  ];
  const shuffled = [3, 0, 2, 1].map((index) => folder(index + 1, paths[index]!));
  mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, CUSTOMERS]],
    "GET /api/vcenter/state": [sync(1)],
    "GET /api/vcenter/folders": [[200, list(...shuffled)]],
  });
  open("/vcenter");
  await screen.findByText("Müşteriler / Çınar / Test");
  const rows = screen.getAllByRole("row").slice(1);
  expect(rows.map((line) => line.firstElementChild!.textContent)).toEqual(paths);
});

test("teknik kullanıcı folder sayfasını göremez", async () => {
  mockServer({ "GET /api/session": [technician] });
  open("/vcenter");
  expect(await screen.findByText("Kayıt bulunamadı ya da görme yetkin yok.")).toBeTruthy();
  expect(screen.queryByRole("link", { name: "vCenter" })).toBeNull();
});
