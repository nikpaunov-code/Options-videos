import React, { useState } from "react";
import { api, formatApiErrorDetail } from "@/lib/api";
import { money } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Gauge, ArrowUpRight, ArrowDownRight, Loader2, Activity } from "lucide-react";
import { toast } from "sonner";

const recTone = {
  sell: "border-blue-500/40 bg-blue-500/10 text-blue-300",
  buyback: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  warning: "border-amber-500/40 bg-amber-500/10 text-amber-300",
};

function Stat({ label, value, cls = "text-white" }) {
  return (
    <div className="border border-zinc-800 rounded bg-[#09090B] p-2">
      <div className="font-mono text-[9px] uppercase tracking-wider text-zinc-500">{label}</div>
      <div className={`font-mono text-sm font-medium mt-0.5 ${cls}`}>{value ?? "—"}</div>
    </div>
  );
}

export default function TradeLevels({ position }) {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);

  const compute = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/positions/${position.id}/levels`);
      setData(res.data);
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not compute levels");
    } finally {
      setLoading(false);
    }
  };

  const t = data?.technicals;
  const g = data?.greeks;

  return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-4 mb-4" data-testid="trade-levels-panel">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Gauge className="h-4 w-4 text-amber-400" />
          <span className="font-mono text-xs uppercase tracking-[0.1em] text-amber-300">Trade Levels · TA + GEX</span>
        </div>
        <Button data-testid="compute-levels-btn" size="sm" onClick={compute} disabled={loading}
          className="h-7 bg-amber-500/90 hover:bg-amber-500 text-black text-xs font-medium active:scale-[0.98] transition-transform">
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : data ? "Refresh" : "Compute"}
        </Button>
      </div>

      {!data && !loading && (
        <p className="text-sm text-zinc-500">Compute technical support/resistance, expected move, option greeks and concrete sell / buy-back price levels from live daily data.</p>
      )}
      {loading && <p className="text-sm text-zinc-500 animate-pulse">Crunching {position.ticker} price history…</p>}

      {data && (
        <div data-testid="levels-content" className="space-y-4">
          {/* recommendation levels */}
          <div className="grid sm:grid-cols-2 gap-2">
            <div className="border border-blue-500/40 bg-blue-500/10 rounded-md p-3">
              <div className="flex items-center gap-1 text-blue-300 font-mono text-[10px] uppercase tracking-wider mb-1">
                <ArrowUpRight className="h-3.5 w-3.5" /> Sell / Roll Calls Near
              </div>
              <div className="font-mono text-2xl font-medium text-white" data-testid="sell-level">{money(data.recommendations.find(r => r.type === "sell")?.level)}</div>
              <div className="font-mono text-[11px] text-zinc-400 mt-1">suggested strike ≈ <span className="text-blue-300">${data.sell_strike_suggestion}</span></div>
            </div>
            <div className="border border-emerald-500/40 bg-emerald-500/10 rounded-md p-3">
              <div className="flex items-center gap-1 text-emerald-300 font-mono text-[10px] uppercase tracking-wider mb-1">
                <ArrowDownRight className="h-3.5 w-3.5" /> Buy Back If Price Hits
              </div>
              <div className="font-mono text-2xl font-medium text-white" data-testid="buyback-level">{money(data.buyback_level)}</div>
              <div className="font-mono text-[11px] text-zinc-400 mt-1">support-driven trigger</div>
            </div>
          </div>

          {/* technicals */}
          <div className="grid grid-cols-4 gap-2">
            <Stat label="Trend" value={t.trend} cls={t.trend.includes("up") ? "text-emerald-400" : t.trend.includes("down") ? "text-red-400" : "text-zinc-300"} />
            <Stat label="RSI" value={t.rsi} cls={t.rsi >= 70 ? "text-red-400" : t.rsi <= 35 ? "text-emerald-400" : "text-white"} />
            <Stat label="ATR" value={money(t.atr)} />
            <Stat label="Hist Vol" value={`${t.hist_vol_pct}%`} />
            <Stat label="SMA 20" value={money(t.sma20)} />
            <Stat label="SMA 50" value={money(t.sma50)} />
            <Stat label="SMA 200" value={money(t.sma200)} />
            <Stat label="Exp. Move" value={`±${t.expected_move_pct}%`} cls="text-amber-400" />
          </div>

          {/* greeks */}
          <div className="grid grid-cols-3 gap-2">
            <Stat label="Delta" value={g.delta} />
            <Stat label="Gamma" value={g.gamma} />
            <Stat label="Prob ITM @ exp" value={`${g.prob_itm}%`} cls={g.prob_itm >= 60 ? "text-red-400" : g.prob_itm <= 30 ? "text-emerald-400" : "text-amber-400"} />
          </div>

          {/* S/R ladders */}
          <div className="grid grid-cols-2 gap-2">
            <div className="border border-zinc-800 rounded bg-[#09090B] p-3">
              <div className="font-mono text-[9px] uppercase tracking-wider text-red-400 mb-2">Resistance</div>
              {data.resistances.map((r) => (
                <div key={r} className="font-mono text-sm text-zinc-300 flex justify-between"><span>▲</span><span>{money(r)}</span></div>
              ))}
            </div>
            <div className="border border-zinc-800 rounded bg-[#09090B] p-3">
              <div className="font-mono text-[9px] uppercase tracking-wider text-emerald-400 mb-2">Support</div>
              {data.supports.map((s) => (
                <div key={s} className="font-mono text-sm text-zinc-300 flex justify-between"><span>▼</span><span>{money(s)}</span></div>
              ))}
            </div>
          </div>

          {/* GEX */}
          {(data.gex.call_wall || data.gex.put_wall || data.gex.gamma_flip) ? (
            <div className="border border-purple-500/30 bg-purple-500/5 rounded-md p-3">
              <div className="font-mono text-[9px] uppercase tracking-wider text-purple-300 mb-2">GEX (your inputs)</div>
              <div className="grid grid-cols-3 gap-2">
                <Stat label="Call Wall" value={money(data.gex.call_wall)} cls="text-red-300" />
                <Stat label="Put Wall" value={money(data.gex.put_wall)} cls="text-emerald-300" />
                <Stat label="Gamma Flip" value={money(data.gex.gamma_flip)} cls="text-purple-300" />
              </div>
              {data.gex.note && <p className="text-xs text-zinc-400 mt-2">{data.gex.note}</p>}
            </div>
          ) : (
            <p className="text-[11px] text-zinc-600 flex items-center gap-1"><Activity className="h-3 w-3" /> Add Call Wall / Put Wall / Gamma Flip in Edit to blend GEX into these levels.</p>
          )}

          {/* recommendations */}
          <div className="space-y-2">
            {data.recommendations.map((r, i) => (
              <div key={i} className={`rounded-md border p-3 ${recTone[r.type] || recTone.sell}`}>
                <div className="font-mono text-xs font-semibold mb-1">{r.label}{r.level ? ` · ${money(r.level)}` : ""}</div>
                <div className="text-sm text-zinc-300 leading-relaxed">{r.detail}</div>
              </div>
            ))}
          </div>
          <div className="font-mono text-[10px] text-zinc-600 text-right">as of {data.as_of}</div>
        </div>
      )}
    </div>
  );
}
