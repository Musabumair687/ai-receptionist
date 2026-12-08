"use client";

import { useState, type FormEvent } from "react";
import { useDashboardUser } from "@/components/auth/protected-route";
import { input, messageFor, panel, primary, secondary } from "@/components/settings/styles";
import { useResource } from "@/components/settings/use-resource";
import { authenticatedApi } from "@/lib/auth";
import type { StaffActivation, User } from "@/types/auth";

export default function StaffPage() {
  const owner = useDashboardUser().role === "owner";
  const staff = useResource<User[]>(owner ? "/users" : null);
  const [activation, setActivation] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(operation: () => Promise<User>) {
    setBusy(true);
    setError("");
    setActivation("");
    try {
      const user = await operation();
      staff.setData((before) => [
        ...(before ?? []).filter((item) => item.id !== user.id), user,
      ].sort((a, b) => a.display_name.localeCompare(b.display_name)));
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setBusy(false);
    }
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const element = event.currentTarget;
    const form = new FormData(element);
    void run(async () => {
      const result = await authenticatedApi<StaffActivation>("/users", {
        method: "POST", body: JSON.stringify(Object.fromEntries(form)),
      });
      setActivation(result.activation_url);
      element.reset();
      return result.user;
    });
  }

  function update(event: FormEvent<HTMLFormElement>, id: string) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void run(() => authenticatedApi<User>(`/users/${id}`, {
      method: "PATCH", body: JSON.stringify({ display_name: fields.get("display_name") }),
    }));
  }

  if (!owner) return <><h1 className="text-3xl font-semibold">Staff</h1><p role="alert">Owner permission required.</p></>;

  return (
    <>
      <h1 className="text-3xl font-semibold">Staff</h1>
      <form className={`${panel} grid gap-4`} onSubmit={create}>
        <h2 className="text-xl font-semibold">Add staff member</h2>
        <label className="grid gap-1.5">Display name<input className={input} name="display_name" required maxLength={120} /></label>
        <label className="grid gap-1.5">Email<input className={input} name="email" type="email" required /></label>
        <button className={`${primary} justify-self-start`} disabled={busy}>Create activation link</button>
      </form>
      {(error || staff.error) && <p role="alert" className="text-red-700">{error || staff.error}</p>}
      {activation && (
        <section className={panel}>
          <label className="grid gap-1.5">One-time activation link
            <input className={input} value={activation} readOnly onFocus={(event) => event.target.select()} />
          </label>
          <p className="mt-2 text-sm text-slate-600">Share it privately with the staff member. It expires after 24 hours.</p>
        </section>
      )}
      <section className={panel} aria-label="Staff accounts">
        {!staff.data && !staff.error && <p role="status">Loading staff…</p>}
        {staff.data?.length === 0 && <p className="text-slate-600">No staff accounts yet.</p>}
        <ul className="divide-y divide-slate-200">
          {staff.data?.map((user) => (
            <li key={user.id} className="grid gap-3 py-3">
              <p className="text-sm text-slate-700">{user.email}{user.archived_at && " · Archived"}</p>
              <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => update(event, user.id)}>
                <label className="grid gap-1 text-sm">Name for {user.email}<input className={input} name="display_name" defaultValue={user.display_name} maxLength={120} required /></label>
                <button className={secondary} disabled={busy}>Save name</button>
              </form>
              <div className="flex flex-wrap gap-2">
                <button className={secondary} disabled={busy} onClick={() => run(() => authenticatedApi<User>(`/users/${user.id}`, {
                  method: "PATCH", body: JSON.stringify({ active: Boolean(user.archived_at) }),
                }))}>{user.archived_at ? "Restore" : "Archive"}</button>
                {!user.archived_at && <button className={secondary} disabled={busy} onClick={() => {
                  if (!window.confirm("Issue a new activation link and revoke this staff member's current access?")) return;
                  void run(async () => {
                    const result = await authenticatedApi<StaffActivation>(`/users/${user.id}/activation`, { method: "POST" });
                    setActivation(result.activation_url);
                    return result.user;
                  });
                }}>Reissue activation link</button>}
              </div>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
