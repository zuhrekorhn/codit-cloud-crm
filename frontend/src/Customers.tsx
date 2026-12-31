import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router";

import type { CustomerRow } from "./api-types";
import { NewCustomerDialog } from "./CustomerForms";
import { getCustomers, STATUS, SUPPORT } from "./customerApi";
import { ImportDialog, summary } from "./ImportDialog";
import { fold, formatDate } from "./text";
import { Action, type Column, Loaded, Page, SearchBox, Table } from "./ui";

const COLUMNS: Column<CustomerRow>[] = [
  {
    head: "Müşteri",
    sort: (c) => c.name,
    cell: (c) => (
      <Link className="text-blue hover:underline" to={`/musteriler/${c.id}`}>
        {c.name}
      </Link>
    ),
  },
  {
    head: "Yetkili",
    sort: (c) => c.contacts[0] ?? "",
    cell: ({ contacts: [first, ...others] }) => (
      <>
        {first ?? "–"}
        {others.length > 0 && <span className="text-ink-2"> ve {others.length} kişi daha</span>}
      </>
    ),
  },
  { head: "Durum", sort: (c) => STATUS[c.status], cell: (c) => STATUS[c.status] },
  {
    head: "Destek",
    minor: true,
    sort: (c) => SUPPORT[c.support_level],
    cell: (c) => SUPPORT[c.support_level],
  },
  {
    head: "Sözleşme bitişi",
    minor: true,
    sort: (c) => c.contract_end ?? "",
    cell: (c) => formatDate(c.contract_end) || "–",
  },
];

export function Customers({ admin }: { admin: boolean }) {
  const customers = useQuery({ queryKey: ["customers"], queryFn: getCustomers });
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState<"new" | "import" | null>(null);
  const [notice, setNotice] = useState("");
  const navigate = useNavigate();
  const close = () => setOpen(null);
  const wanted = fold(search.trim());
  const empty = wanted
    ? "Eşleşen müşteri yok."
    : admin
      ? "Henüz müşteri yok."
      : "Sana atanmış müşteri yok. Yöneticin atayınca burada görünür.";

  return (
    <Page
      title="Müşteriler"
      actions={
        admin && (
          <>
            <Action onClick={() => setOpen("import")}>CSV'den al</Action>
            <Action primary onClick={() => setOpen("new")}>
              Müşteri ekle
            </Action>
          </>
        )
      }
    >
      {notice && (
        <p role="status" className="mb-3">
          {notice}
        </p>
      )}
      <div className="mb-3">
        <SearchBox
          label="Firma veya yetkili ara"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      <Loaded query={customers}>
        {(rows) => (
          <Table
            columns={COLUMNS}
            rows={rows.filter((c) =>
              [c.name, ...c.contacts].some((text) => fold(text).includes(wanted)),
            )}
            empty={empty}
          />
        )}
      </Loaded>
      {open === "new" && (
        <NewCustomerDialog
          onClose={close}
          onSaved={(customer) => void navigate(`/musteriler/${customer.id}`)}
        />
      )}
      {open === "import" && (
        <ImportDialog
          onClose={close}
          onImported={(result) => {
            close();
            setNotice(`${summary(result)} eklendi.`);
          }}
        />
      )}
    </Page>
  );
}
