import React, { useEffect, useRef, useState, useCallback } from "react";
import { api } from "@/lib/api";
import { initAudio, playAlert } from "@/lib/sound";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Bell, Volume2, VolumeX, Loader2 } from "lucide-react";
import { toast } from "sonner";

export default function AlertsBar({ onAlerts }) {
  const [enabled, setEnabled] = useState(false);
  const [muted, setMuted] = useState(false);
  const [intervalMin, setIntervalMin] = useState("5");
  const [scanning, setScanning] = useState(false);
  const [active, setActive] = useState([]);
  const seen = useRef(new Set());
  const timer = useRef(null);

  const scan = useCallback(async (announce = true) => {
    setScanning(true);
    try {
      const { data } = await api.get("/alerts/scan");
      const triggered = data.triggered || [];
      setActive(triggered);
      onAlerts && onAlerts(triggered);
      if (announce) {
        triggered.forEach((a) => {
          const key = `${a.position_id}:${a.type}:${a.level}`;
          if (!seen.current.has(key)) {
            seen.current.add(key);
            if (!muted) playAlert(a.type === "sell" ? "up" : "down");
            toast[a.type === "sell" ? "info" : "success"](a.message, { duration: 8000 });
            if (window.Notification && Notification.permission === "granted") {
              new Notification(`OptionsDesk · ${a.ticker}`, { body: a.message });
            }
          }
        });
      }
    } catch (e) {
      /* silent */
    } finally {
      setScanning(false);
    }
  }, [muted, onAlerts]);

  useEffect(() => {
    if (!enabled) {
      if (timer.current) clearInterval(timer.current);
      return;
    }
    scan(true);
    timer.current = setInterval(() => scan(true), parseInt(intervalMin) * 60000);
    return () => timer.current && clearInterval(timer.current);
  }, [enabled, intervalMin, scan]);

  const toggleEnabled = (v) => {
    initAudio(); // unlock audio on user gesture
    if (v && window.Notification && Notification.permission === "default") Notification.requestPermission();
    setEnabled(v);
    if (!v) { setActive([]); onAlerts && onAlerts([]); }
  };

  const count = active.length;

  return (
    <Popover>
      <PopoverTrigger asChild>
        <button data-testid="alerts-bell-btn" className="relative text-zinc-400 hover:text-white transition-colors">
          <Bell className={`h-4 w-4 ${enabled ? "text-amber-400" : ""}`} />
          {count > 0 && (
            <span data-testid="alerts-count" className="absolute -top-1.5 -right-1.5 bg-red-500 text-white text-[9px] font-mono rounded-full h-4 min-w-4 px-1 flex items-center justify-center alert-pulse">
              {count}
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-72 bg-[#121214] border-zinc-800 text-white" data-testid="alerts-popover">
        <div className="flex items-center justify-between mb-3">
          <span className="font-mono text-xs uppercase tracking-[0.1em] text-zinc-400">Price Alerts</span>
          <button onClick={() => setMuted(!muted)} data-testid="mute-btn" className="text-zinc-500 hover:text-white transition-colors">
            {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4 text-emerald-400" />}
          </button>
        </div>

        <div className="flex items-center justify-between mb-3">
          <span className="text-sm text-zinc-300">Auto-scan</span>
          <Switch data-testid="autoscan-switch" checked={enabled} onCheckedChange={toggleEnabled} />
        </div>

        <div className="flex items-center justify-between mb-3">
          <span className="text-sm text-zinc-400">Every</span>
          <Select value={intervalMin} onValueChange={setIntervalMin}>
            <SelectTrigger className="h-8 w-28 bg-zinc-900 border-zinc-800 text-sm"><SelectValue /></SelectTrigger>
            <SelectContent className="bg-[#121214] border-zinc-800 text-white">
              <SelectItem value="1">1 min</SelectItem>
              <SelectItem value="5">5 min</SelectItem>
              <SelectItem value="15">15 min</SelectItem>
              <SelectItem value="30">30 min</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <Button data-testid="scan-now-btn" onClick={() => { initAudio(); scan(true); }} disabled={scanning}
          className="w-full h-8 bg-blue-600 hover:bg-blue-500 text-sm active:scale-[0.98] transition-transform">
          {scanning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Scan now"}
        </Button>

        <p className="text-[11px] text-zinc-600 mt-3 leading-relaxed">
          Watches your armed positions. Beeps + notifies when price hits your sell-calls or buy-back level. Enable alerts per position in Edit or via "Arm Alerts".
        </p>
      </PopoverContent>
    </Popover>
  );
}
