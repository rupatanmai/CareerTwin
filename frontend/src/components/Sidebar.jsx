import React, { useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Brain,
  CalendarCheck,
  ClipboardCheck,
  RotateCcw,
  MessageSquareText,
  Briefcase,
  Compass,
  UserPlus,
  LogOut,
  Menu,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Behaviour Hub", icon: Brain },
  { to: "/routine", label: "Routine & Missions", icon: CalendarCheck },
  { to: "/assessments", label: "Assessments & Weaknesses", icon: ClipboardCheck },
  { to: "/retention", label: "Retention Tracker", icon: RotateCcw },
  { to: "/companion", label: "AI Companion", icon: MessageSquareText },
  { to: "/career", label: "Career & Placement", icon: Briefcase },
  { to: "/career/roadmap", label: "Career Roadmap", icon: Compass },
  { to: "/setup", label: "Student Setup", icon: UserPlus },
];

export default function Sidebar({ apiConnected, activeStudent, onLogout }) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navContent = (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-indigo-400 tracking-tight">
              CareerTwin
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Agentic AI Adaptive Learning
            </p>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="md:hidden rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {activeStudent && (
          <div className="mb-5 rounded-xl border border-slate-800 bg-slate-950/70 p-3">
            <p className="text-xs font-semibold text-white truncate">
              {activeStudent.name}
            </p>
            <p className="text-xs text-indigo-300 truncate mt-0.5">
              {activeStudent.target_role}
            </p>
            <p className="text-[11px] text-slate-400 mt-1">
              {activeStudent.xp ?? 0} XP • {activeStudent.current_streak ?? 0}d streak
            </p>
          </div>
        )}

        <nav className="space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/" || item.to === "/career"}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                    isActive
                      ? "bg-indigo-600 text-white shadow-sm"
                      : "text-slate-300 hover:bg-slate-800 hover:text-white"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="text-left truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="pt-4 border-t border-slate-800 space-y-3 text-xs">
        <div className="flex items-center gap-2">
          <span
            className={`w-2.5 h-2.5 rounded-full ${
              apiConnected ? "bg-emerald-400" : "bg-amber-400"
            }`}
          />
          <span className="text-slate-300">
            {apiConnected
              ? "Backend API Connected (:5000)"
              : "Backend Offline (:5000)"}
          </span>
        </div>

        {onLogout && (
          <button
            type="button"
            onClick={() => {
              setMobileOpen(false);
              onLogout();
            }}
            className="w-full flex items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800 hover:text-white transition"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        )}
      </div>
    </div>
  );

  return (
    <>
      <div className="md:hidden fixed top-0 inset-x-0 z-30 flex items-center justify-between border-b border-slate-800 bg-slate-900/95 px-4 py-3 backdrop-blur">
        <div>
          <span className="text-lg font-bold text-indigo-400">CareerTwin</span>
          {activeStudent && (
            <span className="ml-2 text-xs text-slate-400">
              • {activeStudent.name}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="rounded-lg border border-slate-700 p-2 text-slate-200 hover:bg-slate-800"
          aria-label="Open navigation"
        >
          <Menu className="w-5 h-5" />
        </button>
      </div>

      {mobileOpen && (
        <div className="md:hidden fixed inset-0 z-40 flex">
          <div
            className="fixed inset-0 bg-black/60"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-50 w-72 bg-slate-900 border-r border-slate-800 p-5">
            {navContent}
          </aside>
        </div>
      )}

      <aside className="hidden md:flex w-64 shrink-0 border-r border-slate-800 bg-slate-900/80 p-5 flex-col">
        {navContent}
      </aside>
    </>
  );
}
