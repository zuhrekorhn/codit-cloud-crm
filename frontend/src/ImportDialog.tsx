import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";

import { ApiError } from "./api";
import type { ImportResult } from "./api-types";
import { importCustomers, TEMPLATE_URL } from "./customerApi";
import { Action, ActionLink, Dialog, DialogFooter, ErrorText } from "./ui";

export const summary = ({ customers, contacts }: ImportResult) =>
  `${customers} firma ve ${contacts} yetkili`;

/** Dosya önce denenir, sonuç görülüp onaylanınca kaydedilir. */
export function ImportDialog({
  onClose,
  onImported,
}: {
  onClose: () => void;
  onImported: (result: ImportResult) => void;
}) {
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const check = useMutation({
    mutationFn: async (picked: File) => {
      // Belleğe alırım: denetlenen ile kaydedilen, dosya arada değişse bile aynı olsun.
      const file = new File([await picked.arrayBuffer()], picked.name);
      return { file, result: await importCustomers(file, true) };
    },
    onError: () => {
      // Boşaltmazsam, düzeltilen dosya aynı adla yeniden seçilince tarayıcı bunu fark etmez.
      if (input.current) input.current.value = "";
    },
  });
  const save = useMutation({
    mutationFn: (file: File) => importCustomers(file, false),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ["customers"] });
      onImported(result);
    },
  });
  const error = save.error ?? check.error;
  const problems = error instanceof ApiError ? error.problems : [];
  const checked = check.data;

  return (
    <Dialog title="CSV'den müşteri al" wide onClose={onClose}>
      <div className="grid gap-3">
        <p>
          Şablonu Excel'de doldur ve CSV olarak kaydet. Firmanın birden çok yetkilisi varsa her
          yetkili için aynı firma adıyla bir satır daha ekle. Firma bilgileri ilk satırdan alınır.
        </p>
        <label className="grid gap-1">
          CSV dosyası
          <input
            ref={input}
            type="file"
            accept=".csv,text/csv"
            className="file:mr-3 file:h-[34px] file:rounded file:border file:border-solid file:border-line-3 file:bg-white file:px-3 file:font-medium"
            onChange={(event) => {
              save.reset();
              const file = event.target.files?.[0];
              if (file) check.mutate(file);
              else check.reset();
            }}
          />
        </label>
        {check.isPending && <p className="text-ink-2">Dosya denetleniyor</p>}
        {checked && !error && (
          <p role="status">
            Dosyada sorun yok. {summary(checked.result)} eklenecek. Henüz hiçbir şey kaydedilmedi.
          </p>
        )}
        {error && problems.length === 0 && <ErrorText>{error.message}</ErrorText>}
        {problems.length > 0 && (
          <div role="alert" className="grid gap-2">
            <p className="text-red">
              Hiçbir satır kaydedilmedi. Şunları düzeltip dosyayı yeniden seç:
            </p>
            <ul className="max-h-60 overflow-auto rounded border border-line px-3 py-1">
              {problems.map((problem, index) => (
                <li key={index} className="flex gap-3 py-1">
                  <span className="w-16 shrink-0 text-ink-2">{problem.line}. satır</span>
                  <span className="wrap-anywhere">{problem.message}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
      <DialogFooter>
        <span className="mr-auto">
          <ActionLink href={TEMPLATE_URL} download>
            Şablonu indir
          </ActionLink>
        </span>
        <Action onClick={onClose}>Vazgeç</Action>
        <Action
          primary
          disabled={!checked || !!error || save.isPending}
          onClick={() => checked && save.mutate(checked.file)}
        >
          Müşterileri ekle
        </Action>
      </DialogFooter>
    </Dialog>
  );
}
