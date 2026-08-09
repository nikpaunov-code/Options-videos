import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, formatApiErrorDetail } from "@/lib/api";
import { money } from "@/lib/format";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { LineChart, Search, ArrowLeft, Loader2, ShieldCheck, TrendingUp, TrendingDown, CalendarClock, AlertTriangle } from "lucide-react";
import { toast } from "sonner";
import { ModelDisclaimer, StandardDisclaimer } from "@/components/Disclaimer";

function BestCard({ title, icon: Icon, data, tone }) {
  if (!data) return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-5 text-zinc-500 text-sm">
      No low-risk {title.toLowerCase()} found in the liquid strikes. Try raising Max assignment risk.
    </div>
  );
  const accent = tone === "call" ? "text-blue-400 border-blue-500/40" : "text-emerald-400 border-emerald-500/40";
  return (
    <div className={`border rounded-md bg-[#121214] p-5 ${tone === "call" ? "border-blue-500/30" : "border-emerald-500/30"}`} data-testid={`best-${tone}`}>
      <div className="flex items-center gap-2 mb-3">
        <Icon className={`h-4 w-4 ${accent.split(" ")[0]}`} />
        <span className="font-mono text-xs uppercase tracking-[0.1em] text-zinc-400">{title}</span>
      </div>
      <div className="flex items-baseline gap-2 mb-1">
        <span className="font-mono text-3xl font-medium tracking-tight">${data.strike}</span>
        <span className="font-mono text-sm text-zinc-500">{tone === "call" ? "call" : "put"}</span>
      </div>
      <div className="font-mono text-xs text-zinc-500 mb-4">exp {data.expiry} · {data.dte}d · OI {data.oi?.toLocaleString?.() ?? data.oi}</div>
      <div className="grid grid-cols-2 gap-2">
        <Metric label="Premium / share" value={money(data.premium)} cls="text-white" />
        <Metric label="Annualized yield" value={`${data.annualized_pct}%`} cls={accent.split(" ")[0]} />
        <Metric label="Assignment risk" value={`${data.assignment_prob_pct}%`} cls={data.assignment_prob_pct <= 30 ? "text-emerald-400" : "text-amber-400"} />
        <Metric label="Delta" value={data.delta} />
        <Metric label="Credit / contract" value={money(data.premium * 100)} />
        <Metric label="Collateral" value={money(data.collateral * (tone === "call" ? 100 : 100))} />
      </div>
    </div>
  );
}
function Metric({ label, value, cls = "text-white" }) {
  return (
    <div className="border border-zinc-800 rounded bg-[#09090B] p-2">
      <div className="font-mono text-[9px] uppercase tracking-wider text-zinc-500">{label}</div>
      <div className={`font-mono text-sm font-medium mt-0.5 ${cls}`}>{value}</div>
    </div>
  );
}

export default function Screener() {
  const navigate = useNavigate();
  const [symbol, setSymbol] = useState("");
  const [maxDelta, setMaxDelta] = useState("0.30");
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);

  const run = async (e) => {
    e?.preventDefault?.();
    if (!symbol.trim()) { toast.error("Enter a ticker"); return; }
    setLoading(true); setData(null);
    try {
      const { data } = await api.get(`/screener/${symbol.trim().toUpperCase()}`, { params: { max_delta: parseFloat(maxDelta) } });
      setData(data);
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Screener failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#09090B] text-white">
      <header className="sticky top-0 z-30 border-b border-zinc-800 bg-[#09090B]/95 backdrop-blur">
        <div className="w-full max-w-[1200px] mx-auto px-4 md:px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <LineChart className="h-5 w-5 text-emerald-400" strokeWidth={2.2} />
            <span className="font-mono font-semibold tracking-tight">OPTIONS<span className="text-emerald-400">DESK</span></span>
            <span className="text-zinc-600 mx-1">/</span>
            <span className="font-mono text-sm text-zinc-400">Finder</span>
          </div>
          <button data-testid="back-to-dash-btn" onClick={() => navigate("/")} className="flex items-center gap-1 text-sm text-zinc-400 hover:text-white transition-colors">
            <ArrowLeft className="h-4 w-4" /> Dashboard
          </button>
        </div>
      </header>

      <main className="w-full max-w-[1200px] mx-auto px-4 md:px-6 py-8">
        <h1 className="text-3xl sm:text-4xl tracking-tighter font-medium mb-2">Best options to sell</h1>
        <p className="text-sm text-zinc-500 mb-6 max-w-2xl">Enter a ticker to find the highest-yielding covered call and cash-secured put with minimal exercise risk, and the most favorable expiration — priced from the live options chain.</p>

        <form onSubmit={run} className="flex flex-wrap items-end gap-3 mb-8">
          <div className="flex-1 min-w-[180px]">
            <Label className="text-xs text-zinc-400">Ticker</Label>
            <Input data-testid="screener-symbol-input" value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} placeholder="AAPL" className="mt-1 bg-zinc-900 border-zinc-800 font-mono text-lg uppercase focus-visible:ring-blue-500" />
          </div>
          <div className="w-44">
            <Label className="text-xs text-zinc-400">Max assignment risk</Label>
            <Select value={maxDelta} onValueChange={setMaxDelta}>
              <SelectTrigger data-testid="max-delta-select" className="mt-1 bg-zinc-900 border-zinc-800 focus:ring-blue-500"><SelectValue /></SelectTrigger>
              <SelectContent className="bg-[#121214] border-zinc-800 text-white">
                <SelectItem value="0.15">Very low (~15%)</SelectItem>
                <SelectItem value="0.20">Low (~20%)</SelectItem>
                <SelectItem value="0.30">Moderate (~30%)</SelectItem>
                <SelectItem value="0.40">Higher (~40%)</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <Button data-testid="run-screener-btn" type="submit" disabled={loading} className="h-10 bg-blue-600 hover:bg-blue-500 active:scale-[0.98] transition-transform">
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <><Search className="h-4 w-4 mr-1" /> Find</>}
          </Button>
        </form>

        {loading && <div className="text-zinc-500 font-mono text-sm py-12 text-center animate-pulse">Scanning the options chain…</div>}

        {data && (
          <div className="space-y-6 fade-up" data-testid="screener-results">
            <div className="flex items-center justify-between border border-zinc-800 rounded-md bg-[#121214] px-4 py-3">
              <div className="font-mono text-sm">{data.symbol} <span className="text-zinc-500">spot</span> <span className="text-white">{money(data.spot)}</span></div>
              {data.recommended_expiry && (
                <div className="flex items-center gap-2 text-sm text-amber-300" data-testid="recommended-expiry">
                  <CalendarClock className="h-4 w-4" />
                  <span className="font-mono">Best expiry: {data.recommended_expiry.date} ({data.recommended_expiry.dte}d)</span>
                </div>
              )}
            </div>

            {data.earnings?.available && (
              <div className="flex items-center gap-2 border border-red-500/40 bg-red-500/10 rounded-md p-3" data-testid="screener-earnings">
                <AlertTriangle className="h-4 w-4 text-red-400 shrink-0" />
                <span className="text-sm text-zinc-200">Earnings {data.earnings.date} ({data.earnings.hour_txt}, in {data.earnings.days_until}d). Expirations on/after this date span the report — expect IV crush and a large move. Rows marked ⚠ below sell premium through earnings.</span>
              </div>
            )}

            {data.recommended_expiry && (
              <div className="flex items-start gap-2 border border-amber-500/30 bg-amber-500/5 rounded-md p-3">
                <ShieldCheck className="h-4 w-4 text-amber-400 mt-0.5 shrink-0" />
                <p className="text-sm text-zinc-300">{data.recommended_expiry.reason}</p>
              </div>
            )}

            <div className="grid md:grid-cols-2 gap-4">
              <BestCard title="Best Covered Call" icon={TrendingUp} data={data.covered_call.best} tone="call" />
              <BestCard title="Best Cash-Secured Put" icon={TrendingDown} data={data.cash_secured_put.best} tone="put" />
            </div>

            <ExpiryTable title="Covered calls by expiry" rows={data.covered_call.by_expiry} tone="call" best={data.covered_call.best} />
            <ExpiryTable title="Cash-secured puts by expiry" rows={data.cash_secured_put.by_expiry} tone="put" best={data.cash_secured_put.best} />
            <ModelDisclaimer />
          </div>
        )}
      </main>
      <StandardDisclaimer />
    </div>
  );
}

function ExpiryTable({ title, rows, tone, best }) {
  if (!rows || rows.length === 0) return null;
  return (
    <div className="border border-zinc-800 rounded-md bg-[#121214] p-4" data-testid={`expiry-table-${tone}`}>
      <div className="font-mono text-[10px] uppercase tracking-[0.1em] text-zinc-500 mb-2">{title}</div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm font-mono">
          <thead>
            <tr className="text-[10px] uppercase tracking-wider text-zinc-500 border-b border-zinc-800">
              <th className="text-left py-2 pr-3">Expiry</th><th className="text-right py-2 pr-3">DTE</th>
              <th className="text-right py-2 pr-3">Strike</th><th className="text-right py-2 pr-3">Premium</th>
              <th className="text-right py-2 pr-3">Annual %</th><th className="text-right py-2 pr-3">Assign %</th>
              <th className="text-right py-2">OI</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const isBest = best && r.expiry === best.expiry && r.strike === best.strike;
              return (
                <tr key={`${r.expiry}-${r.strike}`} className={`border-b border-zinc-900 ${isBest ? "bg-amber-500/5" : ""}`}>
                  <td className="py-2 pr-3 text-zinc-300">{r.expiry}{isBest && <span className="ml-2 text-[9px] text-amber-400 border border-amber-500/40 rounded px-1">BEST</span>}{r.earnings_before_expiry && <span className="ml-2 text-[9px] text-red-400 border border-red-500/40 rounded px-1" title="Spans earnings">⚠ ER</span>}</td>
                  <td className="py-2 pr-3 text-right text-zinc-400">{r.dte}d</td>
                  <td className="py-2 pr-3 text-right text-white">${r.strike}</td>
                  <td className="py-2 pr-3 text-right text-zinc-300">{money(r.premium)}</td>
                  <td className={`py-2 pr-3 text-right ${tone === "call" ? "text-blue-400" : "text-emerald-400"}`}>{r.annualized_pct}%</td>
                  <td className={`py-2 pr-3 text-right ${r.assignment_prob_pct <= 30 ? "text-emerald-400" : "text-amber-400"}`}>{r.assignment_prob_pct}%</td>
                  <td className="py-2 text-right text-zinc-500">{r.oi?.toLocaleString?.() ?? r.oi}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
