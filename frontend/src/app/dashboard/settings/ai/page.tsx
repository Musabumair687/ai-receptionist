"use client";

import { useState, type FormEvent } from "react";
import { useDashboardUser } from "@/components/auth/protected-route";
import { input, messageFor, panel, primary } from "@/components/settings/styles";
import { useResource } from "@/components/settings/use-resource";
import { authenticatedApi } from "@/lib/auth";
import type { AISettings } from "@/types/clinic";

export default function AIPage() {
  const owner = useDashboardUser().role === "owner";
  const { data, error } = useResource<AISettings>(owner ? "/clinics/me/ai-settings" : null);
  const [message, setMessage] = useState("");
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setMessage("");
    setFailure("");
    try {
      await authenticatedApi("/clinics/me/ai-settings", { method: "PUT", body: JSON.stringify({
        enabled: form.has("enabled"),
        welcome_message: form.get("welcome_message"),
        response_language: form.get("response_language"),
        handoff_preference: form.get("handoff_preference"),
      }) });
      setMessage("AI settings saved.");
    } catch (requestError) {
      setFailure(messageFor(requestError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1 className="text-3xl font-semibold">AI settings</h1>
      {!owner && <p role="alert">Owner permission required.</p>}
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {owner && !error && !data && <p role="status">Loading AI settings…</p>}
      {data && (
        <form className={`${panel} grid gap-4`} onSubmit={submit}>
          <label className="flex items-center gap-2 font-medium"><input type="checkbox" name="enabled" defaultChecked={data.enabled} /> Enable AI receptionist</label>
          <p className="text-sm text-slate-600">Saved for when the AI receptionist is available.</p>
          <label className="grid gap-1.5">Welcome message<textarea className={input} name="welcome_message" defaultValue={data.welcome_message} maxLength={500} required /></label>
          <label className="grid gap-1.5">Response language (e.g. en or en-GB)<input className={input} name="response_language" defaultValue={data.response_language} required /></label>
          <label className="grid gap-1.5">Human handoff
            <select className={input} name="handoff_preference" defaultValue={data.handoff_preference}>
              <option value="on_request">On request</option><option value="when_needed">When needed</option>
            </select>
          </label>
          <button className={`${primary} justify-self-start`} disabled={busy}>Save AI settings</button>
          {message && <p role="status" className="text-sm text-teal-800">{message}</p>}
          {failure && <p role="alert" className="text-sm text-red-700">{failure}</p>}
        </form>
      )}
    </>
  );
}
