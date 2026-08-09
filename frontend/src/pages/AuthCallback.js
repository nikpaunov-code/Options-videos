import React, { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { LineChart } from "lucide-react";
import { toast } from "sonner";

export default function AuthCallback() {
  const navigate = useNavigate();
  const { finishAuth } = useAuth();
  const processed = useRef(false);

  useEffect(() => {
    if (processed.current) return;
    processed.current = true;

    const hash = window.location.hash || "";
    const sid = new URLSearchParams(hash.replace(/^#/, "")).get("session_id");
    // clear the fragment immediately
    window.history.replaceState(null, "", window.location.pathname);

    if (!sid) { navigate("/login", { replace: true }); return; }

    api.post("/auth/session", {}, { headers: { "X-Session-ID": sid } })
      .then(({ data }) => {
        finishAuth(data);
        toast.success(`Welcome, ${data.user.name || "trader"}`);
        navigate("/", { replace: true });
      })
      .catch(() => {
        toast.error("Google sign-in failed. Please try again.");
        navigate("/login", { replace: true });
      });
  }, [navigate, finishAuth]);

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-[#09090B] text-zinc-400">
      <LineChart className="h-8 w-8 text-emerald-400 animate-pulse mb-3" />
      <p className="font-mono text-sm">Signing you in…</p>
    </div>
  );
}
