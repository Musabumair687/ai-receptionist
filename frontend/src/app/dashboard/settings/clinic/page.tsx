"use client";

import { useDashboardUser } from "@/components/auth/protected-route";
import { BusinessHoursForm } from "@/components/settings/business-hours-form";
import { ClinicForm } from "@/components/settings/clinic-form";
import { useResource } from "@/components/settings/use-resource";
import type { BusinessHours, Clinic } from "@/types/clinic";

export default function ClinicPage() {
  const editable = useDashboardUser().role === "owner";
  const clinic = useResource<Clinic>("/clinics/me");
  const hours = useResource<BusinessHours>("/clinics/me/business-hours");
  return (
    <>
      <h1 className="text-3xl font-semibold">Clinic settings</h1>
      {(clinic.error || hours.error) && <p role="alert" className="text-red-700">{clinic.error || hours.error}</p>}
      {clinic.data && <ClinicForm clinic={clinic.data} editable={editable} />}
      {hours.data && <BusinessHoursForm initial={hours.data} editable={editable} />}
      {!clinic.data && !hours.data && !clinic.error && !hours.error && <p role="status">Loading settings…</p>}
    </>
  );
}
