import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { request } from "./api";
import type { FolderList, Machine, SyncState } from "./api-types";
import { compare } from "./text";

export const getMachines = (customerId: number) =>
  request<Machine[]>("GET", `/customers/${customerId}/machines`);

// Sıralamayı burada yaparım: PostgreSQL "/" işaretini yok sayıp alt folder'ı üstünden ayırıyor.
const inTreeOrder = (list: FolderList): FolderList => ({
  ...list,
  folders: list.folders.toSorted((a, b) => compare(a.path, b.path)),
});

export const getFolders = async () =>
  inTreeOrder(await request<FolderList>("GET", "/vcenter/folders"));

/** customerId null ise eşleşmeyi kaldırır. */
export const matchFolder = async (folderId: number, customerId: number | null) =>
  inTreeOrder(
    await request<FolderList>("PUT", `/vcenter/folders/${folderId}`, { customer_id: customerId }),
  );

export const requestSync = () => request<SyncState>("POST", "/vcenter/sync");

/** Son okuma. Yeni bir okuma bitince ekrandaki makine ve folder listelerini de tazeler. */
export function useSyncState() {
  const queryClient = useQueryClient();
  const state = useQuery({
    queryKey: ["sync"],
    queryFn: () => request<SyncState>("GET", "/vcenter/state"),
    refetchInterval: (query) => (query.state.data?.reading ? 2_000 : 60_000),
  });
  const readAt = state.data?.last_read_at;
  const known = useRef(readAt);
  useEffect(() => {
    if (known.current !== undefined && known.current !== readAt) {
      void queryClient.invalidateQueries({ queryKey: ["machines"] });
      void queryClient.invalidateQueries({ queryKey: ["folders"] });
    }
    known.current = readAt;
  }, [readAt, queryClient]);
  return state;
}
