import React, { useEffect, useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { money, strategyLabel, toneClasses, moneynessClasses } from "@/lib/format";
import PositionDialog from "@/components/PositionDialog";
import PositionDetail from "@/components/PositionDetail";
import AlertsBar from "@/components/AlertsBar";
import AlertHistory from "@/components/AlertHistory";
import { StandardDisclaimer } from "@/components/Disclaimer";
import { Button } from "@/components/ui/button";
import { LineChart, Plus, LogOut, TrendingUp, TrendingDown, Wallet, Activity, RefreshCw, BellRing, ArrowUpRight, ArrowDownRight, Search } from "lucide-react";
import { toast } from "sonner";

export default function Dashboard() {
  const { user, logout } = useAuth();
  const [positions, setPositions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [selected, setSelected] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const triggeredIds = new Set(alerts.map((a) => a.position_id));

  const load = async () => {
    try {
      const { data } = await api.get("/positions");
      setPositions(data);
      if (selected) setSelected(data.find((p) => p.id === selected.id) || null);
    } catch { toast.error("Failed to load positions"); }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); /* eslint-disable-next-line */ }, []);

  const summary = useMemo(() => {
    let total = 0, credit = 0, buyback = 0, actionable = 0;
    positions.forEach((p) => {
      const a = p.analysis;
      total += a.covered ? a.covered.total_pl_now : a.option_pl;
      if (a.max_profit) credit += a.max_profit;
      buyback += a.buyback_cost;
      if (["BUY BACK & SELL AGAIN"].includes(a.signal.label) || a.signal.tone === "loss") actionable += 1;
    });
    return { total, credit, buyback, actionable, count: positions.length };
  }, [positions]);

  const del = async (id) => {
    if (!window.confirm("Delete this position?")) return;
    await api.delete(`/positions/${id}`);
    if (selected?.id === id) setSelected(null);
    toast.success("Position deleted");
    load();
  };

  return (
    <div className="min-h-screen bg-[#09090B] text-white pb-20 lg:pb-0">
      {/* top bar */}
      <header className="sticky top-0 z-30 border-b border-zinc-800 bg-[#09090B]/95 backdrop-blur">
        <div className="w-full max-w-[1600px] mx-auto px-4 md:px-6 lg:px-8 h-14 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <LineChart className="h-5 w-5 text-emerald-400" strokeWidth={2.2} />
            <span className="font-mono font-semibold tracking-tight">OPTIONS<span className="text-emerald-400">DESK</span></span>
          </div>
          <div className="flex items-center gap-3">
            <Link to="/finder" data-testid="finder-link" className="flex items-center gap-1.5 text-sm text-zinc-400 hover:text-white transition-colors">
              <Search className="h-4 w-4" /> <span className="hidden sm:inline">Finder</span>
            </Link>
            <button data-testid="refresh-btn" onClick={load} className="text-zinc-500 hover:text-white transition-colors">
              <RefreshCw className="h-4 w-4" />
            </button>
            <AlertsBar onAlerts={setAlerts} />
            <AlertHistory />
            <span className="hidden sm:block font-mono text-xs text-zinc-500">{user?.email}</span>
            <Button data-testid="add-position-btn" size="sm" onClick={() => { setEditing(null); setDialogOpen(true); }}
              className="bg-blue-600 hover:bg-blue-500 h-8 active:scale-[0.98] transition-transform">
              <Plus className="h-4 w-4 mr-1" /> New
            </Button>
            <button data-testid="logout-btn" onClick={logout} className="text-zinc-500 hover:text-red-400 transition-colors">
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </header>

      <main className="w-full max-w-[1600px] mx-auto px-4 md:px-6 lg:px-8 py-6">
        {/* marketing header */}
        <section className="mb-6" data-testid="marketing-header">
          <h1 className="text-3xl sm:text-4xl lg:text-5xl tracking-tighter font-medium leading-[1.05]">
            Sell options with a plan. <span className="text-emerald-400">Know when to buy back &amp; sell again.</span>
          </h1>
          <p className="text-sm md:text-base text-zinc-400 mt-3 max-w-2xl leading-relaxed">
            Your covered-call &amp; cash-secured-put command center — track moneyness and P/L, get exact buy-back &amp; roll levels, real GEX, live-IV roll math, earnings warnings, and price alerts, so you harvest premium without getting run over.
          </p>
          <div className="flex flex-wrap gap-2 mt-4 font-mono text-[11px]">
            {["Buy-back & roll signals", "Best CC/CSP finder", "Real GEX walls", "IV-aware roll sim", "Earnings guard", "Price alerts"].map((t) => (
              <span key={t} className="px-2.5 py-1 rounded-full border border-zinc-800 bg-[#121214] text-zinc-400">{t}</span>
            ))}
          </div>
        </section>

        {alerts.length > 0 && (
          <div className="mb-4 space-y-2" data-testid="alerts-banner">
            {alerts.map((a, i) => (
              <button key={i} data-testid={`alert-item-${a.ticker}`}
                onClick={() => { const p = positions.find((x) => x.id === a.position_id); if (p) setSelected(p); }}
                className={`w-full text-left flex items-center gap-3 rounded-md border p-3 alert-pulse ${a.type === "sell" ? "border-blue-500/50 bg-blue-500/10" : "border-emerald-500/50 bg-emerald-500/10"}`}>
                {a.type === "sell" ? <ArrowUpRight className="h-4 w-4 text-blue-400 shrink-0" /> : <ArrowDownRight className="h-4 w-4 text-emerald-400 shrink-0" />}
                <span className="font-mono text-sm text-zinc-200">{a.message}</span>
              </button>
            ))}
          </div>
        )}
        {/* summary bento */}
        <section className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
          <StatCard testid="stat-total-pl" icon={summary.total >= 0 ? TrendingUp : TrendingDown}
            label="Total P/L" value={money(summary.total)}
            valueClass={summary.total >= 0 ? "text-emerald-400" : "text-red-400"} />
          <StatCard testid="stat-credit" icon={Wallet} label="Max Premium (short)" value={money(summary.credit)} valueClass="text-white" />
          <StatCard testid="stat-buyback" icon={RefreshCw} label="Cost to Close All" value={money(summary.buyback)} valueClass="text-zinc-300" />
          <StatCard testid="stat-actionable" icon={Activity} label="Needs Action" value={String(summary.actionable)}
            valueClass={summary.actionable > 0 ? "text-amber-400" : "text-zinc-300"} />
        </section>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
          {/* positions list */}
          <div className="xl:col-span-7">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-lg tracking-tight font-medium">Positions</h2>
              <span className="font-mono text-xs text-zinc-500">{summary.count} open</span>
            </div>

            {loading ? (
              <div className="text-zinc-500 font-mono text-sm py-12 text-center">loading…</div>
            ) : positions.length === 0 ? (
              <EmptyState onAdd={() => { setEditing(null); setDialogOpen(true); }} />
            ) : (
              <div className="space-y-3">
                {positions.map((p) => (
                  <PositionRow key={p.id} p={p} active={selected?.id === p.id}
                    triggered={triggeredIds.has(p.id)}
                    onSelect={() => setSelected(p)}
                    onEdit={() => { setEditing(p); setDialogOpen(true); }}
                    onDelete={() => del(p.id)} />
                ))}
              </div>
            )}
          </div>

          {/* detail panel */}
          <div className="xl:col-span-5">
            <div className="xl:sticky xl:top-20">
              {selected ? (
                <PositionDetail position={selected} onEdit={() => { setEditing(selected); setDialogOpen(true); }} onDelete={() => del(selected.id)} onRefresh={load} />
              ) : (
                <div className="border border-zinc-800 rounded-md bg-[#121214] p-8 text-center text-zinc-500 text-sm">
                  Select a position to see full analysis, payoff chart and the AI buy-back plan.
                </div>
              )}
            </div>
          </div>
        </div>
      </main>

      <PositionDialog open={dialogOpen} onOpenChange={setDialogOpen} editing={editing} onSaved={load} />
      <StandardDisclaimer />
    </div>
  );
}

function StatCard({ icon: Icon, label, value, valueClass, testid }) {
  return (
    <div data-testid={testid} className="border border-zinc-800 rounded-md bg-[#121214] p-4 fade-up">
      <div className="flex items-center gap-2 text-zinc-500 mb-2">
        <Icon className="h-3.5 w-3.5" />
        <span className="font-mono text-xs uppercase tracking-[0.1em]">{label}</span>
      </div>
      <div className={`font-mono text-2xl md:text-3xl font-medium tracking-tight ${valueClass}`}>{value}</div>
    </div>
  );
}

function PositionRow({ p, onSelect, onEdit, onDelete, active, triggered }) {
  const a = p.analysis;
  const pl = a.covered ? a.covered.total_pl_now : a.option_pl;
  return (
    <div data-testid={`position-row-${p.ticker}`} onClick={onSelect}
      className={`border rounded-md bg-[#121214] p-4 cursor-pointer transition-colors ${triggered ? "border-amber-400/70 alert-pulse" : active ? "border-blue-500/60" : "border-zinc-800 hover:border-zinc-700"}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-mono text-lg font-semibold">{p.ticker}</span>
            {triggered && <BellRing className="h-3.5 w-3.5 text-amber-400" />}
            {p.alerts_enabled && !triggered && <BellRing className="h-3 w-3 text-zinc-600" />}
            <span className={`font-mono text-[10px] px-1.5 py-0.5 rounded border ${moneynessClasses[a.moneyness]}`}>{a.moneyness}</span>
            <span className="text-xs text-zinc-500">{strategyLabel(p.strategy)}</span>
          </div>
          <div className="font-mono text-xs text-zinc-500 mt-1">
            {p.contracts}x · ${p.strike} · {p.expiry} · <span className={a.dte <= 7 ? "text-amber-400" : ""}>{a.dte}d</span>
          </div>
        </div>
        <div className="text-right">
          <div className={`font-mono text-lg font-medium ${pl >= 0 ? "text-emerald-400" : "text-red-400"}`}>{money(pl)}</div>
          {a.pct_captured != null && <div className="font-mono text-[10px] text-zinc-500">{a.pct_captured}% captured</div>}
        </div>
      </div>
      <div className="mt-3 flex items-center justify-between gap-2">
        <span className={`font-mono text-[11px] px-2 py-1 rounded border ${toneClasses[a.signal.tone]}`}>{a.signal.label}</span>
        <div className="flex items-center gap-3">
          <button data-testid={`edit-${p.ticker}`} onClick={(e) => { e.stopPropagation(); onEdit(); }} className="text-xs text-zinc-500 hover:text-white transition-colors">Edit</button>
          <button data-testid={`delete-${p.ticker}`} onClick={(e) => { e.stopPropagation(); onDelete(); }} className="text-xs text-zinc-600 hover:text-red-400 transition-colors">Del</button>
        </div>
      </div>
    </div>
  );
}

function EmptyState({ onAdd }) {
  return (
    <div className="border border-dashed border-zinc-800 rounded-md bg-[#121214] p-10 text-center">
      <Activity className="h-8 w-8 text-zinc-700 mx-auto mb-3" />
      <p className="text-zinc-400 mb-1">No positions yet</p>
      <p className="text-sm text-zinc-600 mb-4">Add a covered call or long option to start tracking moneyness and buy-back signals.</p>
      <Button data-testid="empty-add-btn" onClick={onAdd} className="bg-blue-600 hover:bg-blue-500">
        <Plus className="h-4 w-4 mr-1" /> Add position
      </Button>
    </div>
  );
}
