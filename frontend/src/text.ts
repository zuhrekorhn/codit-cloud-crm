export const compare = new Intl.Collator("tr", { numeric: true }).compare;

/** Aramada büyük küçük harf ve Türkçe harf farkına bakılmaz: "cinar" yazan "Çınar"ı bulur. */
export const fold = (text: string) =>
  text.toLocaleLowerCase("tr").replaceAll("ı", "i").normalize("NFD").replace(/\p{M}/gu, "");

export function formatAgo(minutes: number) {
  if (minutes < 1) return "az önce";
  if (minutes < 60) return `${Math.floor(minutes)} dk önce`;
  if (minutes < 48 * 60) return `${Math.floor(minutes / 60)} saat önce`;
  return `${Math.floor(minutes / 1440)} gün önce`;
}

export const formatDate = (iso: string | null) => iso?.split("-").reverse().join(".") ?? "";
