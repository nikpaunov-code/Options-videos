import React from "react";
import { Info } from "lucide-react";

export function ModelDisclaimer() {
  return (
    <div className="flex items-start gap-2 border border-zinc-800 rounded-md bg-[#09090B] px-3 py-2 mt-2" data-testid="model-disclaimer">
      <Info className="h-3.5 w-3.5 text-zinc-600 mt-0.5 shrink-0" />
      <p className="text-[11px] leading-relaxed text-zinc-500">
        The projections shown are hypothetical and based on assumptions selected by the user (e.g., rate of return, time horizon, contribution amounts). They do not reflect actual investment results and are not a guarantee of future performance. Past performance is not indicative of future results. This output should not be relied upon as the sole basis for any investment decision.
      </p>
    </div>
  );
}

export function StandardDisclaimer() {
  return (
    <footer className="border-t border-zinc-900 mt-10" data-testid="standard-disclaimer">
      <div className="w-full max-w-[1600px] mx-auto px-4 md:px-6 lg:px-8 py-6">
        <p className="text-[11px] leading-relaxed text-zinc-600 max-w-4xl">
          This material is for informational and illustrative purposes only and does not constitute investment, legal, or tax advice. Any projections, models, or hypothetical scenarios presented are based on assumptions that may not reflect actual market conditions, and actual results may differ materially. This is not an offer to buy or sell any security. Please consult with a qualified financial advisor before making any investment decisions. Bogatti X LLC is not responsible for decisions made based on the output of this tool.
        </p>
      </div>
    </footer>
  );
}
