"use client";

import { useState, type FormEvent } from "react";
import { authenticatedApi } from "@/lib/auth";
import type { Clinic } from "@/types/clinic";
import { input, messageFor, panel, primary } from "./styles";

const fields = [
  { name: "name", label: "Clinic name", type: "text", required: true },
  { name: "email", label: "Email", type: "email" },
  { name: "phone_e164", label: "Phone (international format)", type: "tel" },
  { name: "address", label: "Address", type: "text" },
  { name: "timezone", label: "Timezone (IANA)", type: "text", required: true },
  { name: "currency", label: "Currency (ISO code)", type: "text", required: true },
] as const;

export function ClinicForm({ clinic, editable }: { clinic: Clinic; editable: boolean }) {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const update = Object.fromEntries(fields.map(({ name }) => [
      name, String(form.get(name) ?? "").trim() || null,
    ]));
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await authenticatedApi<Clinic>("/clinics/me", { method: "PATCH", body: JSON.stringify(update) });
      setMessage("Clinic profile saved.");
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={panel}>
      <h2 className="mb-4 text-xl font-semibold">Profile</h2>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        {fields.map((field) => (
          <label key={field.name} className="grid gap-1.5 text-sm font-medium">
            {field.label}
            <input className={input} name={field.name} type={field.type} defaultValue={clinic[field.name] ?? ""} required={"required" in field} readOnly={!editable} />
          </label>
        ))}
        {editable && <div className="sm:col-span-2"><button className={primary} disabled={busy}>Save profile</button></div>}
        {message && <p className="text-sm text-teal-800" role="status">{message}</p>}
        {error && <p className="text-sm text-red-700" role="alert">{error}</p>}
      </form>
    </section>
  );
}
