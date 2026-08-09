import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Radar, Loader2 } from "lucide-react";

const biasStyle = {
  bullish: { cls: "text-emerald-400 border-emerald-500/40 bg-emerald-500/10", label: "BULLISH" },
  bearish: { cls: "text-red-400 border-red-500/40 bg-red-500/10", label: "BEARISH" },
  neutral: { cls: "text-zinc-300 border-zinc-700 bg-zinc-800/50", label: "NEUTRAL" },
};

export default function FlowSignal({ position }) {
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState(null);

  useEffect(() => {
    let ok = true;
    setLoading(true);
    api.get(`/flow/${position.ticker}`, { params: { strategy: position.strategy } })
      .then((r) => ok && setData(r.data))
      .catch(() => ok && setData({ available: false }))
      .finally(() => ok && setLoading(false));
    return () => { ok = false; };
  }, [position.id, position.ticker, position.strategy]);

  const bias = data?.direction_bias?.toLowerCase();
  const style = biasStyle[bias] || biasStyle.neutral;

  return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-4 mb-4" data-testid="flow-signal">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Radar className="h-4 w-4 text-fuchsia-400" />
          <span className="font-mono text-xs uppercase tracking-[0.1em] text-fuchsia-300">Directional Flow · OptionWhales</span>
        </div>
        {data?.available && (
          <span className={`font-mono text-[11px] px-2 py-0.5 rounded border ${style.cls}`} data-testid="flow-bias">{style.label} · {data.confidence_pct}%</span>
        )}
      </div>

      {loading ? (
        <p className="text-sm text-zinc-500 flex items-center gap-2"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Reading option flow…</p>
      ) : !data?.available ? (
        <p className="text-sm text-zinc-500">No directional-flow signal ranked for {position.ticker} in recent sessions.</p>
      ) : (
        <div className="space-y-3" data-testid="flow-content">
          <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
            <span className="px-2 py-0.5 rounded border border-zinc-700 text-zinc-300">{data.intent_label}</span>
            {data.short_term && <span className="px-2 py-0.5 rounded border border-zinc-800 text-zinc-500">short-term</span>}
            {data.long_dated_bias && <span className="px-2 py-0.5 rounded border border-zinc-800 text-zinc-500">long-dated</span>}
            <span className="text-zinc-600">as of {data.session}</span>
          </div>
          <p className="text-sm text-zinc-300 leading-relaxed" data-testid="flow-read">{data.read}</p>
          {data.key_strikes?.length > 0 && (
            <div className="font-mono text-[11px] text-zinc-500">
              Key flow strikes: <span className="text-zinc-300">{data.key_strikes.map((k) => `$${k}`).join(" · ")}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
