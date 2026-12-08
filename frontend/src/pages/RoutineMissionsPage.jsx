import React, { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  CheckCircle2,
  Flame,
  Sparkles,
  Trophy,
  Clock,
  PlusCircle,
} from "lucide-react";
import { apiClient } from "../api/client.js";
import LoadingSpinner from "../components/LoadingSpinner.jsx";
import StatCard from "../components/StatCard.jsx";

export default function RoutineMissionsPage({ studentId = 1, onDataUpdated }) {
  const [routine, setRoutine] = useState({ tasks: [], pending_count: 0, completed_count: 0 });
  const [missionsData, setMissionsData] = useState({
    missions: [],
    total_xp: 0,
    current_streak: 0,
    achievements: [],
    motivation_message: "",
  });
  const [consistency, setConsistency] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [sessionMinutes, setSessionMinutes] = useState(30);
  const [focusRating, setFocusRating] = useState(4);
  const [sessionNotes, setSessionNotes] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadAll = useCallback(
    async (showLoader = true) => {
      try {
        if (showLoader) setLoading(true);
        setError("");
        const [rData, mData, cData] = await Promise.all([
          apiClient.getRoutine(studentId),
          apiClient.getMissions(studentId),
          apiClient.getConsistency(studentId),
        ]);
        setRoutine(rData);
        setMissionsData(mData);
        setConsistency(cData);
      } catch (err) {
        setError(err.message || "Unable to load routine and missions.");
      } finally {
        if (showLoader) setLoading(false);
      }
    },
    [studentId]
  );

  useEffect(() => {
    loadAll(true);
  }, [loadAll]);

  async function handleGenerateRoutine() {
    try {
      setBusyId("generate-routine");
      setError("");
      setSuccess("");
      const res = await apiClient.generateRoutine(studentId);
      setSuccess(res.message || "Adaptive routine updated.");
      await loadAll(false);
      if (onDataUpdated) onDataUpdated();
    } catch (err) {
      setError(err.message || "Failed to generate adaptive routine.");
    } finally {
      setBusyId("");
    }
  }

  async function handleCompleteTask(taskId) {
    try {
      setBusyId(`task-${taskId}`);
      setError("");
      setSuccess("");
      const res = await apiClient.completeRoutineTask(studentId, taskId);
      setSuccess(res.message || "Task marked as completed.");
      await loadAll(false);
      if (onDataUpdated) onDataUpdated();
    } catch (err) {
      setError(err.message || "Unable to complete task.");
    } finally {
      setBusyId("");
    }
  }

  async function handleCompleteMission(missionId) {
    try {
      setBusyId(`mission-${missionId}`);
      setError("");
      setSuccess("");
      const res = await apiClient.completeMission(studentId, missionId);
      apiClient
        .updatePresenceActivity("missions", "Completing Daily Missions")
        .catch(() => {});
      setSuccess(res.message || "Mission completed!");
      await loadAll(false);
      if (onDataUpdated) onDataUpdated();
    } catch (err) {
      setError(err.message || "Unable to complete mission.");
    } finally {
      setBusyId("");
    }
  }

  async function handleLogStudySession(e) {
    e.preventDefault();
    const mins = Number(sessionMinutes);
    if (!Number.isFinite(mins) || mins < 5 || mins > 600) {
      setError("Study duration must be between 5 and 600 minutes.");
      return;
    }
    try {
      setBusyId("log-session");
      setError("");
      setSuccess("");
      const res = await apiClient.logStudySession(studentId, {
        minutes_studied: Math.round(mins),
        focus_rating: Number(focusRating),
        notes: sessionNotes,
      });
      setSuccess(res.message || "Study session logged.");
      setSessionNotes("");
      await loadAll(false);
      if (onDataUpdated) onDataUpdated();
    } catch (err) {
      setError(err.message || "Unable to log study session.");
    } finally {
      setBusyId("");
    }
  }

  if (loading) {
    return <LoadingSpinner label="Loading Routine, Missions & Consistency..." />;
  }

  const tasks = routine.tasks || [];
  const missions = missionsData.missions || [];
  const dailyTrend = consistency?.daily_trend || [];
  const weekly = consistency?.weekly_summary || {};
  const monthly = consistency?.monthly_summary || {};
  const missedDays = consistency?.missed_study_days || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">
            Adaptive Routine, Daily Missions & Consistency
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Personalized study schedule, task reminder history, XP missions, and
            real-time study consistency analytics.
          </p>
        </div>
        <button
          type="button"
          disabled={busyId === "generate-routine"}
          onClick={handleGenerateRoutine}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
        >
          <Sparkles className="w-4 h-4" />
          {busyId === "generate-routine"
            ? "Generating..."
            : "Generate / Refresh Routine"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-800 bg-red-950/40 p-3 text-sm text-red-300">
          {error}
        </div>
      )}
      {success && (
        <div className="rounded-lg border border-emerald-800 bg-emerald-950/40 p-3 text-sm text-emerald-300">
          {success}
        </div>
      )}

      {/* Consistency & Motivation Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Study Streak"
          value={`${consistency?.current_streak ?? 0} day(s)`}
          subtitle={`Daily Goal: ${consistency?.daily_goal_minutes ?? 60} mins`}
          accent="emerald"
        />
        <StatCard
          title="14-Day Consistency"
          value={`${consistency?.consistency_percentage ?? 0}%`}
          subtitle={`Weekly: ${weekly.active_days ?? 0}/7 active days`}
          accent="cyan"
        />
        <StatCard
          title="Monthly Study Time"
          value={`${monthly.minutes_studied ?? 0} min`}
          subtitle={`Avg Focus: ${monthly.average_focus_rating ?? 0}/5`}
          accent="indigo"
        />
        <StatCard
          title="Total Learner XP"
          value={`${missionsData.total_xp ?? 0} XP`}
          subtitle={`${missionsData.today_completed_count ?? 0}/${
            missionsData.today_total_count ?? 0
          } missions today`}
          accent="amber"
        />
      </div>

      {/* Motivational Banner & Achievements */}
      <div className="rounded-xl border border-indigo-500/30 bg-indigo-950/20 p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Flame className="w-5 h-5 text-amber-400 shrink-0" />
          <p className="text-sm text-indigo-100">
            {missionsData.motivation_message}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {(missionsData.achievements || []).map((badge, i) => (
            <span
              key={i}
              className="inline-flex items-center gap-1 rounded-full border border-amber-700/50 bg-amber-950/40 px-2.5 py-1 text-xs text-amber-300"
            >
              <Trophy className="w-3 h-3" />
              {badge}
            </span>
          ))}
        </div>
      </div>

      {/* Adaptive Learning Routine + Daily Missions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">
              Adaptive Learning Routine
            </h3>
            <span className="text-xs text-slate-400">
              {routine.completed_count} completed • {routine.pending_count} pending
            </span>
          </div>

          {tasks.length === 0 ? (
            <p className="text-sm text-slate-400">
              No routine tasks scheduled yet. Click "Generate / Refresh Routine" above.
            </p>
          ) : (
            <div className="space-y-3 max-h-[28rem] overflow-y-auto pr-1">
              {tasks.map((task) => {
                const isDone = task.status === "completed";
                return (
                  <div
                    key={task.id}
                    className={`rounded-lg border p-3.5 space-y-2 ${
                      isDone
                        ? "border-emerald-900/50 bg-emerald-950/15"
                        : "border-slate-800 bg-slate-950/70"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="font-medium text-sm text-white">
                          {task.task_title}
                        </p>
                        <p className="text-xs text-slate-400 mt-0.5">
                          {task.topic_name} • {task.duration_min} min • Priority{" "}
                          {task.priority} • {task.scheduled_date}
                        </p>
                      </div>
                      {isDone ? (
                        <span className="shrink-0 rounded-full bg-emerald-950 px-2.5 py-1 text-[11px] text-emerald-300">
                          ✓ Completed
                        </span>
                      ) : (
                        <button
                          type="button"
                          disabled={busyId !== ""}
                          onClick={() => handleCompleteTask(task.id)}
                          className="shrink-0 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                        >
                          {busyId === `task-${task.id}`
                            ? "Saving..."
                            : "Mark Complete"}
                        </button>
                      )}
                    </div>
                    {task.reason && (
                      <p className="text-xs text-slate-500">{task.reason}</p>
                    )}
                    {task.completed_at && (
                      <p className="text-[11px] text-emerald-400/80">
                        Completed at: {String(task.completed_at).slice(0, 19).replace("T", " ")}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Daily Missions */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">
              Daily Missions
            </h3>
            <span className="text-xs text-emerald-300">
              {missionsData.completed_count} total cleared
            </span>
          </div>

          <div className="space-y-3 max-h-[28rem] overflow-y-auto pr-1">
            {missions.map((mission) => {
              const isCompleted = Boolean(mission.completed);
              return (
                <div
                  key={mission.id}
                  className={`rounded-lg border p-3.5 flex items-center justify-between gap-3 ${
                    isCompleted
                      ? "border-emerald-900/50 bg-emerald-950/15"
                      : "border-slate-800 bg-slate-950/70"
                  }`}
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="font-medium text-sm text-white">
                        {mission.title}
                      </p>
                      <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[11px] text-amber-300">
                        +{mission.xp_reward} XP
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 mt-1">
                      {mission.description}
                    </p>
                    <p className="text-[11px] text-slate-500 mt-1">
                      {mission.mission_date} • {mission.difficulty}
                    </p>
                  </div>

                  {isCompleted ? (
                    <span className="shrink-0 inline-flex items-center gap-1 rounded-full bg-emerald-950 px-2.5 py-1 text-xs text-emerald-300">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Done
                    </span>
                  ) : (
                    <button
                      type="button"
                      disabled={busyId !== ""}
                      onClick={() => handleCompleteMission(mission.id)}
                      className="shrink-0 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                    >
                      {busyId === `mission-${mission.id}`
                        ? "Saving..."
                        : "Complete"}
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Consistency Chart + Log Study Session */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h3 className="text-base font-semibold text-white">
                14-Day Study Consistency Monitor
              </h3>
              <p className="text-xs text-slate-400">
                Missed days in last 7 days: {missedDays.length}
              </p>
            </div>
            <span className="inline-flex items-center gap-1 text-xs text-cyan-300">
              <Clock className="w-3.5 h-3.5" />
              Goal: {consistency?.daily_goal_minutes ?? 60} min/day
            </span>
          </div>

          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dailyTrend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="label" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    color: "#f8fafc",
                  }}
                />
                <Bar
                  dataKey="minutes_studied"
                  name="Minutes Studied"
                  fill="#06b6d4"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <form
          onSubmit={handleLogStudySession}
          className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4"
        >
          <h3 className="text-base font-semibold text-white">
            Log Study Session
          </h3>
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Duration (minutes)
            </label>
            <input
              type="number"
              min={5}
              max={600}
              value={sessionMinutes}
              onChange={(e) => setSessionMinutes(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Focus Rating (1–5)
            </label>
            <select
              value={focusRating}
              onChange={(e) => setFocusRating(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-indigo-500"
            >
              {[5, 4, 3, 2, 1].map((n) => (
                <option key={n} value={n}>
                  {n} / 5
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Session Notes (optional)
            </label>
            <input
              type="text"
              value={sessionNotes}
              onChange={(e) => setSessionNotes(e.target.value)}
              placeholder="e.g. Practiced Flask APIs"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-indigo-500"
            />
          </div>
          <button
            type="submit"
            disabled={busyId === "log-session"}
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500 disabled:opacity-50"
          >
            <PlusCircle className="w-4 h-4" />
            {busyId === "log-session" ? "Logging..." : "Log Session"}
          </button>
        </form>
      </div>
    </div>
  );
}
