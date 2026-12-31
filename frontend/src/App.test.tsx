import { screen } from "@testing-library/react";
import type userEvent from "@testing-library/user-event";

import { anonymous, mockServer, open, type Reply, row, technician as ready } from "./testing";

const customers: Reply[] = [[200, []]];
const codeNeeded: Reply = [
  401,
  { data: { flows: [{ id: "login" }, { id: "mfa_authenticate", is_pending: true }] } },
];

async function fillPassword(actor: ReturnType<typeof userEvent.setup>) {
  await actor.type(await screen.findByLabelText("E-posta"), "a@ornek.example");
  await actor.type(screen.getByLabelText("Parola"), "bir-parola");
  await actor.click(screen.getByRole("button", { name: "Devam et" }));
}

test("parola ve telefon koduyla girilir", async () => {
  mockServer({
    "GET /api/session": [anonymous, ready],
    "GET /api/customers": customers,
    "POST auth/login": [codeNeeded],
    "POST auth/2fa/authenticate": [
      [400, { errors: [{ message: "Hatalı kod." }] }],
      [200, {}],
    ],
  });
  const actor = open();
  await fillPassword(actor);

  await actor.type(await screen.findByLabelText("6 haneli kod"), "000000");
  await actor.click(screen.getByRole("button", { name: "Giriş yap" }));
  expect((await screen.findByRole("alert")).textContent).toBe("Hatalı kod.");

  await actor.click(screen.getByRole("button", { name: "Giriş yap" }));
  expect(await screen.findByRole("heading", { name: "Müşteriler" })).toBeTruthy();
});

test("yanlış parolada içeri alınmaz ve neden yazılır", async () => {
  mockServer({
    "GET /api/session": [anonymous],
    "POST auth/login": [[400, { errors: [{ message: "Parola yanlış." }] }]],
  });
  const actor = open();
  await fillPassword(actor);
  expect((await screen.findByRole("alert")).textContent).toBe("Parola yanlış.");
  expect(screen.queryByLabelText("6 haneli kod")).toBeNull();
});

test("yarım kalmış oturum kapatılıp yeniden denenir", async () => {
  const calls = mockServer({
    "GET /api/session": [anonymous],
    "POST auth/login": [[409, {}], codeNeeded],
    "DELETE auth/session": [[401, {}]],
  });
  const actor = open();
  await fillPassword(actor);
  expect(await screen.findByLabelText("6 haneli kod")).toBeTruthy();
  expect(calls.slice(1).map((call) => call.key)).toEqual([
    "POST auth/login",
    "DELETE auth/session",
    "POST auth/login",
  ]);
});

test("ilk girişte telefon tanıtılır, kurtarma kodları görülmeden geçilmez", async () => {
  mockServer({
    "GET /api/session": [[200, { state: "mfa_setup", user: null }], ready],
    "GET /api/customers": customers,
    "GET account/authenticators/totp": [
      [404, { meta: { secret: "ABC123", totp_url: "otpauth://totp/x?secret=ABC123" } }],
    ],
    "POST account/authenticators/totp": [[200, {}]],
    "GET account/authenticators/recovery-codes": [
      [200, { data: { unused_codes: ["11112222", "33334444"] } }],
    ],
  });
  const actor = open();
  expect(await screen.findByText("ABC123")).toBeTruthy();
  await actor.type(screen.getByLabelText(/6 haneli kod/), "123456");
  await actor.click(screen.getByRole("button", { name: "Telefonu tanıt" }));

  expect(await screen.findByText("11112222")).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Müşteriler" })).toBeNull();
  await actor.click(screen.getByRole("button", { name: "Kaydettim, devam et" }));
  expect(await screen.findByRole("heading", { name: "Müşteriler" })).toBeTruthy();
});

test("çıkıştan sonra giren kişi öncekinin müşterilerini görmez", async () => {
  mockServer({
    "GET /api/session": [ready, anonymous, ready],
    // İkinci kişinin listesi gelmez. Öncekinden bir şey kaldıysa ekranda o görünürdü.
    "GET /api/customers": [
      [200, [row(1, "Kuzey Lojistik")]],
      [403, { detail: "Olmaz." }],
    ],
    "DELETE auth/session": [[401, {}]],
    "POST auth/login": [[200, {}]],
  });
  const actor = open();
  expect(await screen.findByText("Kuzey Lojistik")).toBeTruthy();
  await actor.click(screen.getByRole("button", { name: "Çıkış yap" }));
  await fillPassword(actor);
  expect(await screen.findByRole("heading", { name: "Müşteriler" })).toBeTruthy();
  expect(screen.queryByText("Kuzey Lojistik")).toBeNull();
  expect((await screen.findByRole("alert")).textContent).toBe("Olmaz.");
});

test("oturum sunucuda kapandıysa giriş ekranına dönülür", async () => {
  mockServer({
    "GET /api/session": [ready, anonymous],
    "GET /api/customers": [[401, { detail: "Unauthorized" }]],
  });
  open();
  expect(await screen.findByLabelText("Parola")).toBeTruthy();
});
