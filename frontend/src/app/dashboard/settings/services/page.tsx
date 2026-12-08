"use client";

import { useState } from "react";
import { useDashboardUser } from "@/components/auth/protected-route";
import { displayPrice, ServiceForm } from "@/components/settings/service-form";
import { messageFor, panel, primary, secondary } from "@/components/settings/styles";
import { useResource } from "@/components/settings/use-resource";
import { authenticatedApi } from "@/lib/auth";
import type { Clinic } from "@/types/clinic";
import type { ClinicService } from "@/types/service";

export default function ServicesPage() {
  const owner = useDashboardUser().role === "owner";
  const services = useResource<ClinicService[]>(owner ? "/services?include_inactive=true" : "/services");
  const clinic = useResource<Clinic>("/clinics/me");
  const [editing, setEditing] = useState<ClinicService | "new" | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function saveRecord(record: ClinicService) {
    services.setData((existing) => [
      ...(existing ?? []).filter((item) => item.id !== record.id), record,
    ].sort((a, b) => a.name.localeCompare(b.name)));
    setEditing(null);
  }

  async function toggle(record: ClinicService) {
    setBusy(true);
    setError("");
    try {
      saveRecord(await authenticatedApi<ClinicService>(`/services/${record.id}`, {
        method: "PATCH", body: JSON.stringify({ active: Boolean(record.archived_at) }),
      }));
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-semibold">Services</h1>
        {owner && clinic.data && services.data && <button className={primary} onClick={() => setEditing("new")}>Add service</button>}
      </div>
      {(error || clinic.error || services.error) && <p role="alert" className="text-red-700">{error || clinic.error || services.error}</p>}
      {editing && clinic.data && <ServiceForm key={editing === "new" ? "new" : editing.id} service={editing === "new" ? undefined : editing} currency={clinic.data.currency} onSaved={saveRecord} onCancel={() => setEditing(null)} />}
      {services.data && clinic.data ? (
        <section className={panel} aria-label="Clinic services">
          {!services.data.length && <p className="text-slate-600">No services to display.</p>}
          <ul className="divide-y divide-slate-200">
            {services.data.map((service) => (
              <li key={service.id} className="flex flex-wrap items-center justify-between gap-4 py-3">
                <div>
                  <p className="font-semibold">{service.name}</p>
                  {service.description && <p className="text-sm text-slate-600">{service.description}</p>}
                  <p className="text-sm text-slate-600">{service.duration_minutes} min · {displayPrice(service.price_minor_units, clinic.data!.currency)}{service.archived_at && " · Inactive"}</p>
                </div>
                {owner && <div className="flex gap-2">
                  <button className={secondary} onClick={() => setEditing(service)}>Edit</button>
                  <button className={secondary} disabled={busy} onClick={() => toggle(service)}>{service.archived_at ? "Activate" : "Deactivate"}</button>
                </div>}
              </li>
            ))}
          </ul>
        </section>
      ) : !clinic.error && !services.error && <p role="status">Loading services…</p>}
    </>
  );
}
