"use client";

import Link from "next/link";
import { useDashboardUser } from "@/components/auth/protected-route";
import { panel } from "@/components/settings/styles";

export default function DashboardPage() {
  const user = useDashboardUser();
  return (
    <>
      <h1 className="text-3xl font-semibold">Clinic dashboard</h1>
      <section className={panel}>
        <h2 className="text-xl font-semibold">Welcome, {user.display_name}</h2>
        <p className="mt-2 text-slate-600">You are signed in as {user.role === "owner" ? "the clinic owner" : "a staff member"}.</p>
        <div className="mt-5 flex flex-wrap gap-5 text-sm font-semibold text-teal-800">
          <Link href="/dashboard/settings/clinic">Clinic profile and hours</Link>
          <Link href="/dashboard/settings/services">Clinic services</Link>
        </div>
      </section>
    </>
  );
}
