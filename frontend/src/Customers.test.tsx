import { screen, within } from "@testing-library/react";

import { admin, contact, kuzey, mockServer, open, row, technician } from "./testing";

const LIST = [
  row(3, "Çınar Hukuk", "Tuna Alkan"),
  row(7, "Kuzey Lojistik", "Derya Aksoy", "Can Er"),
];
const names = () => screen.getAllByRole("link").map((link) => link.textContent);
const button = (name: string | RegExp) => screen.getByRole("button", { name });

test("firma ya da herhangi bir yetkili aranır, Türkçe harf şart değildir", async () => {
  mockServer({ "GET /api/session": [technician], "GET /api/customers": [[200, LIST]] });
  const actor = open();
  await screen.findByText("Çınar Hukuk");
  const search = screen.getByRole("searchbox");
  await actor.type(search, "CINAR");
  expect(names()).toEqual(["Müşteriler", "Çınar Hukuk"]);
  await actor.clear(search);
  await actor.type(search, "can er"); // ikinci yetkili
  expect(names()).toEqual(["Müşteriler", "Kuzey Lojistik"]);
  await actor.type(search, "x");
  expect(screen.getByText("Eşleşen müşteri yok.")).toBeTruthy();
});

test("sütun başlığına basınca sıralanır", async () => {
  mockServer({ "GET /api/session": [technician], "GET /api/customers": [[200, LIST]] });
  const actor = open();
  await screen.findByText("Çınar Hukuk");
  await actor.click(button("Müşteri"));
  await actor.click(button("Müşteri ↑"));
  expect(names()).toEqual(["Müşteriler", "Kuzey Lojistik", "Çınar Hukuk"]);
});

test("teknik kullanıcı yönetici düğmelerini ve vergi numarasını görmez", async () => {
  mockServer({
    "GET /api/session": [technician],
    "GET /api/customers/7": [[200, { ...kuzey, tax_number: null, assigned_to: null }]],
    "GET /api/customers/7/machines": [[200, []]],
  });
  const actor = open("/musteriler/7");
  await screen.findByRole("heading", { name: "Kuzey Lojistik" });
  expect(screen.getByText("31.12.2027")).toBeTruthy();
  expect(screen.queryByText("Vergi numarası")).toBeNull();
  expect(screen.queryByText("Atanan teknik kişiler")).toBeNull();
  expect(screen.queryByRole("link", { name: "Ekip" })).toBeNull();
  await actor.click(button("Yetkililer (2)"));
  expect(screen.getByText("Derya Aksoy")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /düzenle|ekle/i })).toBeNull();
});

test("görme yetkisi olmayan müşteri açılmaz, yeniden denenmez", async () => {
  const calls = mockServer({
    "GET /api/session": [technician],
    "GET /api/customers/9": [[404, { detail: "Not Found" }]],
  });
  open("/musteriler/9");
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Kayıt bulunamadı ya da görme yetkin yok.",
  );
  expect(calls.filter((call) => call.key.endsWith("/9"))).toHaveLength(1);
});

test("teknik kullanıcı Ekip adresini yazsa da açamaz", async () => {
  mockServer({ "GET /api/session": [technician] });
  open("/ekip");
  expect(await screen.findByText("Kayıt bulunamadı ya da görme yetkin yok.")).toBeTruthy();
});

test("müşteri eklenir, hata olursa yazılanlar kaybolmaz", async () => {
  const calls = mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, []]],
    "POST /api/customers": [
      [400, { errors: [{ message: "Bu adla bir müşteri zaten var." }] }],
      [201, kuzey],
    ],
    "GET /api/customers/7": [[200, kuzey]],
    "GET /api/customers/7/machines": [[200, []]],
  });
  const actor = open();
  await screen.findByText("Henüz müşteri yok.");
  await actor.click(button("Müşteri ekle"));
  await actor.type(screen.getByLabelText("Firma adı *"), "Kuzey Lojistik");
  await actor.type(screen.getByLabelText("Mail alan adları"), "kuzey.example, kuzey2.example");
  await actor.type(screen.getByLabelText("Ad soyad *"), "Derya Aksoy");
  await actor.type(screen.getByLabelText("E-posta *"), "derya@kuzey.example");
  await actor.click(screen.getByLabelText("Şifre ve erişim talebi onaylayabilir"));
  await actor.click(button("Ekle"));
  expect((await screen.findByRole("alert")).textContent).toBe("Bu adla bir müşteri zaten var.");
  expect(screen.getByLabelText<HTMLInputElement>("Ad soyad *").value).toBe("Derya Aksoy");

  await actor.click(button("Ekle"));
  expect(await screen.findByRole("heading", { name: "Kuzey Lojistik" })).toBeTruthy();
  expect(calls.findLast((call) => call.key === "POST /api/customers")?.body).toEqual({
    name: "Kuzey Lojistik",
    legal_name: "",
    tax_office: "",
    tax_number: "",
    phone: "",
    address: "",
    status: "active",
    support_level: "business_hours",
    backup: "none",
    contract_start: null,
    contract_end: null,
    notes: "",
    domains: ["kuzey.example", "kuzey2.example"],
    contacts: [
      {
        full_name: "Derya Aksoy",
        job_title: "",
        email: "derya@kuzey.example",
        phone: "",
        can_approve_access: true,
        is_active: true,
      },
    ],
  });
});

test("bilgiler düzenlenirken dokunulmayan alanlar aynen gider", async () => {
  const calls = mockServer({
    "GET /api/session": [admin],
    "GET /api/customers/7": [[200, kuzey]],
    "GET /api/customers/7/machines": [[200, []]],
    "PUT /api/customers/7": [[200, { ...kuzey, phone: "0212" }]],
  });
  const actor = open("/musteriler/7");
  await actor.click(await screen.findByRole("button", { name: "Bilgileri düzenle" }));
  await actor.type(screen.getByLabelText("Telefon"), "0212");
  await actor.click(button("Kaydet"));
  expect(await screen.findByText("0212")).toBeTruthy();
  const { id: _id, contacts: _contacts, assigned_to: _assigned, ...rest } = kuzey;
  expect(calls.at(-1)?.body).toEqual({ ...rest, phone: "0212" });
  // Kayıt cevabı yeterli, sayfa yeniden okunup denetim kaydına ikinci "baktı" yazılmaz.
  expect(calls.filter((call) => call.key === "GET /api/customers/7")).toHaveLength(1);
});

test("firmadan ayrılan yetkilinin onay hakkı da kalkar", async () => {
  const calls = mockServer({
    "GET /api/session": [admin],
    "GET /api/customers/7": [[200, kuzey]],
    "GET /api/customers/7/machines": [[200, []]],
    "PUT /api/customers/7/contacts/1": [
      [
        200,
        {
          ...kuzey,
          contacts: [contact(2, "Can Er"), { ...contact(1, "Derya Aksoy"), is_active: false }],
        },
      ],
    ],
  });
  const actor = open("/musteriler/7");
  await actor.click(await screen.findByRole("button", { name: "Yetkililer (2)" }));
  await actor.click(button("Derya Aksoy kişisini düzenle"));
  await actor.click(screen.getByLabelText(/Firmada çalışıyor/));
  await actor.click(button("Kaydet"));
  expect(await screen.findByRole("button", { name: "Yetkililer (1)" })).toBeTruthy();
  expect(screen.getByText("(firmadan ayrıldı)", { exact: false })).toBeTruthy();
  expect(calls.at(-1)?.body).toMatchObject({ is_active: false, can_approve_access: false });
});

test("CSV önce denenir, onaylanmadan kaydedilmez", async () => {
  const calls = mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [
      [200, []],
      [200, LIST],
    ],
    "POST /api/customers/import": [
      [400, { errors: [{ line: 3, message: "Firma adı boş." }] }],
      [200, { customers: 2, contacts: 3 }],
    ],
  });
  const sent = () =>
    calls
      .filter((call) => call.key === "POST /api/customers/import")
      .map((call) => (call.body as FormData).get("dry_run"));
  const actor = open();
  await screen.findByText("Henüz müşteri yok.");
  await actor.click(button("CSV'den al"));
  const input = screen.getByLabelText<HTMLInputElement>("CSV dosyası");
  await actor.upload(input, new File(["x"], "liste.csv", { type: "text/csv" }));
  const alert = await screen.findByRole("alert");
  expect(within(alert).getByText("3. satır")).toBeTruthy();
  expect(within(alert).getByText("Firma adı boş.")).toBeTruthy();
  expect(button("Müşterileri ekle")).toHaveProperty("disabled", true);

  await actor.upload(input, new File(["y"], "liste.csv", { type: "text/csv" }));
  expect((await screen.findByRole("status")).textContent).toContain("2 firma ve 3 yetkili");
  expect(sent()).toEqual(["true", "true"]);

  await actor.click(button("Müşterileri ekle"));
  expect(await screen.findByText("2 firma ve 3 yetkili eklendi.")).toBeTruthy();
  expect(await screen.findByText("Çınar Hukuk")).toBeTruthy();
  expect(sent()).toEqual(["true", "true", "false"]);
});

test("kişiye firma atanır, arama işaretli firmaları düşürmez", async () => {
  const member = {
    id: 2,
    full_name: "Teknik 1",
    email: "t@ornek.example",
    role: "technician",
    customer_ids: [7],
  };
  const calls = mockServer({
    "GET /api/session": [admin],
    "GET /api/customers": [[200, LIST]],
    "GET /api/team": [
      [200, [member]],
      [200, [{ ...member, customer_ids: [3, 7] }]],
    ],
    "PUT /api/team/2/customers": [[200, member]],
  });
  const actor = open("/ekip");
  expect(await screen.findByText("Kuzey Lojistik")).toBeTruthy();
  await actor.click(button("Teknik 1 kişisine müşteri ata"));
  await actor.type(screen.getByRole("searchbox"), "cinar");
  expect(screen.queryByLabelText("Kuzey Lojistik")).toBeNull();
  await actor.click(screen.getByLabelText("Çınar Hukuk"));
  await actor.click(button("Kaydet"));
  expect(await screen.findByText("Çınar Hukuk, Kuzey Lojistik")).toBeTruthy();
  const saved = calls.find((call) => call.key.startsWith("PUT"))?.body as {
    customer_ids: number[];
  };
  expect(saved.customer_ids.toSorted()).toEqual([3, 7]);
});
