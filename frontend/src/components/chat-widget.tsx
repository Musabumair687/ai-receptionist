"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { MessageCircle } from "lucide-react";
import { WidgetBooking } from "@/components/widget-booking";
import { ApiError, getWidgetBranding, widgetPost, type WidgetBranding, type WidgetMessage } from "@/lib/api";

type PendingTurn = { request_id: string; message: string };

export function ChatWidget() {
  const [branding, setBranding] = useState<WidgetBranding>();
  const [open, setOpen] = useState(false);
  const [booking, setBooking] = useState(false);
  const [ready, setReady] = useState(false);
  const [messages, setMessages] = useState<WidgetMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<PendingTurn>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const log = useRef<HTMLDivElement>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    getWidgetBranding(controller.signal).then(setBranding).catch(() => {});
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [open, messages, pending, busy]);

  useEffect(() => {
    if (open && ready && !busy) input.current?.focus();
  }, [open, ready, busy]);

  async function connect() {
    setBusy(true);
    setError("");
    try {
      const nextBranding = branding ?? await getWidgetBranding(AbortSignal.timeout(5_000));
      setBranding(nextBranding);
      setMessages(await widgetPost<WidgetMessage[]>("/session"));
      setReady(true);
    } catch {
      setError("Chat is unavailable right now. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  function show() {
    setOpen(true);
    requestAnimationFrame(() => heading.current?.focus());
    if (!ready && !busy) void connect();
  }

  function hide() {
    setOpen(false);
    requestAnimationFrame(() => launcher.current?.focus());
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    if (busy || !ready) return;
    const message = draft.trim();
    const turn = pending ?? (message ? { request_id: crypto.randomUUID(), message } : undefined);
    if (!turn) return;
    setPending(turn);
    setBusy(true);
    setError("");
    try {
      setMessages(await widgetPost<WidgetMessage[]>("/messages", turn));
      setDraft("");
      setPending(undefined);
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        setReady(false);
        setMessages([]);
        setPending(undefined);
        setError("Your chat expired. Start a new chat to send your message.");
      } else if (failure instanceof ApiError && failure.status === 429) {
        setError("Please wait a moment before retrying.");
      } else {
        setError("A reply didn’t come through. You can retry this message.");
      }
    } finally {
      setBusy(false);
    }
  }

  async function end() {
    setBusy(true);
    setError("");
    try {
      await widgetPost<void>("/session/end");
      setReady(false);
      setMessages([]);
      setDraft("");
      setPending(undefined);
    } catch {
      setError("The chat couldn’t be ended. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  const color = branding?.color ?? "#0f766e";
  const rgb = [1, 3, 5].map((start) => parseInt(color.slice(start, start + 2), 16) / 255);
  const luminance = rgb.reduce((sum, value, index) => sum + (value <= 0.04045
    ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4) * [0.2126, 0.7152, 0.0722][index], 0);
  const accent = { backgroundColor: color, color: luminance > 0.179 ? "#000" : "#fff" };

  return (
    <aside className={`fixed bottom-4 z-50 sm:bottom-6 ${branding?.position === "left" ? "left-4 sm:left-6" : "right-4 sm:right-6"}`}>
      {open ? (
        <section aria-labelledby="widget-title" role="dialog"
          onKeyDown={(event) => { if (event.key === "Escape") hide(); }}
          className="flex h-[min(36rem,calc(100dvh-2rem))] w-[min(25rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white text-slate-900 shadow-xl">
          <header style={accent} className="flex items-center gap-3 px-4 py-3">
            {branding?.logo_path && (
              // Clinic installations may swap this small, same-origin asset.
              // eslint-disable-next-line @next/next/no-img-element
              <img alt="" src={branding.logo_path} width={32} height={32} className="size-8 rounded-full object-contain" />
            )}
            <div className="min-w-0 flex-1">
              <h2 id="widget-title" tabIndex={-1} ref={heading} className="truncate font-semibold">{branding?.assistant_name ?? "Clinic chat"}</h2>
              {branding && <p className="truncate text-sm">{branding.clinic_name}</p>}
            </div>
            <button type="button" onClick={hide} aria-label="Minimize chat" className="size-10 rounded-lg text-xl">−</button>
          </header>
          {ready && <button type="button" onClick={() => setBooking(!booking)}
            className="self-end px-4 py-2 text-sm font-medium underline">{booking ? "Back to chat" : "Appointments"}</button>}
          {booking && ready ? <WidgetBooking /> : <>
          <div ref={log} role="log" aria-label="Chat messages" className="flex flex-1 flex-col gap-3 overflow-y-auto p-4 text-sm">
            <p className="max-w-[90%] self-start rounded-2xl bg-slate-100 px-3 py-2">{branding?.welcome ?? "Hi! How can I help?"}</p>
            {messages.map((message) => (
              <p key={message.id} style={message.author_kind === "contact" ? accent : undefined}
                className={`max-w-[90%] whitespace-pre-wrap break-words rounded-2xl px-3 py-2 ${message.author_kind === "contact" ? "self-end" : "self-start bg-slate-100"}`}>
                <span className="sr-only">{message.author_kind === "contact" ? "You: " : "Receptionist: "}</span>{message.content}
              </p>
            ))}
            {pending && <p style={accent} className="max-w-[90%] self-end whitespace-pre-wrap break-words rounded-2xl px-3 py-2">{pending.message}</p>}
            {busy && <p role="status" className="text-slate-600">{pending ? "Receptionist is replying…" : "Connecting…"}</p>}
          </div>
          {error && <p role="alert" className="px-4 pb-2 text-sm text-red-800">{error}</p>}
          <form onSubmit={send} className="flex items-end gap-2 border-t border-slate-200 p-3">
            {ready ? <>
              <label className="sr-only" htmlFor="widget-message">Message</label>
              <textarea id="widget-message" ref={input} rows={2} value={draft} maxLength={4000}
                onChange={(event) => setDraft(event.target.value)} disabled={busy || !!pending}
                placeholder="Write a message" className="min-w-0 flex-1 resize-none rounded-lg border border-slate-300 p-2 text-base" />
              <button style={accent} type="submit" disabled={busy || (!pending && !draft.trim())}
                className="min-h-11 rounded-lg px-3 font-medium disabled:opacity-60">{pending && !busy ? "Retry" : "Send"}</button>
            </> : <button style={accent} disabled={busy} type="button" onClick={connect} className="min-h-11 rounded-lg px-3 disabled:opacity-60">Start chat</button>}
          </form>
          {ready && <button type="button" disabled={busy} onClick={end} className="self-end px-4 pb-3 text-sm text-slate-600 underline">End chat</button>}
          </>}
        </section>
      ) : (
        <button ref={launcher} type="button" aria-haspopup="dialog" onClick={show} style={accent}
          className="flex min-h-12 items-center gap-2 rounded-full px-5 font-semibold shadow-lg">
          <MessageCircle aria-hidden="true" className="size-5" /> Chat with us
        </button>
      )}
    </aside>
  );
}
