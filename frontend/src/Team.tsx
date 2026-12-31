import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import type { CustomerRow, TeamMember } from "./api-types";
import { assignCustomers, getCustomers, getTeam } from "./customerApi";
import { fold } from "./text";
import {
  ActionLink,
  CheckBox,
  type Column,
  FormDialog,
  LinkButton,
  Loaded,
  Page,
  SearchBox,
  Table,
} from "./ui";

export function Team() {
  const team = useQuery({ queryKey: ["team"], queryFn: getTeam });
  const customers = useQuery({ queryKey: ["customers"], queryFn: getCustomers });
  const [member, setMember] = useState<TeamMember | null>(null);
  const columns: Column<TeamMember>[] = [
    { head: "Ad", sort: (m) => m.full_name, cell: (m) => m.full_name },
    { head: "E-posta", minor: true, cell: (m) => m.email },
    { head: "Yetki", cell: (m) => (m.role === "admin" ? "Yönetici" : "Teknik") },
    {
      head: "Gördüğü müşteriler",
      cell: (m) =>
        m.role === "admin"
          ? "Hepsi"
          : customers.data
              ?.filter((c) => m.customer_ids.includes(c.id))
              .map((c) => c.name)
              .join(", ") || <span className="text-ink-2">Atanmadı</span>,
    },
    {
      head: "",
      cell: (m) =>
        m.role === "technician" && (
          <LinkButton
            aria-label={`${m.full_name} kişisine müşteri ata`}
            onClick={() => setMember(m)}
          >
            Müşteri ata
          </LinkButton>
        ),
    },
  ];
  return (
    <Page
      title="Ekip"
      actions={
        <ActionLink primary href="/admin/accounts/user/">
          Kullanıcıları yönet
        </ActionLink>
      }
    >
      <Loaded query={customers}>
        {() => (
          <Loaded query={team}>
            {(members) => <Table columns={columns} rows={members} empty="Kimse yok." />}
          </Loaded>
        )}
      </Loaded>
      {member && customers.data && (
        <AssignDialog member={member} customers={customers.data} onClose={() => setMember(null)} />
      )}
    </Page>
  );
}

function AssignDialog({
  member,
  customers,
  onClose,
}: {
  member: TeamMember;
  customers: CustomerRow[];
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [chosen, setChosen] = useState(new Set(member.customer_ids));
  const [search, setSearch] = useState("");
  const save = useMutation({
    mutationFn: (ids: number[]) => assignCustomers(member.id, ids),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["team"] });
      onClose();
    },
  });
  const shown = customers.filter((c) => fold(c.name).includes(fold(search.trim())));
  return (
    <FormDialog
      title={`${member.full_name} hangi müşterileri görsün?`}
      save={save}
      // Seçim formdan değil durumdan okunur: aramanın gizlediği işaretli firmalar düşmesin.
      read={() => [...chosen]}
      onClose={onClose}
    >
      <SearchBox
        label="Müşteri ara"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
      <div className="h-56 overflow-auto rounded border border-line px-3 py-1">
        {shown.map((customer) => (
          <CheckBox
            key={customer.id}
            label={customer.name}
            checked={chosen.has(customer.id)}
            onChange={(event) => {
              const next = new Set(chosen);
              if (event.target.checked) next.add(customer.id);
              else next.delete(customer.id);
              setChosen(next);
            }}
          />
        ))}
        {shown.length === 0 && <p className="py-1 text-ink-2">Eşleşen müşteri yok.</p>}
      </div>
      <p className="text-ink-2">{chosen.size} müşteri seçili.</p>
    </FormDialog>
  );
}
