import React, { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { STRATEGIES } from "@/lib/format";
import { api, formatApiErrorDetail } from "@/lib/api";
import { Zap } from "lucide-react";
import { toast } from "sonner";

const empty = {
  ticker: "", strategy: "covered_call", contracts: 1, strike: "", expiry: "",
  premium: "", current_underlying: "", current_option_price: "", cost_basis: "", notes: "",
  gex_call_wall: "", gex_put_wall: "", gex_flip: "",
  alert_upper: "", alert_lower: "", alerts_enabled: false,
};

export default function PositionDialog({ open, onOpenChange, onSaved, editing }) {
  const [form, setForm] = useState(empty);
  const [saving, setSaving] = useState(false);
  const [fetchingQuote, setFetchingQuote] = useState(false);

  React.useEffect(() => {
    if (open) {
      setForm(editing
        ? {
            ticker: editing.ticker, strategy: editing.strategy, contracts: editing.contracts,
            strike: editing.strike, expiry: editing.expiry, premium: editing.premium,
            current_underlying: editing.current_underlying,
            current_option_price: editing.current_option_price ?? "",
            cost_basis: editing.cost_basis ?? "", notes: editing.notes ?? "",
            gex_call_wall: editing.gex_call_wall ?? "", gex_put_wall: editing.gex_put_wall ?? "", gex_flip: editing.gex_flip ?? "",
            alert_upper: editing.alert_upper ?? "", alert_lower: editing.alert_lower ?? "", alerts_enabled: editing.alerts_enabled ?? false,
          }
        : empty);
    }
  }, [open, editing]);

  const set = (k) => (e) => setForm({ ...form, [k]: e?.target ? e.target.value : e });

  const fetchLive = async () => {
    if (!form.ticker) { toast.error("Enter a ticker first"); return; }
    setFetchingQuote(true);
    try {
      const { data } = await api.get(`/quote/${form.ticker.trim()}`);
      setForm((f) => ({ ...f, current_underlying: data.price }));
      toast.success(`${data.symbol} live: $${data.price} (${data.change_percent})`);
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Live quote failed");
    } finally {
      setFetchingQuote(false);
    }
  };

  const submit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        ticker: form.ticker,
        strategy: form.strategy,
        contracts: parseInt(form.contracts) || 1,
        strike: parseFloat(form.strike),
        expiry: form.expiry,
        premium: parseFloat(form.premium),
        current_underlying: parseFloat(form.current_underlying),
        current_option_price: form.current_option_price === "" ? null : parseFloat(form.current_option_price),
        cost_basis: form.cost_basis === "" ? null : parseFloat(form.cost_basis),
        gex_call_wall: form.gex_call_wall === "" ? null : parseFloat(form.gex_call_wall),
        gex_put_wall: form.gex_put_wall === "" ? null : parseFloat(form.gex_put_wall),
        gex_flip: form.gex_flip === "" ? null : parseFloat(form.gex_flip),
        alert_upper: form.alert_upper === "" ? null : parseFloat(form.alert_upper),
        alert_lower: form.alert_lower === "" ? null : parseFloat(form.alert_lower),
        alerts_enabled: !!form.alerts_enabled,
        notes: form.notes,
      };
      if (editing) await api.put(`/positions/${editing.id}`, payload);
      else await api.post("/positions", payload);
      toast.success(editing ? "Position updated" : "Position added");
      onSaved();
      onOpenChange(false);
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Failed to save");
    } finally {
      setSaving(false);
    }
  };

  const isCoveredCall = form.strategy === "covered_call";
  const inputCls = "mt-1 bg-zinc-900 border-zinc-800 font-mono focus-visible:ring-blue-500";

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="bg-[#121214] border-zinc-800 text-white max-w-lg" data-testid="position-dialog">
        <DialogHeader>
          <DialogTitle className="tracking-tight">{editing ? "Edit Position" : "New Options Position"}</DialogTitle>
        </DialogHeader>
        <form onSubmit={submit} className="grid grid-cols-2 gap-4">
          <div className="col-span-2">
            <Label className="text-xs text-zinc-400">Strategy</Label>
            <Select value={form.strategy} onValueChange={set("strategy")}>
              <SelectTrigger data-testid="strategy-select" className="mt-1 bg-zinc-900 border-zinc-800 focus:ring-blue-500">
                <SelectValue />
              </SelectTrigger>
              <SelectContent className="bg-[#121214] border-zinc-800 text-white">
                {STRATEGIES.map((s) => (
                  <SelectItem key={s.value} value={s.value} className="focus:bg-zinc-800">{s.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label className="text-xs text-zinc-400">Ticker</Label>
            <Input data-testid="ticker-input" value={form.ticker} onChange={set("ticker")} placeholder="AAPL" required className={inputCls} />
          </div>
          <div>
            <Label className="text-xs text-zinc-400">Contracts</Label>
            <Input data-testid="contracts-input" type="number" min="1" value={form.contracts} onChange={set("contracts")} required className={inputCls} />
          </div>
          <div>
            <Label className="text-xs text-zinc-400">Strike ($)</Label>
            <Input data-testid="strike-input" type="number" step="0.01" value={form.strike} onChange={set("strike")} placeholder="150" required className={inputCls} />
          </div>
          <div>
            <Label className="text-xs text-zinc-400">Expiry</Label>
            <Input data-testid="expiry-input" type="date" value={form.expiry} onChange={set("expiry")} required className={inputCls} />
          </div>
          <div>
            <Label className="text-xs text-zinc-400">Premium / share ($)</Label>
            <Input data-testid="premium-input" type="number" step="0.01" value={form.premium} onChange={set("premium")} placeholder="2.50" required className={inputCls} />
          </div>
          <div>
            <div className="flex items-center justify-between">
              <Label className="text-xs text-zinc-400">Current underlying ($)</Label>
              <button type="button" data-testid="live-price-btn" onClick={fetchLive} disabled={fetchingQuote}
                className="flex items-center gap-1 text-[10px] font-mono uppercase tracking-wider text-emerald-400 hover:text-emerald-300 disabled:opacity-50 transition-colors">
                <Zap className="h-3 w-3" /> {fetchingQuote ? "…" : "Live"}
              </button>
            </div>
            <Input data-testid="underlying-input" type="number" step="0.01" value={form.current_underlying} onChange={set("current_underlying")} placeholder="155" required className={inputCls} />
          </div>
          <div>
            <Label className="text-xs text-zinc-400">Current option mark ($)</Label>
            <Input data-testid="option-price-input" type="number" step="0.01" value={form.current_option_price} onChange={set("current_option_price")} placeholder="optional" className={inputCls} />
          </div>
          {isCoveredCall && (
            <div>
              <Label className="text-xs text-zinc-400">Stock cost basis ($)</Label>
              <Input data-testid="cost-basis-input" type="number" step="0.01" value={form.cost_basis} onChange={set("cost_basis")} placeholder="optional" className={inputCls} />
            </div>
          )}
          <div className="col-span-2 border-t border-zinc-800 pt-3 mt-1">
            <div className="font-mono text-[10px] uppercase tracking-[0.1em] text-zinc-500 mb-2">GEX levels — optional (from your gamma source)</div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <Label className="text-xs text-zinc-400">Call Wall ($)</Label>
                <Input data-testid="gex-call-wall-input" type="number" step="0.01" value={form.gex_call_wall} onChange={set("gex_call_wall")} placeholder="resistance" className={inputCls} />
              </div>
              <div>
                <Label className="text-xs text-zinc-400">Put Wall ($)</Label>
                <Input data-testid="gex-put-wall-input" type="number" step="0.01" value={form.gex_put_wall} onChange={set("gex_put_wall")} placeholder="support" className={inputCls} />
              </div>
              <div>
                <Label className="text-xs text-zinc-400">Gamma Flip ($)</Label>
                <Input data-testid="gex-flip-input" type="number" step="0.01" value={form.gex_flip} onChange={set("gex_flip")} placeholder="zero-gamma" className={inputCls} />
              </div>
            </div>
          </div>
          <div className="col-span-2 border-t border-zinc-800 pt-3 mt-1">
            <div className="flex items-center justify-between mb-2">
              <div className="font-mono text-[10px] uppercase tracking-[0.1em] text-zinc-500">Price alerts</div>
              <div className="flex items-center gap-2">
                <span className="text-xs text-zinc-400">Enabled</span>
                <Switch data-testid="alerts-enabled-switch" checked={form.alerts_enabled} onCheckedChange={(v) => setForm({ ...form, alerts_enabled: v })} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs text-zinc-400">Upper — sell calls at ($)</Label>
                <Input data-testid="alert-upper-input" type="number" step="0.01" value={form.alert_upper} onChange={set("alert_upper")} placeholder="resistance" className={inputCls} />
              </div>
              <div>
                <Label className="text-xs text-zinc-400">Lower — buy back at ($)</Label>
                <Input data-testid="alert-lower-input" type="number" step="0.01" value={form.alert_lower} onChange={set("alert_lower")} placeholder="support" className={inputCls} />
              </div>
            </div>
          </div>
          <DialogFooter className="col-span-2 mt-2">
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} className="text-zinc-400 hover:text-white hover:bg-zinc-800">Cancel</Button>
            <Button data-testid="save-position-btn" type="submit" disabled={saving} className="bg-blue-600 hover:bg-blue-500 active:scale-[0.98] transition-transform">
              {saving ? "Saving…" : editing ? "Update" : "Add Position"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
