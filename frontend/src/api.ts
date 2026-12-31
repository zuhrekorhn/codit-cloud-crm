import type { SessionOut } from "./api-types";

const OFFLINE = "Sunucuya ulaşılamadı. Biraz sonra yeniden dene.";

/** Sunucunun saydığı sorunlar. CSV'de her sorunun satır numarası da gelir. */
type Problem = { line?: number; message: string };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly problems: Problem[] = [],
  ) {
    super(message);
  }
}

/** Oturum bitti ya da hesap kapatıldı. Görülünce giriş ekranına dönülür (queryClient.ts). */
export class SignedOutError extends ApiError {}

function csrfToken(): string {
  return document.cookie.match(/(?:^|; )crm_csrf=([^;]+)/)?.[1] ?? "";
}

async function send(method: string, url: string, body?: unknown) {
  const isForm = body instanceof FormData; // dosya: başlığını tarayıcı kendisi yazar
  const response = await fetch(url, {
    method,
    headers: {
      Accept: "application/json",
      ...(method !== "GET" && { "X-CSRFToken": csrfToken() }),
      ...(body !== undefined && !isForm && { "Content-Type": "application/json" }),
    },
    body: body === undefined || isForm ? body : JSON.stringify(body),
  }).catch(() => {
    throw new ApiError(0, OFFLINE);
  });
  const data = await response.json().catch(() => null);
  return { status: response.status, data };
}

const MESSAGES: Record<number, string> = {
  404: "Kayıt bulunamadı ya da görme yetkin yok.",
  422: "Eksik ya da hatalı bir alan var.",
  429: "Çok fazla deneme yapıldı. Birkaç dakika sonra yeniden dene.",
};

function fail(status: number, data: { errors?: Problem[]; detail?: unknown } | null): never {
  const problems = data?.errors ?? [];
  const reason = problems.map((problem) => problem.message).join(" ");
  const detail = typeof data?.detail === "string" ? data.detail : OFFLINE;
  throw new ApiError(status, MESSAGES[status] ?? (reason || detail), problems);
}

/** Uygulamanın kendi API'sine istek. T, OpenAPI'den üretilen api-types.ts'ten gelir. */
export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const { status, data } = await send(method, "/api" + path, body);
  if (status === 401) throw new SignedOutError(401, "Oturumun kapandı. Yeniden giriş yap.");
  return status < 300 ? data : fail(status, data);
}

export const getSession = () => request<SessionOut>("GET", "/session");

const AUTH = "/_allauth/browser/v1/";

export async function logout(): Promise<void> {
  // Çıkış başarılı olunca da 401 döner: "artık giriş yapmış değilsin".
  const { status, data } = await send("DELETE", AUTH + "auth/session");
  if (status !== 200 && status !== 401) fail(status, data);
}

/** Parola doğruysa sıradaki adımı döner. */
export async function login(email: string, password: string): Promise<"code" | "done"> {
  const attempt = () => send("POST", AUTH + "auth/login", { email, password });
  let { status, data } = await attempt();
  if (status === 409) {
    // Bu tarayıcıda yarım kalmış bir oturum var.
    await logout();
    ({ status, data } = await attempt());
  }
  if (status === 200) return "done";
  const flows: { id: string; is_pending?: boolean }[] = data?.data?.flows ?? [];
  if (status === 401 && flows.some((f) => f.id === "mfa_authenticate" && f.is_pending)) {
    return "code";
  }
  return fail(status, data);
}

export async function submitCode(code: string): Promise<void> {
  const { status, data } = await send("POST", AUTH + "auth/2fa/authenticate", { code });
  if (status !== 200) fail(status, data);
}

export type TotpSetup = { secret: string; totp_url: string };

export async function getTotpSetup(): Promise<TotpSetup> {
  // Telefon henüz tanıtılmadığında 404 ile birlikte yeni anahtar gelir.
  const { status, data } = await send("GET", AUTH + "account/authenticators/totp");
  return status === 404 && data?.meta?.secret ? data.meta : fail(status, data);
}

/** Telefonu tanıtır ve yalnızca bir kez gösterilen kurtarma kodlarını döner. */
export async function activateTotp(code: string): Promise<string[]> {
  const activated = await send("POST", AUTH + "account/authenticators/totp", { code });
  if (activated.status === 401) {
    throw new ApiError(401, "Süre doldu. Çıkış yapıp yeniden giriş yap.");
  }
  if (activated.status !== 200) fail(activated.status, activated.data);
  const { status, data } = await send("GET", AUTH + "account/authenticators/recovery-codes");
  return status === 200 ? data.data.unused_codes : fail(status, data);
}
