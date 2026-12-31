import type { UseMutationResult, UseQueryResult } from "@tanstack/react-query";
import { type ComponentProps, type ReactNode, useEffect, useId, useRef, useState } from "react";

import { compare } from "./text";

export function Button({ className = "", ...props }: ComponentProps<"button">) {
  return (
    <button
      className={`h-10 rounded bg-blue px-4 font-medium text-white hover:bg-blue-dark disabled:opacity-60 ${className}`}
      {...props}
    />
  );
}

export function LinkButton(props: ComponentProps<"button">) {
  return (
    <button type="button" className="whitespace-nowrap text-blue hover:underline" {...props} />
  );
}

export function Field({ label, ...props }: ComponentProps<"input"> & { label: string }) {
  return (
    <label className="grid gap-1 font-medium">
      {label}
      <input
        className="h-10 rounded border border-line-2 bg-white px-3 font-normal"
        required
        {...props}
      />
    </label>
  );
}

export function ErrorText({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="text-red">
      {children}
    </p>
  );
}

/** Bir sayfada tek mavi düğme olur (TASARIM.md): o sayfanın ana işi. */
const actionClass = (primary: boolean) =>
  `inline-flex h-[34px] items-center rounded border px-3 font-medium whitespace-nowrap disabled:opacity-60 ${
    primary
      ? "border-blue bg-blue text-white hover:bg-blue-dark"
      : "border-line-3 bg-white hover:bg-sunk"
  }`;

export function Action({ primary = false, ...props }: ComponentProps<"button"> & Primary) {
  return <button type="button" className={actionClass(primary)} {...props} />;
}

export function ActionLink({ primary = false, ...props }: ComponentProps<"a"> & Primary) {
  return <a className={actionClass(primary)} {...props} />;
}

type Primary = { primary?: boolean };

export function Page({
  title,
  above,
  actions,
  children,
}: {
  title: string;
  above?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <main className="mx-auto w-full max-w-[1320px] px-6 pt-6 pb-14 max-sm:px-4">
      {above}
      <div className="mb-4 flex flex-wrap items-center gap-2.5">
        <h1 className="mr-auto text-xl font-semibold">{title}</h1>
        {actions}
      </div>
      {children}
    </main>
  );
}

/** Bir isteğin dört hali: yükleniyor, hata, boş ve dolu. Son ikisini içerik gösterir. */
export function Loaded<T>({
  query,
  children,
}: {
  query: UseQueryResult<T>;
  children: (data: T) => ReactNode;
}) {
  // Önce hataya bakılır: ataması kalkan kişi, ekranda kalmış eski bilgiyi görmemeli.
  if (query.isError) {
    return (
      <div className="grid justify-items-start gap-3">
        <ErrorText>{query.error.message}</ErrorText>
        <Action onClick={() => void query.refetch()}>Yeniden dene</Action>
      </div>
    );
  }
  if (query.isPending) return <p className="text-ink-2">Yükleniyor</p>;
  return children(query.data);
}

export type Column<T> = {
  head: string;
  cell: (row: T) => ReactNode;
  sort?: (row: T) => string;
  minor?: boolean; // telefonda gizlenir
};

export function Table<T extends { id: number }>({
  columns,
  rows,
  empty,
}: {
  columns: Column<T>[];
  rows: T[];
  empty: string;
}) {
  const [order, setOrder] = useState<{ head: string; down: boolean } | null>(null);
  const sort = columns.find((column) => column.head === order?.head)?.sort;
  const sorted = sort
    ? rows.toSorted((a, b) => compare(sort(a), sort(b)) * (order?.down ? -1 : 1))
    : rows;
  const cellClass = (column: Column<T>) =>
    `px-3 max-sm:px-2 ${column.minor ? "max-sm:hidden" : ""}`;

  return (
    <table className="w-full border-collapse">
      <thead>
        <tr className="h-9 border-y border-line bg-sunk text-left whitespace-nowrap text-ink-2">
          {columns.map((column) => {
            const active = order?.head === column.head;
            return (
              <th
                key={column.head}
                className={`font-medium ${cellClass(column)}`}
                aria-sort={active ? (order.down ? "descending" : "ascending") : undefined}
              >
                {column.sort ? (
                  <button
                    type="button"
                    className="hover:text-ink"
                    onClick={() => setOrder({ head: column.head, down: active && !order.down })}
                  >
                    {column.head}
                    {active && (order.down ? " ↓" : " ↑")}
                  </button>
                ) : (
                  column.head
                )}
              </th>
            );
          })}
        </tr>
      </thead>
      <tbody>
        {sorted.map((row) => (
          <tr key={row.id} className="border-b border-line hover:bg-sunk">
            {columns.map((column) => (
              <td key={column.head} className={`py-2 wrap-anywhere ${cellClass(column)}`}>
                {column.cell(row)}
              </td>
            ))}
          </tr>
        ))}
        {rows.length === 0 && (
          <tr>
            <td colSpan={columns.length} className="px-3 py-9 text-center text-ink-2">
              {empty}
            </td>
          </tr>
        )}
      </tbody>
    </table>
  );
}

/** Açık olduğu sürece ekranda durur. Kapatmak için onClose'da kaldırılır. */
export function Dialog({
  title,
  wide = false,
  onClose,
  children,
}: {
  title: string;
  wide?: boolean;
  onClose: () => void;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      aria-labelledby={id}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      className={`m-auto w-full rounded-md p-[22px] text-ink shadow-2xl backdrop:bg-bar/45 ${
        wide ? "max-w-[min(720px,94vw)]" : "max-w-[min(420px,94vw)]"
      }`}
    >
      <h2 id={id} className="mb-3.5 text-[17px] font-semibold">
        {title}
      </h2>
      {children}
    </dialog>
  );
}

export function Tabs({ children }: { children: ReactNode }) {
  return <div className="mb-3.5 flex gap-[22px] border-b border-line">{children}</div>;
}

export function Tab({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`-mb-px border-b-2 py-2 ${
        active ? "border-blue font-semibold" : "border-transparent text-ink-2 hover:text-ink"
      }`}
    >
      {children}
    </button>
  );
}

export function FormDialog<T>({
  title,
  wide,
  save,
  saveLabel = "Kaydet",
  read,
  onClose,
  children,
}: {
  title: string;
  wide?: boolean;
  save: UseMutationResult<unknown, Error, T>;
  saveLabel?: string;
  read: (form: FormData) => T;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <Dialog title={title} wide={wide} onClose={onClose}>
      <form
        className="grid gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(read(new FormData(event.currentTarget)));
        }}
      >
        {children}
        {save.error && <ErrorText>{save.error.message}</ErrorText>}
        <DialogFooter>
          <Action onClick={onClose}>Vazgeç</Action>
          <Action primary type="submit" disabled={save.isPending}>
            {saveLabel}
          </Action>
        </DialogFooter>
      </form>
    </Dialog>
  );
}

export function DialogFooter({ children }: { children: ReactNode }) {
  return <div className="mt-2 flex justify-end gap-2.5">{children}</div>;
}

export function FieldGroup({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <fieldset className="grid grid-cols-2 gap-x-4 gap-y-3 max-sm:grid-cols-1">
      {title && <legend className="py-2 text-[15px] font-semibold">{title}</legend>}
      {children}
    </fieldset>
  );
}

const inputClass = "w-full rounded border border-line-2 bg-white px-2.5";

export function TextInput({ label, ...props }: ComponentProps<"input"> & { label: string }) {
  return (
    <label className="grid content-start gap-1">
      <span>
        {label}
        {props.required && " *"}
      </span>
      <input className={`h-[34px] ${inputClass}`} {...props} />
    </label>
  );
}

export function TextBox({ label, ...props }: ComponentProps<"textarea"> & { label: string }) {
  return (
    <label className="col-span-full grid gap-1">
      {label}
      <textarea className={`min-h-16 py-1.5 ${inputClass}`} {...props} />
    </label>
  );
}

export function Select({
  label,
  options,
  ...props
}: ComponentProps<"select"> & {
  label: string;
  // Sırası önemliyse çift listesi ver: nesnede sayı gibi görünen anahtarlar başa dizilir.
  options: Record<string, string> | (readonly [string, string])[];
}) {
  return (
    <label className="grid content-start gap-1">
      {label}
      <select className={`h-[34px] ${inputClass}`} {...props}>
        {(Array.isArray(options) ? options : Object.entries(options)).map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

export function CheckBox({ label, ...props }: ComponentProps<"input"> & { label: string }) {
  return (
    <label className="col-span-full flex items-center gap-2 py-0.5">
      <input type="checkbox" className="size-[17px] shrink-0 accent-blue" {...props} />
      {label}
    </label>
  );
}

export function SearchBox({ label, ...props }: ComponentProps<"input"> & { label: string }) {
  return (
    <input
      type="search"
      aria-label={label}
      placeholder={label}
      className="h-[34px] w-[250px] rounded border border-line-2 bg-white px-2.5 max-sm:w-full"
      {...props}
    />
  );
}
