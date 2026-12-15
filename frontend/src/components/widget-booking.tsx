"use client";

import { useEffect, useId, useState, type FormEvent } from "react";
import { requestApi, widgetPost } from "@/lib/api";

type Service = { id: string; name: string };
type Slot = { starts_at: string; practitioner_name: string; token: string };
type Appointment = { id: string; service_id: string; starts_at: string; status: string };

export function WidgetBooking() {
  const fieldId = useId();
  const [services, setServices] = useState<Service[]>([]);
  const [timezone, setTimezone] = useState("UTC");
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [service, setService] = useState("");
  const [day, setDay] = useState("");
  const [slots, setSlots] = useState<Slot[]>([]);
  const [slot, setSlot] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [move, setMove] = useState<string>();
  const [cancel, setCancel] = useState<string>();
  const [requestId, setRequestId] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const init = { signal: controller.signal };
    Promise.all([
      requestApi<{ timezone: string; services: Service[] }>("/widget/booking/services", init),
      requestApi<Appointment[]>("/widget/booking/appointments", init),
    ]).then(([catalog, booked]) => {
      setServices(catalog.services);
      setTimezone(catalog.timezone);
      setAppointments(booked);
    }).catch(() => {
      if (!controller.signal.aborted) setError("Appointments could not be loaded.");
    });
    return () => controller.abort();
  }, []);

  function clearSlots() {
    setSlots([]);
    setSlot("");
    setNotice("");
    setError("");
  }

  async function action(task: () => Promise<void>) {
    setBusy(true);
    setNotice("");
    setError("");
    try { await task(); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Please try again."); }
    finally { setBusy(false); }
  }

  async function findSlots(event: FormEvent) {
    event.preventDefault();
    clearSlots();
    await action(async () => {
      const query = new URLSearchParams({ service_id: service, day });
      const results = await requestApi<Slot[]>(`/widget/booking/slots?${query}`, { signal: AbortSignal.timeout(15_000) });
      setSlots(results);
      if (!results.length) setNotice("No slots are available on that date.");
    });
  }

  function displayTime(timestamp: string) {
    return new Date(timestamp).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: timezone });
  }

  async function confirm(event: FormEvent) {
    event.preventDefault();
    await action(async () => {
      const selected = { request_id: requestId, token: slot };
      const result = move
        ? await widgetPost<Appointment>(`/booking/appointments/${move}/reschedule`, selected)
        : await widgetPost<Appointment>("/booking/appointments", { ...selected, display_name: name, email });
      setAppointments((previous) => [result, ...previous.filter((row) => row.id !== result.id)]);
      setMove(undefined);
      clearSlots();
      setNotice(`Appointment confirmed for ${displayTime(result.starts_at)} (${timezone}).`);
    });
  }

  async function cancelBooking(id: string) {
    await action(async () => {
      const result = await widgetPost<Appointment>(`/booking/appointments/${id}/cancel`);
      setAppointments((previous) => previous.map((row) => row.id === id ? result : row));
      setCancel(undefined);
      setNotice("Appointment cancelled.");
    });
  }

  const field = "w-full rounded-lg border border-slate-300 px-2 py-2";
  const button = "rounded-lg bg-slate-900 px-3 py-2 font-medium text-white disabled:opacity-50";
  return (
    <div className="flex flex-1 flex-col gap-3 overflow-y-auto p-4 text-sm">
      <p className="text-slate-600">Choose a treatment and date. Times use the clinic timezone ({timezone}).</p>
      {appointments.map((row) => (
        <article key={row.id} className="rounded-lg border border-slate-200 p-2">
          <p className="font-medium">{services.find((entry) => entry.id === row.service_id)?.name ?? "Appointment"}</p>
          <p>{displayTime(row.starts_at)} · {row.status}</p>
          {row.status === "scheduled" && (
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <button type="button" disabled={busy} className="underline" onClick={() => {
                clearSlots();
                setMove(row.id);
                setService(row.service_id);
              }}>Reschedule</button>
              {cancel === row.id
                ? <button type="button" disabled={busy} className="font-medium text-red-800 underline" onClick={() => cancelBooking(row.id)}>Confirm cancellation</button>
                : <button type="button" disabled={busy} className="underline" onClick={() => setCancel(row.id)}>Cancel appointment</button>}
            </div>
          )}
        </article>
      ))}
      <form onSubmit={findSlots} className="grid gap-2">
        {move && <button type="button" className="justify-self-start underline" disabled={busy} onClick={() => { setMove(undefined); clearSlots(); }}>Choose a new booking instead</button>}
        <label htmlFor={`${fieldId}-service`}>Treatment</label>
        <select id={`${fieldId}-service`} className={field} required value={service} disabled={busy || !!move}
          onChange={(event) => { setService(event.target.value); clearSlots(); }}>
          <option value="">Choose a treatment</option>
          {services.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
        </select>
        <label>Clinic date<input type="date" className={field} required value={day} disabled={busy}
          onChange={(event) => { setDay(event.target.value); clearSlots(); }} /></label>
        <button className={button} disabled={busy || !service}>Find times</button>
      </form>
      {!!slots.length && <form onSubmit={confirm} className="grid gap-2">
        <label htmlFor={`${fieldId}-slot`}>Available time</label>
        <select id={`${fieldId}-slot`} className={field} required disabled={busy} value={slot} onChange={(event) => {
          setSlot(event.target.value);
          setRequestId(crypto.randomUUID());
        }}>
          <option value="">Choose a time and practitioner</option>
          {slots.map((entry) => <option key={entry.token} value={entry.token}>{displayTime(entry.starts_at)} · {entry.practitioner_name}</option>)}
        </select>
        {!move && <>
          <label>Name<input className={field} required maxLength={150} value={name} disabled={busy} onChange={(event) => setName(event.target.value)} /></label>
          <label>Email<input className={field} type="email" required value={email} disabled={busy} onChange={(event) => setEmail(event.target.value)} /></label>
        </>}
        <button className={button} disabled={busy || !slot}>{move ? "Confirm new time" : "Confirm booking"}</button>
      </form>}
      {busy && <p role="status">Checking appointments…</p>}
      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert" className="text-red-800">{error}</p>}
    </div>
  );
}
