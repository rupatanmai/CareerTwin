import React from "react";

export default function BehaviourBadge({ label = "Steady", mode = "Balanced" }) {
  return (
    <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/40 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-300">
      <span>Pace: {label}</span>
      <span className="text-slate-500">•</span>
      <span>Mode: {mode}</span>
    </div>
  );
}
