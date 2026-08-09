import React, { useState } from "react";
import { api, formatApiErrorDetail } from "@/lib/api";
import { money } from "@/lib/format";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Layers, Plus, X, Loader2 } from "lucide-react";
import { toast } from "sonner";

export default function RollCompare({ position }) {
  const [rows, setRows] = useState([
    { strike: position.strike ? String(position.strike) : "", expiry: position.expiry || "" },
    { strike: "", expiry: "" },
  ]);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);

  const setRow = (i, k, v) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  const addRow = () => rows.length < 6 && setRows([...rows, { strike: "", expiry: "" }]);
  const delRow = (i) => setRows(rows.filter((_, j) => j !== i));

  const compare = async () => {
    const candidates = rows.filter((r) => r.strike && r.expiry)
      .map((r) => ({ new_strike: parseFloat(r.strike), new_expiry: r.expiry }));
    if (candidates.length < 2) { toast.error("Enter at least two strike/expiry combos"); return; }
    setLoading(true); setResults(null);
    try {
      const { data } = await api.post(`/positions/${position.id}/roll-compare`, { candidates });
      setResults(data.results);
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Compare failed");
    } finally {
      setLoading(false);
    }
  };

  const inputCls = "bg-zinc-900 border-zinc-800 font-mono h-9 focus-visible:ring-blue-500";

  return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-4 mb-4" data-testid="roll-compare">
      <div className="flex items-center gap-2 mb-3">
        <Layers className="h-4 w-4 text-blue-400" />
        <span className="font-mono text-xs uppercase tracking-[0.1em] text-blue-300">Compare Rolls</span>
      </div>

      <div className="space-y-2">
        {rows.map((r, i) => (
          <div key={i} className="flex items-center gap-2" data-testid={`compare-row-${i}`}>
            <Input data-testid={`compare-strike-${i}`} type="number" step="0.5" value={r.strike} onChange={(e) => setRow(i, "strike", e.target.value)} placeholder="strike" className={`${inputCls} w-28`} />
            <Input data-testid={`compare-expiry-${i}`} type="date" value={r.expiry} onChange={(e) => setRow(i, "expiry", e.target.value)} className={`${inputCls} flex-1`} />
            <button onClick={() => delRow(i)} className="text-zinc-600 hover:text-red-400 transition-colors shrink-0"><X className="h-4 w-4" /></button>
          </div>
        ))}
      </div>

      <div className="flex items-center gap-2 mt-3">
        <Button data-testid="add-compare-row-btn" size="sm" variant="outline" onClick={addRow} disabled={rows.length >= 6}
          className="h-8 border-zinc-700 bg-transparent text-zinc-300 hover:bg-zinc-800 text-xs"><Plus className="h-3.5 w-3.5 mr-1" /> Add combo</Button>
        <Button data-testid="compare-rolls-btn" size="sm" onClick={compare} disabled={loading}
          className="h-8 bg-blue-600 hover:bg-blue-500 text-xs active:scale-[0.98] transition-transform">
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Compare"}
        </Button>
      </div>

      {results && (
        <div className="overflow-x-auto mt-4" data-testid="compare-results">
          <table className="w-full text-sm font-mono">
            <thead>
              <tr className="text-[10px] uppercase tracking-wider text-zinc-500 border-b border-zinc-800">
                <th className="text-left py-2 pr-3">Strike / Exp</th>
                <th className="text-right py-2 pr-3">DTE</th>
                <th className="text-right py-2 pr-3">Net roll</th>
                <th className="text-right py-2 pr-3">Breakeven</th>
                <th className="text-right py-2">Max profit</th>
              </tr>
            </thead>
            <tbody>
              {results.map((r, i) => r.error ? (
                <tr key={i} className="border-b border-zinc-900"><td className="py-2 text-red-400" colSpan={5}>${r.new_strike} {r.new_expiry}: {r.error}</td></tr>
              ) : (
                <tr key={i} className={`border-b border-zinc-900 ${r.best_net_credit ? "bg-emerald-500/5" : ""}`}>
                  <td className="py-2 pr-3 text-white">${r.new_strike} <span className="text-zinc-500">{r.new_expiry}</span></td>
                  <td className="py-2 pr-3 text-right text-zinc-400">{r.new_dte}d</td>
                  <td className={`py-2 pr-3 text-right ${r.is_credit ? "text-emerald-400" : "text-red-400"}`}>
                    {r.is_credit ? "+" : "-"}{money(Math.abs(r.net_roll_total))}
                    {r.best_net_credit && <span className="ml-2 text-[9px] text-emerald-400 border border-emerald-500/40 rounded px-1">BEST NET</span>}
                  </td>
                  <td className="py-2 pr-3 text-right text-amber-400">
                    {money(r.new_breakeven)}
                    {r.best_breakeven && <span className="ml-2 text-[9px] text-amber-400 border border-amber-500/40 rounded px-1">BEST BE</span>}
                  </td>
                  <td className="py-2 text-right text-zinc-300">{r.new_max_profit_total != null ? money(r.new_max_profit_total) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
