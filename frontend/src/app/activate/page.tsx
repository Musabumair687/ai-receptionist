"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { activate } from "@/lib/auth";
import { input, messageFor, panel, primary } from "@/components/settings/styles";

export default function ActivatePage() {
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  useEffect(() => {
    const value = new URLSearchParams(window.location.hash.slice(1)).get("token");
    if (value) {
      setToken(value);
      window.history.replaceState(null, "", window.location.pathname);
    }
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await activate(token, String(new FormData(event.currentTarget).get("password")));
      router.replace("/login");
    } catch (failure) {
      setError(messageFor(failure));
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto grid min-h-dvh w-full max-w-md content-center p-6">
      <section className={panel}>
        <h1 className="mb-5 text-2xl font-semibold">Activate your staff account</h1>
        <form className="grid gap-4" onSubmit={submit}>
          <label className="grid gap-1.5">Activation token<input className={input} value={token} onChange={(event) => setToken(event.target.value)} minLength={43} maxLength={43} autoComplete="off" required /></label>
          <label className="grid gap-1.5">Choose a password<input className={input} name="password" type="password" autoComplete="new-password" minLength={15} maxLength={128} required /></label>
          {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          <button className={primary} disabled={busy}>Activate account</button>
        </form>
        <Link className="mt-4 inline-block text-sm text-teal-800" href="/login">Back to sign in</Link>
      </section>
    </main>
  );
}
