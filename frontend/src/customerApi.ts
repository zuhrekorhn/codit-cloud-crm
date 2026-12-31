import { request } from "./api";
import type {
  Backup,
  ContactIn,
  CustomerCreate,
  CustomerIn,
  CustomerOut,
  CustomerRow,
  ImportResult,
  Status,
  SupportLevel,
  TeamMember,
} from "./api-types";
import { compare } from "./text";

export const STATUS: Record<Status, string> = {
  active: "Aktif",
  trial: "Deneme",
  suspended: "Askıda",
  left: "Ayrıldı",
};
export const SUPPORT: Record<SupportLevel, string> = {
  business_hours: "Mesai saatleri",
  always: "7/24",
};
export const BACKUP: Record<Backup, string> = { none: "Yok", daily: "Günlük", weekly: "Haftalık" };

export const getCustomers = async () =>
  (await request<CustomerRow[]>("GET", "/customers")).sort((a, b) => compare(a.name, b.name));

export const getCustomer = (id: string) =>
  request<CustomerOut>("GET", `/customers/${encodeURIComponent(id)}`);

export const createCustomer = (data: CustomerCreate) =>
  request<CustomerOut>("POST", "/customers", data);

export const updateCustomer = (id: number, data: CustomerIn) =>
  request<CustomerOut>("PUT", `/customers/${id}`, data);

export const addContact = (id: number, data: ContactIn) =>
  request<CustomerOut>("POST", `/customers/${id}/contacts`, data);

export const updateContact = (id: number, contactId: number, data: ContactIn) =>
  request<CustomerOut>("PUT", `/customers/${id}/contacts/${contactId}`, data);

export const TEMPLATE_URL = "/api/customers/import/template";

/** dryRun: sunucu dosyayı baştan sona dener ama hiçbir şey kaydetmez. */
export function importCustomers(file: File, dryRun: boolean) {
  const form = new FormData();
  form.set("file", file);
  form.set("dry_run", String(dryRun));
  return request<ImportResult>("POST", "/customers/import", form);
}

export const getTeam = () => request<TeamMember[]>("GET", "/team");

export const assignCustomers = (userId: number, customerIds: number[]) =>
  request<TeamMember>("PUT", `/team/${userId}/customers`, { customer_ids: customerIds });
