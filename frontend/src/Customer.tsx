import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";

import type { ContactOut, CustomerOut } from "./api-types";
import { ContactDialog, EditCustomerDialog } from "./CustomerForms";
import { BACKUP, getCustomer, STATUS, SUPPORT } from "./customerApi";
import { Machines } from "./Machines";
import { formatDate } from "./text";
import { Action, type Column, LinkButton, Loaded, Page, Tab, Table, Tabs } from "./ui";
import { getMachines } from "./vcenterApi";

const BACK = (
  <p className="mb-1.5">
    <Link className="text-blue hover:underline" to="/musteriler">
      Müşteriler
    </Link>
  </p>
);

export function CustomerPage({ admin }: { admin: boolean }) {
  const { id = "" } = useParams();
  // Her okuma denetim kaydına "baktı" diye geçer. Pencereye dönmek yeni bir bakış sayılmaz.
  const customer = useQuery({
    queryKey: ["customer", id],
    queryFn: () => getCustomer(id),
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  if (!customer.data || customer.isError) {
    return (
      <Page title="Müşteri" above={BACK}>
        <Loaded query={customer}>{() => null}</Loaded>
      </Page>
    );
  }
  return <Details key={id} customer={customer.data} admin={admin} />;
}

function Details({ customer, admin }: { customer: CustomerOut; admin: boolean }) {
  const [tab, setTab] = useState<"info" | "machines" | "contacts">("info");
  const [editing, setEditing] = useState(false);
  const machines = useQuery({
    queryKey: ["machines", customer.id],
    queryFn: () => getMachines(customer.id),
  });
  const found = machines.data?.filter((machine) => !machine.missing_since).length;
  const working = customer.contacts.filter((contact) => contact.is_active).length;
  return (
    <Page
      title={customer.name}
      above={BACK}
      actions={admin && <Action onClick={() => setEditing(true)}>Bilgileri düzenle</Action>}
    >
      <Tabs>
        <Tab active={tab === "info"} onClick={() => setTab("info")}>
          Bilgiler
        </Tab>
        <Tab active={tab === "machines"} onClick={() => setTab("machines")}>
          Makineler{found !== undefined && ` (${found})`}
        </Tab>
        <Tab active={tab === "contacts"} onClick={() => setTab("contacts")}>
          Yetkililer ({working})
        </Tab>
      </Tabs>
      {tab === "info" && <Info customer={customer} />}
      {tab === "machines" && <Machines query={machines} />}
      {tab === "contacts" && <Contacts {...{ customer, admin }} />}
      {editing && <EditCustomerDialog customer={customer} onClose={() => setEditing(false)} />}
    </Page>
  );
}

function Info({ customer }: { customer: CustomerOut }) {
  const company: [string, string][] = [
    ["Ticari unvan", customer.legal_name],
    ["Vergi dairesi", customer.tax_office],
    ["Telefon", customer.phone],
    ["Mail alan adları", customer.domains.join(", ")],
    ["Adres", customer.address],
  ];
  // Bu ikisini sunucu yalnızca yöneticiye gönderir, başkasında null gelir.
  if (customer.tax_number !== null) company.splice(2, 0, ["Vergi numarası", customer.tax_number]);
  const service: [string, string][] = [
    ["Durum", STATUS[customer.status]],
    ["Destek", SUPPORT[customer.support_level]],
    ["Sözleşme başlangıcı", formatDate(customer.contract_start)],
    ["Sözleşme bitişi", formatDate(customer.contract_end)],
    ["Yedekleme", BACKUP[customer.backup]],
    ["Not", customer.notes],
  ];
  if (customer.assigned_to !== null) {
    service.push(["Atanan teknik kişiler", customer.assigned_to.join(", ")]);
  }
  return (
    <div className="grid grid-cols-2 gap-x-12 gap-y-6 max-md:grid-cols-1">
      <InfoList title="Firma" rows={company} />
      <InfoList title="Hizmet" rows={service} />
    </div>
  );
}

function InfoList({ title, rows }: { title: string; rows: [string, string][] }) {
  return (
    <section>
      <h2 className="mb-1.5 text-[15px] font-semibold">{title}</h2>
      <dl>
        {rows.map(([label, value]) => (
          <div
            key={label}
            className="grid grid-cols-[150px_minmax(0,1fr)] gap-3 border-b border-line py-[7px]"
          >
            <dt className="text-ink-2">{label}</dt>
            <dd className="whitespace-pre-line wrap-anywhere">{value || "–"}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Contacts({ customer, admin }: { customer: CustomerOut; admin: boolean }) {
  const [open, setOpen] = useState<ContactOut | "new" | null>(null);
  const columns: Column<ContactOut>[] = [
    {
      head: "Ad",
      cell: (c) => (
        <>
          {c.full_name}
          {!c.is_active && <span className="text-ink-2"> (firmadan ayrıldı)</span>}
        </>
      ),
    },
    { head: "Görev", minor: true, cell: (c) => c.job_title || "–" },
    { head: "E-posta", cell: (c) => c.email },
    { head: "Telefon", minor: true, cell: (c) => c.phone || "–" },
    {
      // Telefonda da görünür: şifre isteyen kişinin buna yetkisi var mı, en önemli bilgi bu.
      head: "Şifre ve erişim onayı",
      cell: (c) =>
        c.can_approve_access ? "Verebilir" : <span className="text-ink-2">Veremez</span>,
    },
  ];
  if (admin) {
    columns.push({
      head: "",
      cell: (c) => (
        <LinkButton aria-label={`${c.full_name} kişisini düzenle`} onClick={() => setOpen(c)}>
          Düzenle
        </LinkButton>
      ),
    });
  }
  return (
    <>
      {admin && (
        <div className="mb-3">
          <Action onClick={() => setOpen("new")}>Yetkili ekle</Action>
        </div>
      )}
      <Table columns={columns} rows={customer.contacts} empty="Yetkili yok." />
      {open && (
        <ContactDialog
          customer={customer}
          contact={open === "new" ? undefined : open}
          onClose={() => setOpen(null)}
        />
      )}
    </>
  );
}
