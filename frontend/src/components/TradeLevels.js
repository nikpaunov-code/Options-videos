import React, { useState } from "react";
import { api, formatApiErrorDetail } from "@/lib/api";
import { money } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Gauge, ArrowUpRight, ArrowDownRight, Loader2, Activity, Zap, BellRing } from "lucide-react";
import { toast } from "sonner";

const recTone = {
  sell: "border-blue-500/40 bg-blue-500/10 text-blue-300",
  buyback: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  roll: "border-amber-500/40 bg-amber-500/10 text-amber-300",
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

export default function TradeLevels({ position, onUpdated }) {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [gexLoading, setGexLoading] = useState(false);
  const [alertLoading, setAlertLoading] = useState(false);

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

  const fetchGex = async () => {
    setGexLoading(true);
    try {
      const { data: g } = await api.post(`/positions/${position.id}/gex`);
      toast.success(`Live GEX · Call wall $${g.call_wall} · Put wall $${g.put_wall} · Flip $${Math.round(g.gamma_flip)}`);
      onUpdated && onUpdated();
      await compute();
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not fetch live GEX");
    } finally {
      setGexLoading(false);
    }
  };

  const setAlerts = async () => {
    if (!data) return;
    setAlertLoading(true);
    try {
      const sell = data.recommendations.find((r) => r.type === "sell")?.level;
      await api.put(`/positions/${position.id}`, {
        ticker: position.ticker, strategy: position.strategy, contracts: position.contracts,
        strike: position.strike, expiry: position.expiry, premium: position.premium,
        current_underlying: position.current_underlying, current_option_price: position.current_option_price ?? null,
        cost_basis: position.cost_basis ?? null,
        gex_call_wall: position.gex_call_wall ?? null, gex_put_wall: position.gex_put_wall ?? null, gex_flip: position.gex_flip ?? null,
        alert_upper: sell ?? null, alert_lower: data.buyback_level ?? null, alerts_enabled: true,
        notes: position.notes ?? "",
      });
      toast.success(`Alerts armed · sell ≥ $${sell} · buy back ≤ $${data.buyback_level}`);
      onUpdated && onUpdated();
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not set alerts");
    } finally {
      setAlertLoading(false);
    }
  };

  const t = data?.technicals;
  const g = data?.greeks;

  return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-4 mb-4" data-testid="trade-levels-panel">
      <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <Gauge className="h-4 w-4 text-amber-400" />
          <span className="font-mono text-xs uppercase tracking-[0.1em] text-amber-300">Trade Levels · TA + GEX</span>
        </div>
        <div className="flex items-center gap-2">
          <Button data-testid="fetch-gex-btn" size="sm" variant="outline" onClick={fetchGex} disabled={gexLoading}
            className="h-7 border-purple-500/40 bg-purple-500/10 text-purple-200 hover:bg-purple-500/20 text-xs active:scale-[0.98] transition-transform">
            {gexLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <><Zap className="h-3.5 w-3.5 mr-1" /> Live GEX</>}
          </Button>
          {data && (
            <Button data-testid="set-alerts-btn" size="sm" variant="outline" onClick={setAlerts} disabled={alertLoading}
              className="h-7 border-emerald-500/40 bg-emerald-500/10 text-emerald-200 hover:bg-emerald-500/20 text-xs active:scale-[0.98] transition-transform">
              {alertLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <><BellRing className="h-3.5 w-3.5 mr-1" /> Arm Alerts</>}
            </Button>
          )}
          <Button data-testid="compute-levels-btn" size="sm" onClick={compute} disabled={loading}
            className="h-7 bg-amber-500/90 hover:bg-amber-500 text-black text-xs font-medium active:scale-[0.98] transition-transform">
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : data ? "Refresh" : "Compute"}
          </Button>
        </div>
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

          {/* even-money roll / re-sell */}
          {data.roll && (data.roll.sell_again_level || data.roll.roll_strike) && (
            <div className="border border-amber-500/40 bg-amber-500/5 rounded-md p-3" data-testid="roll-card">
              <div className="font-mono text-[10px] uppercase tracking-wider text-amber-300 mb-2">Roll / Re-sell · even money</div>
              <div className="grid sm:grid-cols-2 gap-2">
                <div className="border border-zinc-800 rounded bg-[#09090B] p-2">
                  <div className="font-mono text-[9px] uppercase tracking-wider text-zinc-500">Re-sell ${data.roll.same_strike} strike when stock ≈</div>
                  <div className="font-mono text-xl font-medium text-amber-300 mt-0.5" data-testid="sell-again-level">{money(data.roll.sell_again_level)}</div>
                  <div className="font-mono text-[10px] text-zinc-500 mt-0.5">for your original ${data.roll.original_premium} credit (offsets ${data.roll.buyback_cost} buy-back)</div>
                </div>
                <div className="border border-zinc-800 rounded bg-[#09090B] p-2">
                  <div className="font-mono text-[9px] uppercase tracking-wider text-zinc-500">Roll to strike now · net-zero</div>
                  <div className="font-mono text-xl font-medium text-amber-300 mt-0.5" data-testid="roll-strike">${data.roll.roll_strike ?? "—"}</div>
                  <div className="font-mono text-[10px] text-zinc-500 mt-0.5">sells for ≈ your ${data.roll.buyback_cost} buy-back cost today</div>
                </div>
              </div>
            </div>
          )}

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
