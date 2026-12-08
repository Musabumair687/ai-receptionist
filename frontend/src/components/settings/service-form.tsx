"use client";

import { useState, type FormEvent } from "react";
import { authenticatedApi } from "@/lib/auth";
import type { ClinicService } from "@/types/service";
import { input, messageFor, panel, primary, secondary } from "./styles";

function decimalPrice(value: number | null | undefined, digits: number): string {
  if (value == null) return "";
  const padded = String(value).padStart(digits + 1, "0");
  return digits ? `${padded.slice(0, -digits)}.${padded.slice(-digits)}` : padded;
}

function minorUnits(value: string, digits: number): number | null {
  if (!value) return null;
  const [whole, fraction = ""] = value.split(".");
  if (!/^\d+(?:\.\d+)?$/.test(value) || fraction.length > digits) {
    throw new Error(`Enter a nonnegative price with up to ${digits} decimal places.`);
  }
  const result = Number(whole + fraction.padEnd(digits, "0"));
  if (!Number.isSafeInteger(result)) throw new Error("The price is too large.");
  return result;
}

export function ServiceForm({
  service, currency, onSaved, onCancel,
}: {
  service?: ClinicService;
  currency: string;
  onSaved: (service: ClinicService) => void;
  onCancel: () => void;
}) {
  const digits = new Intl.NumberFormat(undefined, { style: "currency", currency })
    .resolvedOptions().maximumFractionDigits ?? 2;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const saved = await authenticatedApi<ClinicService>(service ? `/services/${service.id}` : "/services", {
        method: service ? "PATCH" : "POST",
        body: JSON.stringify({
          name: form.get("name"),
          description: form.get("description") || null,
          duration_minutes: Number(form.get("duration")),
          price_minor_units: minorUnits(String(form.get("price")).trim(), digits),
        }),
      });
      onSaved(saved);
    } catch (failure) {
      setError(messageFor(failure));
      setBusy(false);
    }
  }

  return (
    <form className={`${panel} grid gap-4`} onSubmit={submit}>
      <h2 className="text-xl font-semibold">{service ? "Edit service" : "New service"}</h2>
      <label className="grid gap-1.5">Service name<input className={input} name="name" defaultValue={service?.name} required maxLength={150} /></label>
      <label className="grid gap-1.5">Description<textarea className={input} name="description" defaultValue={service?.description ?? ""} maxLength={2000} /></label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="grid gap-1.5">Duration (minutes)<input className={input} name="duration" type="number" min={1} max={1440} defaultValue={service?.duration_minutes} required /></label>
        <label className="grid gap-1.5">Price ({currency})<input className={input} name="price" inputMode="decimal" defaultValue={decimalPrice(service?.price_minor_units, digits)} /></label>
      </div>
      <div className="flex gap-3">
        <button className={primary} disabled={busy}>Save service</button>
        <button className={secondary} type="button" onClick={onCancel} disabled={busy}>Cancel</button>
      </div>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    </form>
  );
}

export function displayPrice(value: number | null, currency: string): string {
  if (value === null) return "Unpriced";
  const format = new Intl.NumberFormat(undefined, { style: "currency", currency });
  return format.format(value / 10 ** (format.resolvedOptions().maximumFractionDigits ?? 2));
}
