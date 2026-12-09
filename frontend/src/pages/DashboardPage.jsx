import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { RefreshCw } from "lucide-react";
import StatCard from "../components/StatCard.jsx";
import BehaviourBadge from "../components/BehaviourBadge.jsx";
import { apiClient } from "../api/client.js";

export default function DashboardPage({ behaviourData, onRefresh }) {
  const profile = behaviourData?.central_behaviour_profile;
  const student = profile?.student;
  const decisions = behaviourData?.coordinator_decisions || [];
  const topicEngagement = profile?.topic_engagement || [];
  const learningTrends = profile?.learning_trends || [];
  const improvementAreas = profile?.areas_requiring_improvement || [];
  const recommendations = profile?.personalized_recommendations || [];

  if (!profile) {
    return (
      <div className="rounded-xl border border-amber-800/60 bg-amber-950/20 p-6 text-sm text-amber-200">
        Unable to load Learner Behaviour Analysis from the backend (`{apiClient.socketOrigin || apiClient.baseUrl}`). Ensure the backend API server is running and click Refresh.
      </div>
    );
  }

  const taskStats = profile.task_stats || { total_tasks: 0, completed_tasks: 0 };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">
            Learner Behaviour Analysis Hub
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Central AI module tracking real assessments, study duration,
            consistency, mistakes, and retention for{" "}
            <span className="text-indigo-300 font-medium">{student?.name}</span>.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <BehaviourBadge
            label={profile.learning_pace}
            mode={profile.recommended_focus_mode}
          />
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-indigo-300 hover:bg-slate-800"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh
            </button>
          )}
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Overall Mastery"
          value={`${profile.overall_mastery}%`}
          subtitle={`${profile.assessment_attempts_count} assessment(s) logged`}
          accent="indigo"
        />
        <StatCard
          title="Study Consistency"
          value={`${profile.consistency_score}%`}
          subtitle={`Streak: ${student?.current_streak ?? 0} day(s) • ${profile.total_study_minutes} mins`}
          accent="emerald"
        />
        <StatCard
          title="Retention Health"
          value={`${profile.retention_health}%`}
          subtitle={`Pattern: ${profile.dominant_mistake_pattern}`}
          accent="cyan"
        />
        <StatCard
          title="Learning Activities"
          value={profile.total_learning_activities}
          subtitle={`${taskStats.completed_tasks}/${taskStats.total_tasks} tasks • ${student?.xp ?? 0} XP`}
          accent="amber"
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-base font-semibold text-white mb-1">
            Topic Engagement & Mastery (%)
          </h3>
          <p className="text-xs text-slate-400 mb-4">
            Average assessment performance per topic from SQLite records
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={topicEngagement.map((t) => ({
                  name: t.topic_name.split(" ")[0],
                  fullName: t.topic_name,
                  score: t.avg_score,
                }))}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    color: "#f8fafc",
                  }}
                />
                <Bar dataKey="score" name="Mastery %" fill="#6366f1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-base font-semibold text-white mb-1">
            7-Day Study Activity Trend
          </h3>
          <p className="text-xs text-slate-400 mb-4">
            Daily study minutes logged from routines and consistency sessions
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={learningTrends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="label" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    color: "#f8fafc",
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="minutes_studied"
                  name="Minutes Studied"
                  stroke="#10b981"
                  strokeWidth={2.5}
                  dot={{ r: 4 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Behaviour Summary, Coordinator Decisions & Improvement Areas */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-3">
          <h3 className="text-base font-semibold text-white">
            Agent Coordinator Insights
          </h3>
          <p className="text-sm text-slate-300">{profile.behaviour_summary}</p>
          {decisions.length > 0 && (
            <ul className="list-disc list-inside text-sm text-indigo-300 space-y-1">
              {decisions.map((decision, idx) => (
                <li key={idx}>{decision}</li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
          <div>
            <h3 className="text-base font-semibold text-white">
              Personalized Recommendations
            </h3>
            <ul className="mt-2 space-y-1.5 text-sm text-slate-300 list-disc list-inside">
              {recommendations.map((rec, i) => (
                <li key={i}>{rec}</li>
              ))}
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-amber-300">
              Areas Requiring Improvement
            </h4>
            {improvementAreas.length > 0 ? (
              <div className="mt-2 flex flex-wrap gap-2">
                {improvementAreas.map((area, i) => (
                  <span
                    key={i}
                    className="rounded-full border border-amber-800/60 bg-amber-950/30 px-3 py-1 text-xs text-amber-300"
                  >
                    {area}
                  </span>
                ))}
              </div>
            ) : (
              <p className="mt-1 text-xs text-emerald-300">
                No urgent weak topics or overdue retention gaps detected.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
