export const input = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 focus-visible:outline-2 focus-visible:outline-teal-700 disabled:bg-slate-100";
export const primary = "rounded-lg bg-teal-800 px-4 py-2 font-semibold text-white hover:bg-teal-950 disabled:opacity-60";
export const secondary = "rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-60";
export const panel = "rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6";

export function messageFor(error: unknown): string {
  return error instanceof Error ? error.message : "The request failed.";
}
