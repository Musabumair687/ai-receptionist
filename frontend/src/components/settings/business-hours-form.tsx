"use client";

import { useState, type FormEvent } from "react";
import { authenticatedApi } from "@/lib/auth";
import { weekdays, type BusinessHours, type Period } from "@/types/clinic";
import { input, messageFor, panel, primary, secondary } from "./styles";

export function BusinessHoursForm({ initial, editable }: { initial: BusinessHours; editable: boolean }) {
  const [hours, setHours] = useState(initial);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function change(day: keyof BusinessHours, index: number, field: keyof Period, value: string) {
    setHours((before) => ({ ...before, [day]: before[day].map((period, row) =>
      row === index ? { ...period, [field]: value } : period) }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const saved = await authenticatedApi<BusinessHours>("/clinics/me/business-hours", {
        method: "PUT", body: JSON.stringify(hours),
      });
      setHours(saved);
      setMessage("Business hours saved.");
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={panel}>
      <h2 className="text-xl font-semibold">Business hours</h2>
      <p className="mt-1 text-sm text-slate-600">Use local 24-hour time. Use 24:00 to close at midnight.</p>
      <form className="mt-4 grid gap-4" onSubmit={submit}>
        {weekdays.map((day) => (
          <fieldset key={day} className="grid gap-2 border-b border-slate-200 pb-3">
            <legend className="font-medium capitalize">{day}</legend>
            {!hours[day].length && <p className="text-sm text-slate-600">Closed</p>}
            {hours[day].map((period, index) => (
              <div key={index} className="flex flex-wrap items-end gap-2">
                {(["opens_at", "closes_at"] as const).map((field) => (
                  <label key={field} className="w-28 text-sm">{field === "opens_at" ? "Opens" : "Closes"}
                    <input className={input} value={period[field]} onChange={(event) => change(day, index, field, event.target.value)} placeholder="HH:MM" readOnly={!editable} required />
                  </label>
                ))}
                {editable && <button className={secondary} type="button" onClick={() => setHours((before) => ({ ...before, [day]: before[day].filter((_, row) => row !== index) }))}>Remove</button>}
              </div>
            ))}
            {editable && <button className={`${secondary} justify-self-start`} type="button" disabled={hours[day].length >= 12} onClick={() => setHours((before) => ({
              ...before, [day]: [...before[day], { opens_at: "09:00", closes_at: "17:00" }],
            }))}>Add period</button>}
          </fieldset>
        ))}
        {editable && <button className={`${primary} justify-self-start`} disabled={busy}>Save hours</button>}
        {message && <p role="status" className="text-sm text-teal-800">{message}</p>}
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      </form>
    </section>
  );
}
