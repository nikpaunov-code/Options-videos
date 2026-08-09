import React, { useState } from "react";
import { money, strategyLabel, toneClasses, moneynessClasses } from "@/lib/format";
import PLChart from "@/components/PLChart";
import AIInsights from "@/components/AIInsights";
import TradeLevels from "@/components/TradeLevels";
import RollSimulator from "@/components/RollSimulator";
import RollCompare from "@/components/RollCompare";
import FlowSignal from "@/components/FlowSignal";
import EarningsFlag from "@/components/EarningsFlag";
import EarningsHistory from "@/components/EarningsHistory";
import { ModelDisclaimer } from "@/components/Disclaimer";
import { api, formatApiErrorDetail } from "@/lib/api";
import { Pencil, Trash2, Zap } from "lucide-react";
import { toast } from "sonner";

function Metric({ label, value, cls = "text-white", testid }) {
  return (
    <div className="border border-zinc-800 rounded-md bg-[#09090B] p-3">
      <div className="font-mono text-[10px] uppercase tracking-[0.1em] text-zinc-500">{label}</div>
      <div data-testid={testid} className={`font-mono text-lg font-medium mt-1 ${cls}`}>{value}</div>
    </div>
  );
}

export default function PositionDetail({ position, onEdit, onDelete, onRefresh }) {
  const a = position.analysis;
  const [syncing, setSyncing] = useState(false);

  const syncPrice = async () => {
    setSyncing(true);
    try {
      const { data } = await api.get(`/quote/${position.ticker}`);
      await api.put(`/positions/${position.id}`, {
        ticker: position.ticker, strategy: position.strategy, contracts: position.contracts,
        strike: position.strike, expiry: position.expiry, premium: position.premium,
        current_underlying: data.price, current_option_price: position.current_option_price ?? null,
        cost_basis: position.cost_basis ?? null, notes: position.notes ?? "",
      });
      toast.success(`${data.symbol} synced: $${data.price} (${data.change_percent})`);
      onRefresh && onRefresh();
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Live sync failed");
    } finally {
      setSyncing(false);
    }
  };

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
          <button data-testid="sync-price-btn" onClick={syncPrice} disabled={syncing}
            className="flex items-center gap-1 text-[10px] font-mono uppercase tracking-wider text-emerald-400 hover:text-emerald-300 border border-emerald-500/30 rounded px-2 py-1 disabled:opacity-50 transition-colors">
            <Zap className="h-3 w-3" /> {syncing ? "…" : "Sync"}
          </button>
          <button data-testid="detail-edit-btn" onClick={onEdit} className="text-zinc-500 hover:text-white transition-colors"><Pencil className="h-4 w-4" /></button>
          <button data-testid="detail-delete-btn" onClick={onDelete} className="text-zinc-600 hover:text-red-400 transition-colors"><Trash2 className="h-4 w-4" /></button>
        </div>
      </div>

      {/* signal banner */}
      <div className={`rounded-md border p-3 mb-4 ${toneClasses[a.signal.tone]}`} data-testid="signal-banner">
        <div className="font-mono text-sm font-semibold mb-1">{a.signal.label}</div>
        <div className="text-sm leading-relaxed opacity-90">{a.signal.reason}</div>
      </div>

      <EarningsFlag position={position} />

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

      <FlowSignal position={position} />

      <EarningsHistory position={position} />

      <TradeLevels position={position} onUpdated={onRefresh} />

      <RollSimulator position={position} />

      <RollCompare position={position} />

      <AIInsights position={position} />

      <ModelDisclaimer />
    </div>
  );
}
