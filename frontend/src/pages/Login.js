import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, formatApiErrorDetail } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LineChart, TrendingUp } from "lucide-react";
import { toast } from "sonner";

export default function Login() {
  const { finishAuth } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError(""); setLoading(true);
    try {
      const path = mode === "login" ? "/auth/login" : "/auth/register";
      const payload = mode === "login" ? { email, password } : { email, password, name: name || "Trader" };
      const { data } = await api.post(path, payload);
      finishAuth(data);
      toast.success(mode === "login" ? "Welcome back" : "Account created");
      navigate("/");
    } catch (e) {
      setError(formatApiErrorDetail(e.response?.data?.detail) || e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#09090B] text-white flex flex-col lg:flex-row">
      {/* left brand panel */}
      <div className="hidden lg:flex lg:w-1/2 relative border-r border-zinc-800 grid-bg items-center justify-center p-12 overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-transparent via-transparent to-blue-950/30" />
        <div className="relative z-10 max-w-md">
          <div className="flex items-center gap-2 mb-8">
            <LineChart className="h-6 w-6 text-emerald-400" strokeWidth={2.2} />
            <span className="font-mono text-lg tracking-tight font-semibold">OPTIONS<span className="text-emerald-400">DESK</span></span>
          </div>
          <h1 className="text-4xl tracking-tighter font-medium leading-tight mb-4">
            Know exactly when to buy back and sell again.
          </h1>
          <p className="text-sm text-zinc-400 leading-relaxed mb-8">
            A terminal for options traders. Track covered calls and long options, read the moneyness at a glance, and get precise buy-back &amp; roll signals with plain-English AI guidance.
          </p>
          <div className="grid grid-cols-3 gap-3 font-mono text-xs">
            {[["ITM","real-time moneyness"],["P/L","live profit tracking"],["AI","roll & sell-again plan"]].map(([k,v]) => (
              <div key={k} className="border border-zinc-800 rounded-md p-3 bg-[#121214]">
                <div className="text-emerald-400 text-lg font-medium">{k}</div>
                <div className="text-zinc-500 mt-1 leading-snug">{v}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* form */}
      <div className="flex-1 flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm fade-up" data-testid="auth-form">
          <div className="flex items-center gap-2 mb-8 lg:hidden">
            <TrendingUp className="h-5 w-5 text-emerald-400" />
            <span className="font-mono font-semibold">OPTIONS<span className="text-emerald-400">DESK</span></span>
          </div>
          <h2 className="text-2xl tracking-tight font-medium mb-1">
            {mode === "login" ? "Sign in" : "Create account"}
          </h2>
          <p className="text-sm text-zinc-500 mb-6">
            {mode === "login" ? "Access your options terminal." : "Start tracking your positions."}
          </p>

          {mode === "register" && (
            <div className="mb-4">
              <Label className="text-xs text-zinc-400">Name</Label>
              <Input data-testid="name-input" value={name} onChange={(e) => setName(e.target.value)}
                placeholder="Jane Trader" className="mt-1 bg-zinc-900 border-zinc-800 focus-visible:ring-blue-500" />
            </div>
          )}
          <div className="mb-4">
            <Label className="text-xs text-zinc-400">Email</Label>
            <Input data-testid="email-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)}
              placeholder="you@email.com" required className="mt-1 bg-zinc-900 border-zinc-800 focus-visible:ring-blue-500" />
          </div>
          <div className="mb-2">
            <Label className="text-xs text-zinc-400">Password</Label>
            <Input data-testid="password-input" type="password" value={password} onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••" required className="mt-1 bg-zinc-900 border-zinc-800 focus-visible:ring-blue-500" />
          </div>

          {error && <p data-testid="auth-error" className="text-sm text-red-400 mt-3 mb-1">{error}</p>}

          <Button data-testid="auth-submit-btn" type="submit" disabled={loading}
            className="w-full mt-4 bg-blue-600 hover:bg-blue-500 text-white font-medium active:scale-[0.98] transition-transform">
            {loading ? "…" : mode === "login" ? "Sign in" : "Create account"}
          </Button>

          <button type="button" data-testid="toggle-mode-btn"
            onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}
            className="w-full text-center text-sm text-zinc-500 hover:text-zinc-300 mt-4 transition-colors">
            {mode === "login" ? "Need an account? Register" : "Have an account? Sign in"}
          </button>

          <div className="mt-6 text-center font-mono text-[11px] text-zinc-600 border border-zinc-800 rounded-md p-2">
            demo · admin@optionsdesk.com / admin123
          </div>
        </form>
      </div>
    </div>
  );
}
