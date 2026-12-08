import React from "react";

export default function StatCard({ title, value, subtitle, accent = "indigo" }) {
  const accentMap = {
    indigo: "text-indigo-400 border-indigo-500/30",
    emerald: "text-emerald-400 border-emerald-500/30",
    amber: "text-amber-400 border-amber-500/30",
    cyan: "text-cyan-400 border-cyan-500/30",
  };

  return (
    <div
      className={`rounded-xl border bg-slate-900/70 p-4 ${
        accentMap[accent] || accentMap.indigo
      }`}
    >
      <p className="text-xs uppercase tracking-wider text-slate-400">{title}</p>
      <p className="text-2xl font-bold mt-1">{value}</p>
      {subtitle && <p className="text-xs text-slate-400 mt-1">{subtitle}</p>}
    </div>
  );
}
