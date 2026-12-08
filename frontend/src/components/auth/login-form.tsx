"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/lib/auth";
import { input, primary, messageFor } from "@/components/settings/styles";

export function LoginForm() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await login(String(form.get("email")), String(form.get("password")));
      router.replace("/dashboard");
    } catch (failure) {
      setError(messageFor(failure));
      setBusy(false);
    }
  }

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <label className="grid gap-1.5">Email<input className={input} name="email" type="email" autoComplete="username" required /></label>
      <label className="grid gap-1.5">Password<input className={input} name="password" type="password" autoComplete="current-password" required maxLength={128} /></label>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <button className={primary} disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
    </form>
  );
}
