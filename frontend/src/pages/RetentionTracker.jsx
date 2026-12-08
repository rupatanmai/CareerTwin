import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Clock, AlertTriangle, RotateCcw } from "lucide-react";
import { apiClient } from "../api/client.js";
import StatCard from "../components/StatCard.jsx";
import LoadingSpinner from "../components/LoadingSpinner.jsx";

export default function RetentionTracker({ studentId = 1, onDataUpdated }) {
  const [items, setItems] = useState([]);
  const [needsReviewCount, setNeedsReviewCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [reviewingId, setReviewingId] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadRetention = useCallback(
    async (showLoader = true) => {
      try {
        if (showLoader) setLoading(true);
        setError("");
        const data = await apiClient.getRetention(studentId);
        setItems(data.retention_items || []);
        setNeedsReviewCount(data.needs_review_count ?? 0);
      } catch (err) {
        setError(err.message || "Unable to load knowledge retention data.");
      } finally {
        if (showLoader) setLoading(false);
      }
    },
    [studentId]
  );

  useEffect(() => {
    loadRetention(true);
  }, [loadRetention]);

  async function handleCompleteReview(retentionId) {
    if (reviewingId !== null) return;
    try {
      setReviewingId(retentionId);
      setError("");
      setSuccess("");
      const res = await apiClient.reviewRetention(studentId, retentionId);
      if (!res.success) {
        throw new Error(res.message || "Unable to record topic review.");
      }
      setSuccess(res.message || "Topic review recorded successfully.");
      await loadRetention(false);
      if (onDataUpdated) onDataUpdated();
    } catch (err) {
      setError(err.message || "Failed to record retention review.");
    } finally {
      setReviewingId(null);
    }
  }

  if (loading) {
    return <LoadingSpinner label="Loading Knowledge Retention Tracker..." />;
  }

  const today = new Date().toISOString().slice(0, 10);
  const totalTracked = items.length;

  const isDueItem = (item) =>
    Boolean(item.is_due) ||
    Number(item.memory_strength) < 75 ||
    (item.next_review_date && item.next_review_date <= today);

  const dueItems = items.filter(isDueItem);
  const retainedCount = items.filter((item) => !isDueItem(item)).length;
  const averageStrength =
    totalTracked > 0
      ? Math.round(
          items.reduce((sum, i) => sum + Number(i.memory_strength || 0), 0) /
            totalTracked
        )
      : 0;

  function getStrengthBadge(item) {
    const strength = Number(item.memory_strength || 0);
    if (strength < 60) {
      return {
        label: "Low Strength — Urgent Review",
        classes: "border-red-800/60 bg-red-950/40 text-red-300",
        barColor: "bg-red-500",
      };
    }
    if (isDueItem(item)) {
      return {
        label: "Revision Due",
        classes: "border-amber-800/60 bg-amber-950/40 text-amber-300",
        barColor: "bg-amber-500",
      };
    }
    return {
      label: "Retained",
      classes: "border-emerald-800/60 bg-emerald-950/40 text-emerald-300",
      barColor: "bg-emerald-500",
    };
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">
            Knowledge Retention Tracker
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Spaced-repetition memory strength tracker (1, 3, 7, 14, and 30-day
            intervals) synced with Learner Behaviour Analysis.
          </p>
        </div>
        <button
          type="button"
          onClick={() => loadRetention(false)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-2 text-xs text-indigo-300 hover:bg-slate-800"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          Refresh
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

      {/* 4 Dashboard Statistics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Total Topics Tracked"
          value={totalTracked}
          subtitle="Active spaced-repetition topics"
          accent="indigo"
        />
        <StatCard
          title="Topics Retained"
          value={retainedCount}
          subtitle="Memory >= 75% & on schedule"
          accent="emerald"
        />
        <StatCard
          title="Topics Due for Revision"
          value={needsReviewCount}
          subtitle="Memory < 75% or due today"
          accent="amber"
        />
        <StatCard
          title="Average Memory Strength"
          value={`${averageStrength}%`}
          subtitle="Across tracked concepts"
          accent="cyan"
        />
      </div>

      {/* Overall Learning Retention */}
      <div className="rounded-xl border border-indigo-500/30 bg-slate-900/70 p-5">
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-base font-semibold text-white">
            Overall Learning Retention
          </h3>
          <span className="text-sm font-bold text-indigo-300">
            {averageStrength}%
          </span>
        </div>
        <div className="h-3 w-full overflow-hidden rounded-full bg-slate-800">
          <div
            className="h-full rounded-full bg-indigo-500 transition-all duration-500"
            style={{ width: `${Math.min(100, Math.max(0, averageStrength))}%` }}
          />
        </div>
        <p className="text-xs text-slate-400 mt-2">
          Each completed review boosts memory strength by +10% (up to 100%) and
          advances your next spaced-repetition interval.
        </p>
      </div>

      {/* Topics Due for Revision */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <div className="flex items-center gap-2">
          <Clock className="w-5 h-5 text-amber-400" />
          <h3 className="text-lg font-semibold text-white">
            Topics Due for Revision ({dueItems.length})
          </h3>
        </div>

        {dueItems.length === 0 ? (
          <div className="rounded-lg border border-emerald-800/50 bg-emerald-950/20 p-4 text-sm text-emerald-300">
            All tracked topics are retained and up to date! No revisions due right now.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {dueItems.map((item) => {
              const badge = getStrengthBadge(item);
              return (
                <div
                  key={item.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h4 className="font-semibold text-white">
                        {item.topic_name}
                      </h4>
                      <p className="text-xs text-slate-400 mt-0.5">
                        Repetitions: {item.repetition_count} • Last reviewed:{" "}
                        {item.last_reviewed_at
                          ? String(item.last_reviewed_at).slice(0, 10)
                          : "N/A"}
                      </p>
                    </div>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${badge.classes}`}
                    >
                      {badge.label}
                    </span>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-400">Memory Strength</span>
                      <span className="font-semibold text-white">
                        {item.memory_strength}%
                      </span>
                    </div>
                    <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${badge.barColor}`}
                        style={{
                          width: `${Math.min(
                            100,
                            Math.max(0, Number(item.memory_strength) || 0)
                          )}%`,
                        }}
                      />
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <span className="text-xs text-slate-400">
                      Next Review: {item.next_review_date}
                    </span>
                    <button
                      type="button"
                      disabled={reviewingId !== null}
                      onClick={() => handleCompleteReview(item.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {reviewingId === item.id
                        ? "Recording..."
                        : "Mark Review Completed"}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* All Tracked Topics */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <h3 className="text-lg font-semibold text-white">
          All Tracked Topics ({items.length})
        </h3>

        {items.length === 0 ? (
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400">
            No topics tracked yet. Complete a Practical Skill Assessment to
            start spaced-repetition tracking automatically.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {items.map((item) => {
              const badge = getStrengthBadge(item);
              return (
                <div
                  key={item.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="font-semibold text-white text-sm">
                      {item.topic_name}
                    </h4>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${badge.classes}`}
                    >
                      {badge.label}
                    </span>
                  </div>

                  <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${badge.barColor}`}
                      style={{
                        width: `${Math.min(
                          100,
                          Math.max(0, Number(item.memory_strength) || 0)
                        )}%`,
                      }}
                    />
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-xs text-slate-400">
                    <div>
                      <p className="text-[11px] text-slate-500">Strength</p>
                      <p className="font-semibold text-slate-200">
                        {item.memory_strength}%
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-slate-500">Reps</p>
                      <p className="font-semibold text-slate-200">
                        {item.repetition_count}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-slate-500">Next Date</p>
                      <p className="font-semibold text-slate-200">
                        {item.next_review_date}
                      </p>
                    </div>
                  </div>

                  <button
                    type="button"
                    disabled={reviewingId !== null}
                    onClick={() => handleCompleteReview(item.id)}
                    className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-indigo-300 hover:bg-slate-800 disabled:opacity-50"
                  >
                    {reviewingId === item.id
                      ? "Recording Review..."
                      : "Record Quick Review (+10%)"}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
