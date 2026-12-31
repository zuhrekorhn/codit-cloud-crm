import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";

import type {
  ContactOut,
  CustomerOut,
  CustomerRow,
  Machine,
  SessionOut,
  SyncState,
  UserOut,
} from "./api-types";
import { App } from "./App";
import { createQueryClient } from "./queryClient";

// jsdom pencereyi açıp kapatmayı bilmiyor.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true;
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.open = false;
};

export type Reply = [status: number, body: unknown];
type Call = { key: string; body: unknown };

/** "METHOD yol" için sırayla verilecek cevaplar. Son cevap tekrar eder. */
export function mockServer(replies: Record<string, Reply[]>) {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const key = `${init.method} ${url.replace("/_allauth/browser/v1/", "")}`;
    const body = typeof init.body === "string" ? JSON.parse(init.body) : init.body;
    calls.push({ key, body });
    const queue = replies[key];
    if (!queue) throw new Error(`Beklenmeyen istek: ${key}`);
    const [status, reply] = queue.length > 1 ? queue.shift()! : queue[0]!;
    return new Response(JSON.stringify(reply), { status });
  });
  return calls;
}

export function open(path = "/") {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const person: UserOut = {
  id: 1,
  email: "a@ornek.example",
  full_name: "Deneme Kişi",
  role: "technician",
};
const reply = (session: SessionOut): Reply => [200, session];
export const anonymous = reply({ state: "anonymous", user: null });
export const technician = reply({ state: "ready", user: person });
export const admin = reply({ state: "ready", user: { ...person, role: "admin" } });

export const contact = (id: number, full_name: string): ContactOut => ({
  id,
  full_name,
  email: `kisi${id}@ornek.example`,
  job_title: "",
  phone: "",
  can_approve_access: false,
  is_active: true,
});

export const row = (id: number, name: string, ...contacts: string[]): CustomerRow => ({
  id,
  name,
  contacts,
  status: "active",
  support_level: "always",
  contract_end: null,
});

export const kuzey: CustomerOut = {
  id: 7,
  name: "Kuzey Lojistik",
  legal_name: "Kuzey Lojistik A.Ş.",
  tax_office: "Örnek",
  tax_number: "0000000001",
  phone: "",
  address: "",
  status: "active",
  support_level: "always",
  backup: "daily",
  contract_start: "2026-01-01",
  contract_end: "2027-12-31",
  notes: "",
  domains: ["kuzey.example"],
  contacts: [{ ...contact(1, "Derya Aksoy"), can_approve_access: true }, contact(2, "Can Er")],
  assigned_to: ["Teknik 1"],
};

export const machine = (id: number, name: string): Machine => ({
  id,
  name,
  is_on: true,
  cpu: 4,
  memory_mb: 8192,
  disk_gb: 100,
  seen_ips: ["203.0.113.10"],
  missing_since: null,
});

const minutesAgo = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();

export const sync = (minutes: number, extra: Partial<SyncState> = {}): Reply => [
  200,
  { last_read_at: minutesAgo(minutes), reading: false, error: null, ...extra },
];
