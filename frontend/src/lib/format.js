export const money = (n) =>
  n == null || isNaN(n)
    ? "—"
    : (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const STRATEGIES = [
  { value: "covered_call", label: "Covered Call", side: "short", type: "call" },
  { value: "cash_secured_put", label: "Cash-Secured Put", side: "short", type: "put" },
  { value: "long_call", label: "Long Call", side: "long", type: "call" },
  { value: "long_put", label: "Long Put", side: "long", type: "put" },
];

export const strategyLabel = (v) => STRATEGIES.find((s) => s.value === v)?.label || v;

export const toneClasses = {
  profit: "text-emerald-400 border-emerald-500/40 bg-emerald-500/10",
  loss: "text-red-400 border-red-500/40 bg-red-500/10",
  action: "text-blue-400 border-blue-500/40 bg-blue-500/10",
  warning: "text-amber-400 border-amber-500/40 bg-amber-500/10",
  hold: "text-zinc-300 border-zinc-700 bg-zinc-800/50",
};

export const moneynessClasses = {
  ITM: "text-emerald-400 bg-emerald-500/10 border-emerald-500/30",
  OTM: "text-zinc-400 bg-zinc-800 border-zinc-700",
  ATM: "text-amber-400 bg-amber-500/10 border-amber-500/30",
};
