import React, { useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Sparkles, Loader2 } from "lucide-react";
import { toast } from "sonner";

function renderMarkdown(text) {
  // lightweight: headings (###) and paragraphs
  return text.split("\n").filter((l) => l.trim() !== "").map((line, i) => {
    if (line.startsWith("### ")) {
      return <h4 key={i} className="text-emerald-400 font-mono text-xs uppercase tracking-[0.1em] mt-4 mb-1 first:mt-0">{line.replace("### ", "")}</h4>;
    }
    const clean = line.replace(/\*\*(.*?)\*\*/g, "$1").replace(/^[-*]\s/, "• ");
    return <p key={i} className="text-sm text-zinc-300 leading-relaxed mb-2">{clean}</p>;
  });
}

export default function AIInsights({ position }) {
  const [loading, setLoading] = useState(false);
  const [insight, setInsight] = useState("");

  const generate = async () => {
    setLoading(true); setInsight("");
    try {
      const { data } = await api.post(`/positions/${position.id}/insights`);
      setInsight(data.insight);
    } catch (e) {
      toast.error("Could not generate AI insight");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="border border-blue-500/30 rounded-md bg-gradient-to-b from-blue-950/20 to-[#121214] p-4" data-testid="ai-insights-panel">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-blue-400" />
          <span className="font-mono text-xs uppercase tracking-[0.1em] text-blue-300">AI Strategy Insight</span>
        </div>
        <Button data-testid="generate-insight-btn" size="sm" onClick={generate} disabled={loading}
          className="h-7 bg-blue-600 hover:bg-blue-500 text-xs active:scale-[0.98] transition-transform">
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : insight ? "Regenerate" : "Analyze"}
        </Button>
      </div>
      {loading && <p className="text-sm text-zinc-500 animate-pulse">Reading the tape…</p>}
      {!loading && !insight && (
        <p className="text-sm text-zinc-500">Get a plain-English plan: whether to buy back, roll, hold, or sell again.</p>
      )}
      {!loading && insight && <div data-testid="insight-text">{renderMarkdown(insight)}</div>}
    </div>
  );
}
