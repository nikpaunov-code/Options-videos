import React, { useState } from "react";
import { api, formatApiErrorDetail } from "@/lib/api";
import { money } from "@/lib/format";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Repeat, Loader2 } from "lucide-react";
import { toast } from "sonner";

function Cell({ label, value, cls = "text-white" }) {
  return (
    <div className="border border-zinc-800 rounded bg-[#09090B] p-2">
      <div className="font-mono text-[9px] uppercase tracking-wider text-zinc-500">{label}</div>
      <div className={`font-mono text-sm font-medium mt-0.5 ${cls}`}>{value ?? "—"}</div>
    </div>
  );
}

export default function RollSimulator({ position }) {
  const [strike, setStrike] = useState(position.strike || "");
  const [expiry, setExpiry] = useState(position.expiry || "");
  const [loading, setLoading] = useState(false);
  const [res, setRes] = useState(null);

  const simulate = async () => {
    if (!strike || !expiry) { toast.error("Enter a new strike and expiry"); return; }
    setLoading(true);
    try {
      const { data } = await api.post(`/positions/${position.id}/roll-sim`, {
        new_strike: parseFloat(strike), new_expiry: expiry,
      });
      setRes(data);
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Simulation failed");
    } finally {
      setLoading(false);
    }
  };

  const inputCls = "mt-1 bg-zinc-900 border-zinc-800 font-mono focus-visible:ring-blue-500 h-9";

  return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-4 mb-4" data-testid="roll-simulator">
      <div className="flex items-center gap-2 mb-3">
        <Repeat className="h-4 w-4 text-blue-400" />
        <span className="font-mono text-xs uppercase tracking-[0.1em] text-blue-300">Roll Simulator</span>
      </div>

      <div className="grid grid-cols-[1fr_1fr_auto] gap-2 items-end">
        <div>
          <Label className="text-xs text-zinc-400">New strike</Label>
          <Input data-testid="roll-strike-input" type="number" step="0.5" value={strike} onChange={(e) => setStrike(e.target.value)} placeholder="330" className={inputCls} />
        </div>
        <div>
          <Label className="text-xs text-zinc-400">New expiry</Label>
          <Input data-testid="roll-expiry-input" type="date" value={expiry} onChange={(e) => setExpiry(e.target.value)} className={inputCls} />
        </div>
        <Button data-testid="simulate-roll-btn" onClick={simulate} disabled={loading}
          className="h-9 bg-blue-600 hover:bg-blue-500 active:scale-[0.98] transition-transform">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Simulate"}
        </Button>
      </div>

      {res && (
        <div className="mt-4 space-y-3" data-testid="roll-result">
          <div className={`rounded-md border p-3 ${res.is_credit ? "border-emerald-500/40 bg-emerald-500/10" : "border-red-500/40 bg-red-500/10"}`}>
            <div className="font-mono text-[10px] uppercase tracking-wider text-zinc-400">Net roll {res.is_credit ? "credit" : "debit"} ({res.contracts}x)</div>
            <div className={`font-mono text-3xl font-medium tracking-tight ${res.is_credit ? "text-emerald-400" : "text-red-400"}`} data-testid="roll-net">
              {res.is_credit ? "+" : "-"}{money(Math.abs(res.net_roll_total))}
            </div>
            <div className="font-mono text-[11px] text-zinc-400 mt-1">
              {res.is_credit ? "+" : "-"}${Math.abs(res.net_roll).toFixed(2)}/share · buy back ${res.buyback_cost} → sell ${res.new_premium}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <Cell label={res.breakeven_label} value={money(res.new_breakeven)} cls="text-amber-400" />
            {res.new_max_profit_total != null
              ? <Cell label={res.max_profit_label} value={money(res.new_max_profit_total)} cls="text-emerald-400" />
              : <Cell label="New premium" value={money(res.new_premium * res.contracts * 100)} />}
            <Cell label="New DTE" value={`${res.new_dte}d`} />
            <Cell label="Buy-back cost" value={money(res.buyback_cost)} />
            <Cell label="New premium" value={money(res.new_premium)} />
            {res.total_net_credit != null && <Cell label="Lifetime net credit" value={money(res.total_net_credit)} cls={res.total_net_credit >= 0 ? "text-emerald-400" : "text-red-400"} />}
          </div>

          <div className="flex items-center gap-2 text-[10px] font-mono text-zinc-500">
            <span className={`px-1.5 py-0.5 rounded border ${res.priced_with === "IV" ? "border-blue-500/40 bg-blue-500/10 text-blue-300" : "border-zinc-700 text-zinc-400"}`}>
              priced with {res.priced_with}
            </span>
            {res.iv_current_pct != null && <span>IV now {res.iv_current_pct}% → new {res.iv_new_pct}%</span>}
          </div>
        </div>
      )}
    </div>
  );
}
