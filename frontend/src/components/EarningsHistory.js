import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { History, Loader2 } from "lucide-react";

export default function EarningsHistory({ position }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let ok = true;
    setLoading(true);
    api.get(`/earnings-history/${position.ticker}`)
      .then((r) => ok && setData(r.data))
      .catch(() => ok && setData({ available: false }))
      .finally(() => ok && setLoading(false));
    return () => { ok = false; };
  }, [position.ticker]);

  if (loading) {
    return (
      <div className="border border-zinc-800 rounded-md bg-[#121214] p-4 mb-4" data-testid="earnings-history">
        <p className="text-sm text-zinc-500 flex items-center gap-2"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading earnings history…</p>
      </div>
    );
  }
  if (!data?.available) return null;

  const maxAbs = Math.max(...data.events.map((e) => e.abs_move_pct), 1);

  return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-4 mb-4" data-testid="earnings-history">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-orange-400" />
          <span className="font-mono text-xs uppercase tracking-[0.1em] text-orange-300">Earnings Move History</span>
        </div>
        <div className="font-mono text-[11px] text-zinc-400" data-testid="earnings-avg">
          avg <span className="text-white">±{data.avg_abs_move_pct}%</span> · max <span className="text-amber-400">±{data.max_abs_move_pct}%</span>
        </div>
      </div>

      <div className="space-y-2">
        {data.events.map((e) => {
          const up = e.move_pct >= 0;
          const w = Math.max(4, (e.abs_move_pct / maxAbs) * 100);
          return (
            <div key={e.date} className="flex items-center gap-3" data-testid={`earnings-move-${e.date}`}>
              <span className="font-mono text-[11px] text-zinc-500 w-20 shrink-0">{e.date}</span>
              <div className="flex-1 h-5 relative bg-[#09090B] rounded overflow-hidden border border-zinc-800">
                <div className={`absolute top-0 bottom-0 ${up ? "left-1/2 bg-emerald-500/40" : "right-1/2 bg-red-500/40"}`} style={{ width: `${w / 2}%` }} />
                <div className="absolute left-1/2 top-0 bottom-0 w-px bg-zinc-700" />
              </div>
              <span className={`font-mono text-sm w-16 text-right shrink-0 ${up ? "text-emerald-400" : "text-red-400"}`}>
                {up ? "+" : ""}{e.move_pct}%
              </span>
            </div>
          );
        })}
      </div>

      <p className="text-[11px] text-zinc-500 mt-3 leading-relaxed">
        The stock has moved an average of <span className="text-zinc-300">±{data.avg_abs_move_pct}%</span> on its last {data.count} earnings (up to <span className="text-amber-400">±{data.max_abs_move_pct}%</span>). Size short options so a move that big won't blow past your strike.
      </p>
    </div>
  );
}
