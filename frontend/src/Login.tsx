import { useMutation, useQuery } from "@tanstack/react-query";
import { QRCodeSVG } from "qrcode.react";
import { type FormEvent, type ReactNode, useState } from "react";

import { activateTotp, getTotpSetup, login, logout, submitCode } from "./api";
import { Button, ErrorText, Field, LinkButton } from "./ui";

type Done = { onDone: () => void };

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto grid w-full max-w-sm gap-5 px-5 py-14">
      <h1 className="text-xl font-semibold">{title}</h1>
      {children}
    </main>
  );
}

const value = (event: FormEvent<HTMLFormElement>, name: string) =>
  String(new FormData(event.currentTarget).get(name) ?? "").trim();

const codeInput = {
  name: "code",
  autoComplete: "one-time-code",
  autoFocus: true,
  spellCheck: false,
} as const;

export function Login({ onDone }: Done) {
  const [step, setStep] = useState<"password" | "code" | "recovery">("password");

  const password = useMutation({
    mutationFn: (form: { email: string; password: string }) => login(form.email, form.password),
    onSuccess: (next) => (next === "code" ? setStep("code") : onDone()),
  });
  const code = useMutation({ mutationFn: submitCode, onSuccess: onDone });

  if (step === "password") {
    return (
      <Panel title="Giriş yap">
        <form
          className="grid gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            const form = new FormData(event.currentTarget);
            password.mutate({
              email: String(form.get("email")).trim(),
              password: String(form.get("password")),
            });
          }}
        >
          <Field label="E-posta" name="email" type="email" autoComplete="username" autoFocus />
          <Field label="Parola" name="password" type="password" autoComplete="current-password" />
          {password.error && <ErrorText>{password.error.message}</ErrorText>}
          <Button disabled={password.isPending}>Devam et</Button>
        </form>
        <p className="text-ink-2">Hesabın yoksa ya da parolanı unuttuysan yöneticine söyle.</p>
      </Panel>
    );
  }

  const recovery = step === "recovery";
  return (
    <Panel title={recovery ? "Kurtarma kodunu yaz" : "Telefonundaki kodu yaz"}>
      <form
        key={step}
        className="grid gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          code.mutate(value(event, "code"));
        }}
      >
        {recovery ? (
          <Field label="Kurtarma kodu" {...codeInput} />
        ) : (
          <Field label="6 haneli kod" inputMode="numeric" maxLength={6} {...codeInput} />
        )}
        {code.error && <ErrorText>{code.error.message}</ErrorText>}
        <Button disabled={code.isPending}>Giriş yap</Button>
      </form>
      <div className="flex justify-between">
        <LinkButton
          onClick={() => {
            code.reset();
            setStep(recovery ? "code" : "recovery");
          }}
        >
          {recovery ? "Telefon kodunu kullan" : "Telefonum yanımda değil"}
        </LinkButton>
        <LinkButton
          onClick={() => {
            code.reset();
            setStep("password");
          }}
        >
          Geri dön
        </LinkButton>
      </div>
    </Panel>
  );
}

export function MfaSetup({ onDone }: Done) {
  // Her istek yeni bir anahtar üretir. Kişi telefonuna bakıp döndüğünde kare kod değişmemeli.
  const setup = useQuery({
    queryKey: ["totp-setup"],
    queryFn: getTotpSetup,
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  const activate = useMutation({ mutationFn: activateTotp });
  const leave = useMutation({ mutationFn: logout, onSuccess: onDone });

  if (activate.data) return <RecoveryCodes codes={activate.data} onDone={onDone} />;

  return (
    <Panel title="Telefonunu tanıt">
      <p>
        Girişte paroladan sonra telefonundaki kodu da soracağız. Google Authenticator ya da benzeri
        bir uygulamayla kare kodu okut.
      </p>
      {setup.error && <ErrorText>{setup.error.message}</ErrorText>}
      {setup.data && (
        <>
          <QRCodeSVG value={setup.data.totp_url} size={184} title="Kare kod" />
          <p className="text-ink-2">
            Okutamıyorsan uygulamaya bu anahtarı yaz:{" "}
            <code className="break-all text-ink">{setup.data.secret}</code>
          </p>
          <form
            className="grid gap-4"
            onSubmit={(event) => {
              event.preventDefault();
              activate.mutate(value(event, "code"));
            }}
          >
            <Field
              label="Uygulamada görünen 6 haneli kod"
              inputMode="numeric"
              maxLength={6}
              {...codeInput}
            />
            {activate.error && <ErrorText>{activate.error.message}</ErrorText>}
            <Button disabled={activate.isPending}>Telefonu tanıt</Button>
          </form>
        </>
      )}
      <div>
        <LinkButton onClick={() => leave.mutate()}>Çıkış yap</LinkButton>
      </div>
    </Panel>
  );
}

function RecoveryCodes({ codes, onDone }: { codes: string[] } & Done) {
  return (
    <Panel title="Kurtarma kodlarını sakla">
      <p>
        Telefonunu kaybedersen bunlarla girersin. Her kod bir kez çalışır ve bu liste bir daha
        gösterilmez. Parola kasana kaydet.
      </p>
      <ul className="grid grid-cols-2 gap-x-6 gap-y-1 rounded bg-sunk p-4 font-mono">
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <Button onClick={onDone}>Kaydettim, devam et</Button>
    </Panel>
  );
}
