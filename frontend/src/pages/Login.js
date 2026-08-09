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

          <button
            type="button"
            data-testid="google-signin-btn"
            onClick={() => { window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(window.location.origin + "/")}`; }}
            className="w-full flex items-center justify-center gap-3 h-11 rounded-md bg-white text-zinc-900 font-medium hover:bg-zinc-100 active:scale-[0.98] transition-all mb-5"
          >
            <svg className="h-5 w-5" viewBox="0 0 48 48" aria-hidden="true">
              <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3c-1.6 4.7-6.1 8-11.3 8-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.3-.4-3.5z"/>
              <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>
              <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.6 39.6 16.2 44 24 44z"/>
              <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.1-4.1 5.6l6.2 5.2C41.4 35.8 44 30.4 44 24c0-1.3-.1-2.3-.4-3.5z"/>
            </svg>
            Continue with Google
          </button>

          <div className="flex items-center gap-3 mb-5">
            <div className="h-px flex-1 bg-zinc-800" />
            <span className="text-[11px] font-mono text-zinc-600 uppercase tracking-wider">or email</span>
            <div className="h-px flex-1 bg-zinc-800" />
          </div>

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
