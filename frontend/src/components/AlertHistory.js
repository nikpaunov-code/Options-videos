import React, { useState } from "react";
import { api } from "@/lib/api";
import { money } from "@/lib/format";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { History, Trash2, ArrowUpRight, ArrowDownRight, Loader2 } from "lucide-react";
import { toast } from "sonner";

const fmtTime = (iso) => {
  try { return new Date(iso).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }); }
  catch { return iso; }
};

export default function AlertHistory() {
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/alerts/history");
      setRows(data);
    } catch { toast.error("Could not load history"); }
    finally { setLoading(false); }
  };

  const onOpenChange = (v) => { setOpen(v); if (v) load(); };

  const clearAll = async () => {
    if (!window.confirm("Clear all alert history?")) return;
    await api.delete("/alerts/history");
    setRows([]);
    toast.success("History cleared");
  };

  const delOne = async (id) => {
    await api.delete(`/alerts/history/${id}`);
    setRows((r) => r.filter((x) => x.id !== id));
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <button data-testid="alert-history-btn" className="text-zinc-500 hover:text-white transition-colors" title="Alert history">
          <History className="h-4 w-4" />
        </button>
      </DialogTrigger>
      <DialogContent className="bg-[#121214] border-zinc-800 text-white max-w-3xl" data-testid="alert-history-dialog">
        <DialogHeader>
          <div className="flex items-center justify-between pr-6">
            <DialogTitle className="tracking-tight">Alert History</DialogTitle>
            {rows.length > 0 && (
              <Button data-testid="clear-history-btn" size="sm" variant="ghost" onClick={clearAll}
                className="h-7 text-zinc-400 hover:text-red-400 hover:bg-zinc-800 text-xs">
                <Trash2 className="h-3.5 w-3.5 mr-1" /> Clear
              </Button>
            )}
          </div>
        </DialogHeader>

        {loading ? (
          <div className="py-12 text-center text-zinc-500"><Loader2 className="h-5 w-5 animate-spin inline" /></div>
        ) : rows.length === 0 ? (
          <div className="py-10 text-center text-zinc-500 text-sm">
            No alerts triggered yet. Arm alerts on a position and run a scan — every trigger is logged here so you can see how price behaved afterward.
          </div>
        ) : (
          <div className="overflow-x-auto max-h-[60vh]">
            <table className="w-full text-sm" data-testid="history-table">
              <thead className="sticky top-0 bg-[#121214]">
                <tr className="font-mono text-[10px] uppercase tracking-wider text-zinc-500 border-b border-zinc-800">
                  <th className="text-left py-2 pr-3">When</th>
                  <th className="text-left py-2 pr-3">Ticker</th>
                  <th className="text-left py-2 pr-3">Signal</th>
                  <th className="text-right py-2 pr-3">Level</th>
                  <th className="text-right py-2 pr-3">@ Trigger</th>
                  <th className="text-right py-2 pr-3">Now</th>
                  <th className="text-right py-2 pr-3">Move</th>
                  <th className="py-2"></th>
                </tr>
              </thead>
              <tbody className="font-mono">
                {rows.map((r) => (
                  <tr key={r.id} data-testid={`history-row-${r.ticker}`} className="border-b border-zinc-900 hover:bg-zinc-900/50">
                    <td className="py-2 pr-3 text-zinc-400 whitespace-nowrap">{fmtTime(r.triggered_at)}</td>
                    <td className="py-2 pr-3 font-semibold">{r.ticker}</td>
                    <td className="py-2 pr-3">
                      <span className={`inline-flex items-center gap-1 text-[11px] px-1.5 py-0.5 rounded border ${r.type === "sell" ? "text-blue-300 border-blue-500/40 bg-blue-500/10" : "text-emerald-300 border-emerald-500/40 bg-emerald-500/10"}`}>
                        {r.type === "sell" ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
                        {r.type === "sell" ? "SELL" : "BUY BACK"}
                      </span>
                    </td>
                    <td className="py-2 pr-3 text-right text-zinc-300">{money(r.level)}</td>
                    <td className="py-2 pr-3 text-right text-zinc-300">{money(r.price_at_trigger)}</td>
                    <td className="py-2 pr-3 text-right text-white">{money(r.current_price)}</td>
                    <td className={`py-2 pr-3 text-right ${r.move_pct == null ? "text-zinc-500" : r.move_pct >= 0 ? "text-emerald-400" : "text-red-400"}`}>
                      {r.move_pct == null ? "—" : `${r.move_pct >= 0 ? "+" : ""}${r.move_pct}%`}
                    </td>
                    <td className="py-2 text-right">
                      <button data-testid={`del-history-${r.id}`} onClick={() => delOne(r.id)} className="text-zinc-600 hover:text-red-400 transition-colors">
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
