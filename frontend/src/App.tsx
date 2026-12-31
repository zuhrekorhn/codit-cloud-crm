import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { Navigate, NavLink, Route, Routes } from "react-router";

import { getSession, logout } from "./api";
import type { UserOut } from "./api-types";
import { CustomerPage } from "./Customer";
import { Customers } from "./Customers";
import { Login, MfaSetup } from "./Login";
import { Team } from "./Team";
import { Action, ErrorText } from "./ui";
import { VCenter } from "./VCenter";

export function App() {
  // Pencereye dönünce yenilenmez, yoksa kurtarma kodları okunmadan ekrandan kaybolur.
  const session = useQuery({
    queryKey: ["session"],
    queryFn: getSession,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  const queryClient = useQueryClient();
  const refresh = () => void session.refetch();
  const user = session.data?.user;
  const state = session.data?.state;

  useEffect(() => {
    // Aynı tarayıcıda sonra giren kişi, öncekinin gördüğü müşterileri görmesin.
    if (state === "anonymous") {
      queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== "session" });
    }
  }, [state, queryClient]);

  return (
    <>
      <TopBar user={user ?? null} onLogout={refresh} />
      {session.isPending && <p className="p-6 text-ink-2">Yükleniyor</p>}
      {session.isError && (
        <main className="grid justify-items-start gap-3 p-6">
          <ErrorText>{session.error.message}</ErrorText>
          <Action onClick={refresh}>Yeniden dene</Action>
        </main>
      )}
      {state === "anonymous" && <Login onDone={refresh} />}
      {state === "mfa_setup" && <MfaSetup onDone={refresh} />}
      {user && <Pages admin={user.role === "admin"} />}
    </>
  );
}

/** admin yalnızca düğmeleri gösterir ya da gizler. Asıl yetki kontrolü sunucuda. */
function Pages({ admin }: { admin: boolean }) {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/musteriler" replace />} />
      <Route path="/musteriler" element={<Customers admin={admin} />} />
      <Route path="/musteriler/:id" element={<CustomerPage admin={admin} />} />
      {admin && <Route path="/vcenter" element={<VCenter />} />}
      {admin && <Route path="/ekip" element={<Team />} />}
      <Route
        path="*"
        element={
          <main className="px-3 py-9 text-center text-ink-2">
            Kayıt bulunamadı ya da görme yetkin yok.
          </main>
        }
      />
    </Routes>
  );
}

function TopBar({ user, onLogout }: { user: UserOut | null; onLogout: () => void }) {
  const leave = useMutation({ mutationFn: logout, onSuccess: onLogout });
  return (
    <header className="sticky top-0 z-10 flex flex-wrap items-center gap-x-6 bg-bar px-6 text-white max-sm:px-4 [&_:focus-visible]:outline-white">
      <span className="flex h-[54px] items-center text-lg font-semibold">Codit Cloud CRM</span>
      {user && (
        <>
          <nav aria-label="Ana menü" className="mr-auto flex max-md:order-last max-md:w-full">
            <MenuLink to="/musteriler">Müşteriler</MenuLink>
            {user.role === "admin" && <MenuLink to="/vcenter">vCenter</MenuLink>}
            {user.role === "admin" && <MenuLink to="/ekip">Ekip</MenuLink>}
          </nav>
          <span className="max-md:ml-auto max-sm:hidden">{user.full_name}</span>
          <button
            type="button"
            className="hover:underline max-sm:ml-auto"
            onClick={() => leave.mutate()}
          >
            Çıkış yap
          </button>
        </>
      )}
    </header>
  );
}

function MenuLink({ to, children }: { to: string; children: string }) {
  return (
    <NavLink
      to={to}
      className="flex h-[54px] items-center border-y-3 border-transparent px-3 text-[#c9cbd0] hover:text-white aria-[current=page]:border-b-blue-bright aria-[current=page]:font-medium aria-[current=page]:text-white max-md:h-[42px] max-md:first:pl-0"
    >
      {children}
    </NavLink>
  );
}
