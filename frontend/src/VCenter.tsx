import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import type { CustomerRow, FolderList, FolderRow, LooseMachine } from "./api-types";
import { NewCustomerDialog } from "./CustomerForms";
import { getCustomers } from "./customerApi";
import { SyncLine } from "./Machines";
import {
  type Column,
  ErrorText,
  FormDialog,
  LinkButton,
  Loaded,
  Page,
  Select,
  Tab,
  Table,
  Tabs,
} from "./ui";
import { getFolders, matchFolder } from "./vcenterApi";

type Match = { folder: number; customer: number | null };

export function VCenter() {
  const folders = useQuery({ queryKey: ["folders"], queryFn: getFolders });
  const customers = useQuery({ queryKey: ["customers"], queryFn: getCustomers });
  return (
    <Page title="vCenter">
      <SyncLine />
      <Loaded query={customers}>
        {(rows) => (
          <Loaded query={folders}>{(data) => <Matching data={data} customers={rows} />}</Loaded>
        )}
      </Loaded>
    </Page>
  );
}

function Matching({ data, customers }: { data: FolderList; customers: CustomerRow[] }) {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"folders" | "machines">("folders");
  const [picking, setPicking] = useState<FolderRow | null>(null);
  const [creating, setCreating] = useState<FolderRow | null>(null);
  const match = useMutation({
    mutationFn: ({ folder, customer }: Match) => matchFolder(folder, customer),
    onSuccess: (result) => {
      queryClient.setQueryData(["folders"], result);
      void queryClient.invalidateQueries({ queryKey: ["machines"] });
      setPicking(null);
    },
  });
  const names = new Map(customers.map((customer) => [customer.id, customer.name]));

  const folderColumns: Column<FolderRow>[] = [
    { head: "Folder", sort: (f) => f.path, cell: (f) => f.path },
    { head: "Makine", minor: true, sort: (f) => String(f.machines), cell: (f) => f.machines },
    { head: "Müşteri", cell: (f) => <Owner folder={f} names={names} /> },
    {
      head: "",
      cell: (f) => (
        <span className="flex flex-wrap gap-x-4">
          {f.suggested_customer_id !== null && (
            <LinkButton
              aria-label={`${f.path} önerisini onayla`}
              disabled={match.isPending}
              onClick={() => match.mutate({ folder: f.id, customer: f.suggested_customer_id })}
            >
              Onayla
            </LinkButton>
          )}
          <LinkButton
            aria-label={`${f.path} için müşteri seç`}
            onClick={() => {
              match.reset();
              setPicking(f);
            }}
          >
            {f.customer_id === null ? "Müşteri seç" : "Değiştir"}
          </LinkButton>
        </span>
      ),
    },
  ];

  return (
    <>
      <Tabs>
        <Tab active={tab === "folders"} onClick={() => setTab("folders")}>
          Folder'lar ({data.folders.length})
        </Tab>
        <Tab active={tab === "machines"} onClick={() => setTab("machines")}>
          Müşterisi olmayan makineler ({data.loose_machines.length})
        </Tab>
      </Tabs>
      {match.error && !picking && <ErrorText>{match.error.message}</ErrorText>}
      {tab === "folders" ? (
        <>
          <p className="mb-3 text-ink-2">
            Bir folder'ı müşteriye bağlayınca içindeki bütün makineler, alt folder'lar dahil, o
            müşteride görünür.
          </p>
          <Table columns={folderColumns} rows={data.folders} empty="vCenter'da folder yok." />
        </>
      ) : (
        <Table
          columns={LOOSE_COLUMNS}
          rows={data.loose_machines}
          empty="Bütün makinelerin müşterisi belli."
        />
      )}
      {picking && (
        <FormDialog<Match>
          title={picking.path}
          save={match}
          read={(form) => ({
            folder: picking.id,
            customer: Number(form.get("customer")) || null,
          })}
          onClose={() => setPicking(null)}
        >
          <Select
            label="Müşteri"
            name="customer"
            defaultValue={picking.customer_id ?? picking.suggested_customer_id ?? ""}
            options={[
              ["", "Bağlı değil"],
              ...customers.map((c) => [String(c.id), c.name] as const),
            ]}
          />
          <p>
            Listede yoksa{" "}
            <LinkButton
              onClick={() => {
                setCreating(picking);
                setPicking(null);
              }}
            >
              yeni müşteri ekle
            </LinkButton>
          </p>
        </FormDialog>
      )}
      {creating && (
        <NewCustomerDialog
          name={creating.name}
          onClose={() => setCreating(null)}
          onSaved={(customer) => {
            setCreating(null);
            match.mutate({ folder: creating.id, customer: customer.id });
          }}
        />
      )}
    </>
  );
}

const LOOSE_COLUMNS: Column<LooseMachine>[] = [
  { head: "Makine", sort: (m) => m.name, cell: (m) => m.name },
  {
    head: "Folder",
    sort: (m) => m.folder ?? "",
    cell: (m) => m.folder ?? <span className="text-ink-2">Folder dışında</span>,
  },
];

function Owner({ folder, names }: { folder: FolderRow; names: Map<number, string> }) {
  if (folder.customer_id !== null) {
    return (
      <Link className="text-blue hover:underline" to={`/musteriler/${folder.customer_id}`}>
        {names.get(folder.customer_id)}
      </Link>
    );
  }
  if (folder.inherited_customer_id !== null) {
    return (
      <span className="text-ink-2">{names.get(folder.inherited_customer_id)} (üst folder'dan)</span>
    );
  }
  if (folder.suggested_customer_id !== null) {
    return <span className="text-ink-2">Öneri: {names.get(folder.suggested_customer_id)}</span>;
  }
  return "–";
}
