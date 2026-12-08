import React from "react";
import { Wifi, WifiOff } from "lucide-react";

export function ConnectionStatusBadge({ connected = false }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
        connected
          ? "border-emerald-800/70 bg-emerald-950/40 text-emerald-300"
          : "border-amber-800/70 bg-amber-950/40 text-amber-300"
      }`}
    >
      {connected ? (
        <Wifi className="w-3 h-3" />
      ) : (
        <WifiOff className="w-3 h-3" />
      )}
      {connected ? "Live" : "Syncing"}
    </span>
  );
}

export default function ActivityIndicator({ status = "online" }) {
  if (status === "online") {
    return (
      <span className="relative flex h-2.5 w-2.5 shrink-0" title="Online">
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
        <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-400" />
      </span>
    );
  }
  if (status === "away") {
    return (
      <span
        className="inline-flex h-2.5 w-2.5 shrink-0 rounded-full bg-amber-400"
        title="Away"
      />
    );
  }
  return (
    <span
      className="inline-flex h-2.5 w-2.5 shrink-0 rounded-full bg-slate-500"
      title="Recently Active"
    />
  );
}
