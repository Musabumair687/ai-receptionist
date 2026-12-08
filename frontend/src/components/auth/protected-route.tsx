"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { logout, restoreSession } from "@/lib/auth";
import type { User } from "@/types/auth";
import { messageFor, secondary } from "@/components/settings/styles";

const UserContext = createContext<User | null>(null);

export function useDashboardUser(): User {
  const user = useContext(UserContext);
  if (!user) throw new Error("Dashboard user is unavailable");
  return user;
}

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ignored = false;
    function sessionEnded() {
      setUser(null);
      router.replace("/login");
    }
    window.addEventListener("receptionist-session-ended", sessionEnded);
    restoreSession().then((current) => {
      if (ignored) return;
      if (current) setUser(current.user);
      else router.replace("/login");
    }, (failure) => {
      if (!ignored) setError(messageFor(failure));
    });
    return () => {
      ignored = true;
      window.removeEventListener("receptionist-session-ended", sessionEnded);
    };
  }, [router]);

  async function signOut() {
    setBusy(true);
    setError("");
    try {
      await logout();
      setUser(null);
      router.replace("/login");
    } catch (failure) {
      setError(messageFor(failure));
      setBusy(false);
    }
  }

  if (!user) {
    return <main className="mx-auto max-w-lg p-8" role={error ? "alert" : "status"}>{error || "Checking your session…"}</main>;
  }

  const navigation = [
    ["/dashboard", "Overview"],
    ["/dashboard/settings/clinic", "Clinic"],
    ["/dashboard/settings/services", "Services"],
    ...(user.role === "owner" ? [["/dashboard/settings/ai", "AI settings"], ["/dashboard/settings/staff", "Staff"]] : []),
  ];

  return (
    <UserContext.Provider value={user}>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <Link href="/dashboard" className="text-lg font-semibold">AI Receptionist</Link>
          <nav aria-label="Dashboard" className="flex flex-wrap gap-4 text-sm font-medium text-teal-800">
            {navigation.map(([href, label]) => <Link key={href} href={href} className="hover:underline">{label}</Link>)}
          </nav>
          <div className="flex items-center gap-3">
            <span className="text-sm text-slate-700">{user.display_name}</span>
            <button className={secondary} disabled={busy} onClick={signOut}>Sign out</button>
          </div>
        </div>
      </header>
      <main className="mx-auto grid max-w-6xl gap-5 px-6 py-8">
        {error && <p role="alert" className="text-red-700">{error}</p>}
        {children}
      </main>
    </UserContext.Provider>
  );
}
