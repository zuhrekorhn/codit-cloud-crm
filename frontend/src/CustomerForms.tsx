import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import type { ContactIn, ContactOut, CustomerIn, CustomerOut } from "./api-types";
import {
  addContact,
  BACKUP,
  createCustomer,
  STATUS,
  SUPPORT,
  updateContact,
  updateCustomer,
} from "./customerApi";
import { CheckBox, FieldGroup, FormDialog, Select, TextBox, TextInput } from "./ui";

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();

function readCustomer(form: FormData): CustomerIn {
  return {
    name: text(form, "name"),
    legal_name: text(form, "legal_name"),
    tax_office: text(form, "tax_office"),
    tax_number: text(form, "tax_number"),
    phone: text(form, "phone"),
    address: text(form, "address"),
    domains: text(form, "domains")
      .split(/[\s,;]+/)
      .filter(Boolean),
    status: text(form, "status") as CustomerIn["status"],
    support_level: text(form, "support_level") as CustomerIn["support_level"],
    backup: text(form, "backup") as CustomerIn["backup"],
    contract_start: text(form, "contract_start") || null,
    contract_end: text(form, "contract_end") || null,
    notes: text(form, "notes"),
  };
}

function readContact(form: FormData): ContactIn {
  return {
    full_name: text(form, "contact_name"),
    job_title: text(form, "contact_job"),
    email: text(form, "contact_email"),
    phone: text(form, "contact_phone"),
    can_approve_access: form.has("can_approve_access"),
    is_active: form.has("is_active"),
  };
}

function CustomerFields({ customer, name }: { customer?: CustomerOut; name?: string }) {
  return (
    <>
      <FieldGroup title="Firma">
        <TextInput label="Firma adı" name="name" required defaultValue={customer?.name ?? name} />
        <TextInput label="Ticari unvan" name="legal_name" defaultValue={customer?.legal_name} />
        <TextInput label="Vergi dairesi" name="tax_office" defaultValue={customer?.tax_office} />
        <TextInput
          label="Vergi numarası"
          name="tax_number"
          defaultValue={customer?.tax_number ?? ""}
        />
        <TextInput label="Telefon" name="phone" type="tel" defaultValue={customer?.phone} />
        <TextInput
          label="Mail alan adları"
          name="domains"
          placeholder="firma.com, firma.com.tr"
          defaultValue={customer?.domains.join(", ")}
        />
        <TextBox label="Adres" name="address" defaultValue={customer?.address} />
      </FieldGroup>
      <FieldGroup title="Hizmet">
        <Select label="Durum" name="status" options={STATUS} defaultValue={customer?.status} />
        <Select
          label="Destek"
          name="support_level"
          options={SUPPORT}
          defaultValue={customer?.support_level}
        />
        <TextInput
          label="Sözleşme başlangıcı"
          name="contract_start"
          type="date"
          defaultValue={customer?.contract_start ?? ""}
        />
        <TextInput
          label="Sözleşme bitişi"
          name="contract_end"
          type="date"
          defaultValue={customer?.contract_end ?? ""}
        />
        <Select label="Yedekleme" name="backup" options={BACKUP} defaultValue={customer?.backup} />
        <TextBox label="Not (şifre yazma)" name="notes" defaultValue={customer?.notes} />
      </FieldGroup>
    </>
  );
}

function ContactFields({ contact }: { contact?: ContactOut }) {
  const [active, setActive] = useState(contact?.is_active ?? true);
  const [approves, setApproves] = useState(contact?.can_approve_access ?? false);
  return (
    <>
      <TextInput label="Ad soyad" name="contact_name" required defaultValue={contact?.full_name} />
      <TextInput label="Görev" name="contact_job" defaultValue={contact?.job_title} />
      <TextInput
        label="E-posta"
        name="contact_email"
        type="email"
        required
        defaultValue={contact?.email}
      />
      <TextInput label="Telefon" name="contact_phone" type="tel" defaultValue={contact?.phone} />
      <CheckBox
        label="Şifre ve erişim talebi onaylayabilir"
        name="can_approve_access"
        checked={active && approves}
        disabled={!active}
        onChange={(event) => setApproves(event.target.checked)}
      />
      {contact ? (
        <CheckBox
          label="Firmada çalışıyor (ayrıldıysa işareti kaldır, kaydı silinmez)"
          name="is_active"
          checked={active}
          onChange={(event) => setActive(event.target.checked)}
        />
      ) : (
        <input type="hidden" name="is_active" value="on" />
      )}
    </>
  );
}

/** Kaydedince sunucunun döndürdüğü güncel müşteriyi önbelleğe koyar, yeniden sormaz. */
function useSaved(onSaved: (customer: CustomerOut) => void) {
  const queryClient = useQueryClient();
  return (customer: CustomerOut) => {
    queryClient.setQueryData(["customer", String(customer.id)], customer);
    void queryClient.invalidateQueries({ queryKey: ["customers"] });
    onSaved(customer);
  };
}

type Close = { onClose: () => void };

/** name: vCenter folder'ından eklenirken firma adı hazır gelir. */
export function NewCustomerDialog({
  name,
  onClose,
  onSaved,
}: Close & { name?: string; onSaved: (customer: CustomerOut) => void }) {
  const save = useMutation({ mutationFn: createCustomer, onSuccess: useSaved(onSaved) });
  return (
    <FormDialog
      title="Müşteri ekle"
      wide
      saveLabel="Ekle"
      save={save}
      read={(form) => ({ ...readCustomer(form), contacts: [readContact(form)] })}
      onClose={onClose}
    >
      <CustomerFields name={name} />
      <FieldGroup title="İlk yetkili kişi">
        <ContactFields />
      </FieldGroup>
    </FormDialog>
  );
}

export function EditCustomerDialog({ customer, onClose }: Close & { customer: CustomerOut }) {
  const save = useMutation({
    mutationFn: (data: CustomerIn) => updateCustomer(customer.id, data),
    onSuccess: useSaved(onClose),
  });
  return (
    <FormDialog title="Bilgileri düzenle" wide save={save} read={readCustomer} onClose={onClose}>
      <CustomerFields customer={customer} />
    </FormDialog>
  );
}

/** contact verilmezse yeni yetkili ekler. */
export function ContactDialog({
  customer,
  contact,
  onClose,
}: Close & { customer: CustomerOut; contact?: ContactOut }) {
  const save = useMutation({
    mutationFn: (data: ContactIn) =>
      contact ? updateContact(customer.id, contact.id, data) : addContact(customer.id, data),
    onSuccess: useSaved(onClose),
  });
  return (
    <FormDialog
      title={contact ? "Yetkiliyi düzenle" : "Yetkili ekle"}
      wide
      saveLabel={contact ? "Kaydet" : "Ekle"}
      save={save}
      read={readContact}
      onClose={onClose}
    >
      <FieldGroup>
        <ContactFields contact={contact} />
      </FieldGroup>
    </FormDialog>
  );
}
