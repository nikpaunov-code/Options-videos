import React, { useMemo } from "react";
import { LineChart, Line, XAxis, YAxis, ReferenceLine, Tooltip, ResponsiveContainer, ReferenceDot } from "recharts";

// Payoff at expiration for the option leg (per share P/L * multiplier)
export default function PLChart({ pos }) {
  const data = useMemo(() => {
    const { strategy, strike: K, premium, contracts, current_underlying: S } = pos;
    const mult = contracts * 100;
    const isCall = strategy === "covered_call" || strategy === "long_call";
    const isShort = strategy === "covered_call" || strategy === "cash_secured_put";
    const center = (K + S) / 2;
    const span = Math.max(K, S) * 0.4 + 5;
    const points = [];
    for (let i = 0; i <= 40; i++) {
      const price = Math.max(0, center - span + (2 * span * i) / 40);
      const intrinsic = isCall ? Math.max(0, price - K) : Math.max(0, K - price);
      let pl = isShort ? (premium - intrinsic) * mult : (intrinsic - premium) * mult;
      points.push({ price: +price.toFixed(2), pl: +pl.toFixed(2) });
    }
    return points;
  }, [pos]);

  const nowIntrinsic = (pos.strategy === "covered_call" || pos.strategy === "long_call")
    ? Math.max(0, pos.current_underlying - pos.strike)
    : Math.max(0, pos.strike - pos.current_underlying);
  const isShort = pos.strategy === "covered_call" || pos.strategy === "cash_secured_put";
  const nowPL = (isShort ? (pos.premium - nowIntrinsic) : (nowIntrinsic - pos.premium)) * pos.contracts * 100;

  return (
    <div className="h-48 w-full min-h-[192px]" data-testid="pl-chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <XAxis dataKey="price" tick={{ fontSize: 10, fill: "#71717A", fontFamily: "JetBrains Mono" }}
            tickFormatter={(v) => `$${Math.round(v)}`} minTickGap={30} stroke="#27272A" />
          <YAxis tick={{ fontSize: 10, fill: "#71717A", fontFamily: "JetBrains Mono" }}
            tickFormatter={(v) => `${v >= 0 ? "" : "-"}$${Math.abs(Math.round(v))}`} stroke="#27272A" width={48} />
          <ReferenceLine y={0} stroke="#3f3f46" strokeDasharray="3 3" />
          <ReferenceLine x={pos.strike} stroke="#3B82F6" strokeDasharray="4 4"
            label={{ value: "K", fill: "#3B82F6", fontSize: 10, position: "top" }} />
          <Tooltip
            contentStyle={{ background: "#121214", border: "1px solid #27272A", borderRadius: 6, fontFamily: "JetBrains Mono", fontSize: 12 }}
            labelStyle={{ color: "#A1A1AA" }}
            formatter={(v) => [`$${v}`, "P/L @ exp"]} labelFormatter={(v) => `Price $${v}`} />
          <Line type="monotone" dataKey="pl" stroke="#10B981" strokeWidth={2} dot={false} />
          <ReferenceDot x={data.reduce((a, b) => Math.abs(b.price - pos.current_underlying) < Math.abs(a.price - pos.current_underlying) ? b : a).price}
            y={nowPL} r={4} fill="#F59E0B" stroke="#09090B" strokeWidth={2} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
