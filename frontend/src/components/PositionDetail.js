import React from "react";
import { money, strategyLabel, toneClasses, moneynessClasses } from "@/lib/format";
import PLChart from "@/components/PLChart";
import AIInsights from "@/components/AIInsights";
import { Button } from "@/components/ui/button";
import { Pencil, Trash2 } from "lucide-react";

function Metric({ label, value, cls = "text-white", testid }) {
  return (
    <div className="border border-zinc-800 rounded-md bg-[#09090B] p-3">
      <div className="font-mono text-[10px] uppercase tracking-[0.1em] text-zinc-500">{label}</div>
      <div data-testid={testid} className={`font-mono text-lg font-medium mt-1 ${cls}`}>{value}</div>
    </div>
  );
}

export default function PositionDetail({ position, onEdit, onDelete }) {
  const a = position.analysis;
  return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-4 fade-up" data-testid="position-detail">
      <div className="flex items-start justify-between mb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="font-mono text-2xl font-semibold">{position.ticker}</span>
            <span className={`font-mono text-[11px] px-1.5 py-0.5 rounded border ${moneynessClasses[a.moneyness]}`}>{a.moneyness}</span>
          </div>
          <div className="text-sm text-zinc-500 mt-1">{strategyLabel(position.strategy)} · {position.contracts} contract{position.contracts > 1 ? "s" : ""}</div>
        </div>
        <div className="flex items-center gap-2">
          <button data-testid="detail-edit-btn" onClick={onEdit} className="text-zinc-500 hover:text-white transition-colors"><Pencil className="h-4 w-4" /></button>
          <button data-testid="detail-delete-btn" onClick={onDelete} className="text-zinc-600 hover:text-red-400 transition-colors"><Trash2 className="h-4 w-4" /></button>
        </div>
      </div>

      {/* signal banner */}
      <div className={`rounded-md border p-3 mb-4 ${toneClasses[a.signal.tone]}`} data-testid="signal-banner">
        <div className="font-mono text-sm font-semibold mb-1">{a.signal.label}</div>
        <div className="text-sm leading-relaxed opacity-90">{a.signal.reason}</div>
      </div>

      {/* metrics grid */}
      <div className="grid grid-cols-3 gap-2 mb-4">
        <Metric testid="m-underlying" label="Underlying" value={money(position.current_underlying)} />
        <Metric testid="m-strike" label="Strike" value={money(position.strike)} />
        <Metric testid="m-dte" label="Days Left" value={`${a.dte}d`} cls={a.dte <= 7 ? "text-amber-400" : "text-white"} />
        <Metric testid="m-intrinsic" label="Intrinsic" value={money(a.intrinsic_value)} />
        <Metric testid="m-extrinsic" label="Time Value" value={money(a.extrinsic_value)} />
        <Metric testid="m-mark" label={`Mark${a.mark_estimated ? " (est)" : ""}`} value={money(a.mark)} cls={a.mark_estimated ? "text-zinc-400" : "text-white"} />
        <Metric testid="m-option-pl" label="Option P/L" value={money(a.option_pl)} cls={a.option_pl >= 0 ? "text-emerald-400" : "text-red-400"} />
        <Metric testid="m-buyback" label="Buy-Back Cost" value={money(a.buyback_cost)} />
        {a.pct_captured != null
          ? <Metric testid="m-captured" label="% Captured" value={`${a.pct_captured}%`} cls={a.pct_captured >= 80 ? "text-emerald-400" : "text-white"} />
          : <Metric testid="m-max" label="Premium Paid" value={money(position.premium * position.contracts * 100)} />}
      </div>

      {a.covered && (
        <div className="grid grid-cols-3 gap-2 mb-4">
          <Metric testid="m-stock-pl" label="Stock P/L" value={money(a.covered.stock_pl)} cls={a.covered.stock_pl >= 0 ? "text-emerald-400" : "text-red-400"} />
          <Metric testid="m-total-pl" label="Total P/L" value={money(a.covered.total_pl_now)} cls={a.covered.total_pl_now >= 0 ? "text-emerald-400" : "text-red-400"} />
          <Metric testid="m-if-assigned" label="If Assigned" value={money(a.covered.profit_if_assigned)} cls="text-blue-400" />
        </div>
      )}

      {/* payoff chart */}
      <div className="border border-zinc-800 rounded-md bg-[#09090B] p-3 mb-4">
        <div className="font-mono text-[10px] uppercase tracking-[0.1em] text-zinc-500 mb-2">Payoff at Expiration</div>
        <PLChart pos={position} />
      </div>

      <AIInsights position={position} />
    </div>
  );
}
