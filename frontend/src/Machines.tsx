import { useMutation, type UseQueryResult, useQueryClient } from "@tanstack/react-query";

import type { Machine } from "./api-types";
import { formatAgo } from "./text";
import { Action, type Column, ErrorText, Loaded, Table } from "./ui";
import { requestSync, useSyncState } from "./vcenterApi";

const STALE_MINUTES = 60; // worker 15 dakikada bir okur, bu kadar gecikme arıza demektir

const size = (gb: number) => `${gb.toLocaleString("tr", { maximumFractionDigits: 1 })} GB`;

const COLUMNS: Column<Machine>[] = [
  {
    head: "Makine",
    sort: (m) => m.name,
    cell: (m) => (
      <>
        {m.name}
        {m.missing_since && <span className="text-ink-2"> (vCenter'da artık görünmüyor)</span>}
      </>
    ),
  },
  {
    head: "Durum",
    sort: (m) => (m.is_on ? "0" : "1"),
    cell: (m) => (m.is_on ? "Çalışıyor" : <span className="text-ink-2">Kapalı</span>),
  },
  { head: "CPU", sort: (m) => String(m.cpu), cell: (m) => m.cpu },
  { head: "Bellek", sort: (m) => String(m.memory_mb), cell: (m) => size(m.memory_mb / 1024) },
  { head: "Disk", minor: true, sort: (m) => String(m.disk_gb), cell: (m) => size(m.disk_gb) },
  {
    head: "Bildirdiği IP",
    minor: true,
    cell: (m) => m.seen_ips.map((ip) => <div key={ip}>{ip}</div>),
  },
];

export function Machines({ query }: { query: UseQueryResult<Machine[]> }) {
  return (
    <>
      <SyncLine />
      <Loaded query={query}>
        {(machines) => (
          <Table columns={COLUMNS} rows={machines} empty="Bu müşterinin makinesi yok." />
        )}
      </Loaded>
      <p className="mt-2 text-ink-2">
        IP adreslerini makinenin kendisi bildiriyor. Kayıtlı IP ataması yerine geçmez.
      </p>
    </>
  );
}

/** vCenter'dan gelen her bilginin yanında son okuma saati yazar (TASARIM.md). */
export function SyncLine() {
  const queryClient = useQueryClient();
  const state = useSyncState();
  const refresh = useMutation({
    mutationFn: requestSync,
    onSuccess: (data) => queryClient.setQueryData(["sync"], data),
  });
  if (!state.data) return null;
  const { last_read_at, reading, error } = state.data;
  const minutes = last_read_at ? (state.dataUpdatedAt - Date.parse(last_read_at)) / 60_000 : null;
  return (
    <div className="mb-3 grid gap-1.5">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-ink-2">
          {minutes === null
            ? "vCenter henüz okunmadı."
            : `vCenter'dan ${formatAgo(minutes)} okundu.`}
        </span>
        <Action disabled={reading || refresh.isPending} onClick={() => refresh.mutate()}>
          {reading ? "Okunuyor" : "Şimdi yenile"}
        </Action>
      </div>
      {minutes !== null && minutes > STALE_MINUTES && (
        <ErrorText>Bu bilgi eski olabilir, vCenter bir süredir okunamıyor.</ErrorText>
      )}
      {error && <ErrorText>Son okuma başarısız: {error}</ErrorText>}
      {refresh.error && <ErrorText>{refresh.error.message}</ErrorText>}
    </div>
  );
}
