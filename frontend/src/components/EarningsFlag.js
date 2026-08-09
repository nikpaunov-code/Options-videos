import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { CalendarClock, AlertTriangle, ShieldCheck } from "lucide-react";

export default function EarningsFlag({ position }) {
  const [data, setData] = useState(null);

  useEffect(() => {
    let ok = true;
    api.get(`/earnings/${position.ticker}`, { params: { expiry: position.expiry } })
      .then((r) => ok && setData(r.data))
      .catch(() => ok && setData({ available: false }));
    return () => { ok = false; };
  }, [position.ticker, position.expiry]);

  if (!data) return null;

  if (!data.available) {
    return (
      <div className="flex items-center gap-2 border border-zinc-800 rounded-md bg-[#09090B] px-3 py-2 mb-4" data-testid="earnings-flag">
        <ShieldCheck className="h-3.5 w-3.5 text-emerald-500/70 shrink-0" />
        <span className="font-mono text-[11px] text-zinc-500">No earnings in the next ~2 weeks — clear to sell premium.</span>
      </div>
    );
  }

  const danger = data.spans_expiry === true;
  return (
    <div data-testid="earnings-flag"
      className={`flex items-start gap-2 border rounded-md px-3 py-2.5 mb-4 ${danger ? "border-red-500/50 bg-red-500/10" : "border-amber-500/40 bg-amber-500/5"}`}>
      {danger ? <AlertTriangle className="h-4 w-4 text-red-400 mt-0.5 shrink-0" /> : <CalendarClock className="h-4 w-4 text-amber-400 mt-0.5 shrink-0" />}
      <div>
        <div className={`font-mono text-xs font-semibold ${danger ? "text-red-300" : "text-amber-300"}`} data-testid="earnings-headline">
          Earnings {data.date} · {data.hour_txt} · in {data.days_until}d
        </div>
        <div className="text-sm text-zinc-300 mt-0.5">
          {danger
            ? "This report lands BEFORE your expiry. Expect an IV crush and an outsized move — risky to be short options through the print. Consider closing or rolling to an expiry before earnings."
            : "Earnings falls after this expiry, so this contract won't span the report. A fresh option sold past this date would carry earnings risk."}
        </div>
      </div>
    </div>
  );
}
