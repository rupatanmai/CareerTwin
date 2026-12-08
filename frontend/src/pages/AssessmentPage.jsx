
import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client.js";

export default function AssessmentPage({ studentId = 1, onDataUpdated }) {
  const [assessments, setAssessments] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [weaknesses, setWeaknesses] = useState(null);

  const [selectedAssessment, setSelectedAssessment] = useState(null);
  const [answer, setAnswer] = useState("");
  const [startTime, setStartTime] = useState(null);

  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  // ------------------------------------------
  // LOAD ASSESSMENTS, HISTORY AND WEAKNESSES
  // ------------------------------------------

  async function loadData(showLoading = true) {
    try {
      if (showLoading) setLoading(true);

      setError("");

      const [assessmentData, attemptData, weaknessData] =
        await Promise.all([
          apiClient.getAssessments(),
          apiClient.getAssessmentAttempts(studentId),
          apiClient.getWeaknesses(studentId),
        ]);

      setAssessments(assessmentData.assessments || []);
      setAttempts(attemptData.attempts || []);
      setWeaknesses(weaknessData || {});
    } catch (err) {
      setError(err.message || "Unable to load assessment data.");
    } finally {
      if (showLoading) setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, [studentId]);

  // ------------------------------------------
  // START ASSESSMENT
  // ------------------------------------------

  function startAssessment(assessment) {
    setSelectedAssessment(assessment);
    setAnswer("");
    setResult(null);
    setStartTime(Date.now());
    setError("");
  }

  // ------------------------------------------
  // CANCEL ASSESSMENT
  // ------------------------------------------

  function cancelAssessment() {
    setSelectedAssessment(null);
    setAnswer("");
    setResult(null);
    setStartTime(null);
    setError("");
  }

  // ------------------------------------------
  // SUBMIT ASSESSMENT
  // ------------------------------------------

  async function submitAnswer() {
    if (!answer.trim()) {
      setError("Please enter your answer before submitting.");
      return;
    }

    try {
      setSubmitting(true);
      setError("");

      const timeTaken = Math.max(
        0,
        Math.floor((Date.now() - startTime) / 1000)
      );

      const response = await apiClient.submitAssessment(
        selectedAssessment.id,
        {
          student_id: studentId,
          answer: answer.trim(),
          time_taken_sec: timeTaken,
        }
      );

      // Save the complete AI evaluation.
      setResult(response);

      setSelectedAssessment(null);
      setAnswer("");
      setStartTime(null);

      // Refresh dashboard without hiding the page.
      await loadData(false);
      if (onDataUpdated) onDataUpdated();

    } catch (err) {
      setError(err.message || "Assessment submission failed.");
    } finally {
      setSubmitting(false);
    }
  }

  // ------------------------------------------
  // SAFE RESULT EXTRACTION
  // ------------------------------------------

  const feedback =
    result?.feedback ||
    result?.result?.feedback ||
    {};

  const rawScore =
    feedback.score ??
    result?.score ??
    result?.result?.score ??
    0;

  const assessmentScore = Number(rawScore) || 0;

  const matchedConcepts =
    feedback.matched_concepts || [];

  const missingConcepts =
    feedback.missing_concepts || [];

  const learnerMastery =
    result?.learner_mastery ??
    result?.result?.learner_mastery;

  // ------------------------------------------
  // WEAKNESS DATA
  // ------------------------------------------

  const weaknessLogs =
    weaknesses?.weakness_logs || [];

  const resolvedMistakes =
    weaknesses?.resolved_mistakes ||
    weaknessLogs.filter(
      (mistake) => Number(mistake.resolved) === 1
    );

  const unresolvedMistakes =
    weaknesses?.unresolved_mistakes ||
    weaknessLogs.filter(
      (mistake) => Number(mistake.resolved) === 0
    );

  const weakTopics =
    weaknesses?.weak_topics || [];

  const historicalCount =
    weaknesses?.historical_mistake_count ??
    weaknessLogs.length;

  const resolvedCount =
    weaknesses?.resolved_count ??
    resolvedMistakes.length;

  const unresolvedCount =
    weaknesses?.unresolved_count ??
    unresolvedMistakes.length;

  const weakTopicNames =
    weaknesses?.weak_topic_names || [];

  // ------------------------------------------
  // HELPER FUNCTIONS
  // ------------------------------------------

  function formatScore(score) {
    const value = Number(score) || 0;
    return `${value.toFixed(value % 1 === 0 ? 0 : 2)}%`;
  }

  function getMistakeLabel(mistake) {
    return (
      mistake.mistake_detail ||
      mistake.mistake_type ||
      mistake.topic_name ||
      "Recorded mistake"
    );
  }

  function getSeverityClass(severity) {
    switch ((severity || "").toLowerCase()) {
      case "high":
        return "bg-red-950 text-red-300";

      case "medium":
        return "bg-amber-950 text-amber-300";

      case "low":
        return "bg-blue-950 text-blue-300";

      default:
        return "bg-slate-800 text-slate-300";
    }
  }

  // ------------------------------------------
  // LOADING SCREEN
  // ------------------------------------------

  if (loading) {
    return (
      <div className="flex min-h-40 items-center justify-center text-slate-300">
        Loading practical assessments...
      </div>
    );
  }

  // ------------------------------------------
  // MAIN PAGE
  // ------------------------------------------

  return (
    <div className="space-y-6">

      {/* PAGE HEADER */}

      <div>
        <h2 className="text-2xl font-bold text-white">
          Practical Skill Assessment
        </h2>

        <p className="mt-1 text-sm text-slate-400">
          Test your skills, receive feedback, and identify topics
          that need improvement.
        </p>
      </div>

      {/* ERROR MESSAGE */}

      {error && (
        <div className="rounded-lg border border-red-800 bg-red-950/40 p-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {/* ====================================== */}
      {/* ASSESSMENT RESULT */}
      {/* ====================================== */}

      {result && (
        <div className="space-y-5 rounded-xl border border-emerald-700 bg-emerald-950/30 p-5">

          <h3 className="text-lg font-semibold text-emerald-300">
            Assessment Result
          </h3>

          {/* SCORE */}

          <div>
            <p className="text-4xl font-bold text-white">
              {formatScore(assessmentScore)}
            </p>

            <p className="mt-1 text-xs text-slate-400">
              AI Evaluation Score
            </p>
          </div>

          {/* AI FEEDBACK */}

          <div className="rounded-lg bg-slate-900/70 p-4">
            <h4 className="mb-2 font-semibold text-white">
              AI Feedback
            </h4>

            <p className="text-sm leading-6 text-slate-300">
              {feedback.message ||
                result.message ||
                "Your answer has been evaluated."}
            </p>
          </div>

          {/* MATCHED CONCEPTS */}

          <div>
            <h4 className="mb-3 font-semibold text-emerald-300">
              Matched Concepts
            </h4>

            {matchedConcepts.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {matchedConcepts.map((concept, index) => (
                  <span
                    key={index}
                    className="rounded-full bg-emerald-950 px-3 py-2 text-xs text-emerald-300"
                  >
                    ✓ {concept}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-400">
                No matched concepts provided.
              </p>
            )}
          </div>

          {/* MISSING CONCEPTS */}

          <div>
            <h4 className="mb-3 font-semibold text-amber-300">
              Concepts to Improve
            </h4>

            {missingConcepts.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {missingConcepts.map((concept, index) => (
                  <span
                    key={index}
                    className="rounded-full bg-amber-950 px-3 py-2 text-xs text-amber-300"
                  >
                    • {concept}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-sm text-emerald-300">
                Excellent! No missing concepts detected.
              </p>
            )}
          </div>

          {/* LEARNER MASTERY */}

          {learnerMastery !== undefined && (
            <div className="rounded-lg bg-slate-900/70 p-4">

              <div className="flex justify-between gap-3">
                <h4 className="font-semibold text-white">
                  Learner Mastery
                </h4>

                <span className="font-bold text-indigo-300">
                  {formatScore(learnerMastery)}
                </span>
              </div>

              <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-700">
                <div
                  className="h-full rounded-full bg-indigo-500 transition-all duration-500"
                  style={{
                    width: `${Math.min(
                      100,
                      Math.max(0, Number(learnerMastery) || 0)
                    )}%`,
                  }}
                />
              </div>
            </div>
          )}

          {/* UPDATED MISTAKE COUNT */}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-slate-400">
              Unresolved Mistakes: {unresolvedCount}
            </p>

            <span className="rounded-full bg-emerald-950 px-3 py-1 text-xs text-emerald-300">
              {resolvedCount} Mistakes Resolved
            </span>
          </div>

          {/* CONTINUE */}

          <button
            onClick={() => setResult(null)}
            className="rounded-lg bg-emerald-700 px-5 py-2 text-sm font-medium text-white hover:bg-emerald-600"
          >
            Continue
          </button>

        </div>
      )}

      {/* ====================================== */}
      {/* ASSESSMENT FORM */}
      {/* ====================================== */}

      {selectedAssessment ? (

        <div className="space-y-4 rounded-xl border border-indigo-700 bg-slate-900 p-5">

          <div className="flex flex-wrap justify-between gap-2">

            <h3 className="text-lg font-semibold text-white">
              {selectedAssessment.title}
            </h3>

            <span className="rounded-full bg-indigo-950 px-3 py-1 text-xs text-indigo-300">
              {selectedAssessment.difficulty}
            </span>

          </div>

          <p className="text-sm text-slate-400">
            Topic: {selectedAssessment.topic_name || "General"}
          </p>

          <div className="rounded-lg bg-slate-800 p-4">
            <p className="whitespace-pre-wrap text-sm leading-7 text-slate-200">
              {selectedAssessment.prompt}
            </p>
          </div>

          <label className="block text-sm font-medium text-slate-200">
            Your Answer
          </label>

          <textarea
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            rows={9}
            placeholder="Write your solution or explanation here..."
            className="w-full rounded-lg border border-slate-700 bg-slate-950 p-4 text-sm text-white outline-none focus:border-indigo-500"
          />

          <div className="flex flex-wrap gap-3">

            <button
              onClick={submitAnswer}
              disabled={submitting}
              className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              {submitting ? "Evaluating..." : "Submit Answer"}
            </button>

            <button
              onClick={cancelAssessment}
              disabled={submitting}
              className="rounded-lg border border-slate-700 px-5 py-2.5 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
            >
              Cancel
            </button>

          </div>

        </div>

      ) : (

        /* ====================================== */
        /* AVAILABLE ASSESSMENTS */
        /* ====================================== */

        <div className="space-y-4">

          <h3 className="text-lg font-semibold text-white">
            Available Assessments
          </h3>

          {assessments.length === 0 ? (

            <p className="text-sm text-slate-400">
              No assessments are currently available.
            </p>

          ) : (

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">

              {assessments.map((assessment) => (

                <div
                  key={assessment.id}
                  className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/70 p-5"
                >

                  <div className="flex justify-between gap-3">

                    <h4 className="font-semibold text-white">
                      {assessment.title}
                    </h4>

                    <span className="h-fit rounded-full bg-slate-800 px-2 py-1 text-xs text-indigo-300">
                      {assessment.difficulty}
                    </span>

                  </div>

                  <p className="text-sm text-slate-400">
                    {assessment.topic_name || "General"}
                  </p>

                  <p className="text-xs uppercase text-slate-500">
                    {assessment.assessment_type}
                  </p>

                  <button
                    onClick={() => startAssessment(assessment)}
                    className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
                  >
                    Start Assessment
                  </button>

                </div>

              ))}

            </div>

          )}

        </div>

      )}

      {/* ====================================== */}
      {/* SMART WEAKNESS DASHBOARD */}
      {/* ====================================== */}

      <div className="space-y-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5">

        <div className="flex flex-wrap items-center justify-between gap-3">

          <div>
            <h3 className="text-lg font-semibold text-white">
              Smart Weakness Detector
            </h3>

            <p className="mt-1 text-sm text-slate-400">
              Track your learning gaps and improvement over time.
            </p>
          </div>

          <button
            onClick={() => {
              apiClient
                .updatePresenceActivity("weaknesses", "Reviewing Weak Topics")
                .catch(() => {});
              loadData(false);
            }}
            className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-indigo-300 hover:bg-slate-800"
          >
            ↻ Refresh
          </button>

        </div>

        {/* SUMMARY CARDS */}

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">

          <div className="rounded-lg border border-amber-900/50 bg-amber-950/20 p-4">
            <p className="text-2xl font-bold text-amber-300">
              {weakTopics.length}
            </p>

            <p className="mt-1 text-xs text-slate-400">
              Active Weak Topics
            </p>
          </div>

          <div className="rounded-lg border border-emerald-900/50 bg-emerald-950/20 p-4">
            <p className="text-2xl font-bold text-emerald-300">
              {resolvedCount}
            </p>

            <p className="mt-1 text-xs text-slate-400">
              Resolved Mistakes
            </p>
          </div>

          <div className="rounded-lg border border-red-900/50 bg-red-950/20 p-4">
            <p className="text-2xl font-bold text-red-300">
              {unresolvedCount}
            </p>

            <p className="mt-1 text-xs text-slate-400">
              Unresolved Mistakes
            </p>
          </div>

          <div className="rounded-lg border border-indigo-900/50 bg-indigo-950/20 p-4">
            <p className="text-2xl font-bold text-indigo-300">
              {historicalCount}
            </p>

            <p className="mt-1 text-xs text-slate-400">
              Historical Mistakes
            </p>
          </div>

        </div>

        {/* ACTIVE WEAK TOPICS */}

        <div className="space-y-3">

          <h4 className="font-semibold text-amber-300">
            Active Weak Topics
          </h4>

          {weakTopics.length > 0 ? (

            <div className="space-y-3">

              {weakTopics.map((topic) => (

                <div
                  key={topic.topic_id}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-4"
                >

                  <div className="flex flex-wrap justify-between gap-2">

                    <p className="font-medium text-white">
                      {topic.topic_name}
                    </p>

                    <span className="text-sm font-semibold text-indigo-300">
                      {topic.average_score != null
                        ? formatScore(topic.average_score)
                        : "No score"}
                    </span>

                  </div>

                  <div className="mt-3 flex flex-wrap justify-between gap-2 text-xs text-slate-400">

                    <span>
                      Unresolved mistakes: {topic.unresolved_count}
                    </span>

                    <span>
                      {topic.average_score != null
                        ? "Average assessment score"
                        : "Assessment pending"}
                    </span>

                  </div>

                  {topic.average_score != null && (
                    <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-800">

                      <div
                        className="h-full rounded-full bg-indigo-500"
                        style={{
                          width: `${Math.min(
                            100,
                            Math.max(
                              0,
                              Number(topic.average_score) || 0
                            )
                          )}%`,
                        }}
                      />

                    </div>
                  )}

                </div>

              ))}

            </div>

          ) : (

            <div className="rounded-lg border border-emerald-800 bg-emerald-950/20 p-4">

              <p className="font-medium text-emerald-300">
                ✓ No weak topics detected currently.
              </p>

              <p className="mt-1 text-sm text-slate-400">
                Great work! You have no active weaknesses based on
                your current assessment scores and unresolved mistakes.
              </p>

            </div>

          )}

        </div>

        {/* RESOLVED MISTAKES */}

        <div className="space-y-3">

          <h4 className="font-semibold text-emerald-300">
            Resolved Mistakes ({resolvedCount})
          </h4>

          {resolvedMistakes.length > 0 ? (

            <div className="space-y-2">

              {resolvedMistakes.map((mistake) => (

                <div
                  key={mistake.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-800/70 p-3"
                >

                  <div>
                    <p className="text-sm font-medium text-white">
                      {getMistakeLabel(mistake)}
                    </p>

                    <p className="mt-1 text-xs text-slate-400">
                      {mistake.topic_name}
                    </p>
                  </div>

                  <span className="rounded-full bg-emerald-950 px-3 py-1 text-xs text-emerald-300">
                    ✓ Resolved
                  </span>

                </div>

              ))}

            </div>

          ) : (

            <p className="text-sm text-slate-400">
              No resolved mistakes recorded yet.
            </p>

          )}

        </div>

        {/* UNRESOLVED MISTAKES */}

        <div className="space-y-3">

          <h4 className="font-semibold text-red-300">
            Unresolved Mistakes ({unresolvedCount})
          </h4>

          {unresolvedMistakes.length > 0 ? (

            <div className="space-y-2">

              {unresolvedMistakes.map((mistake) => (

                <div
                  key={mistake.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-800/70 p-3"
                >

                  <div>
                    <p className="text-sm font-medium text-white">
                      {getMistakeLabel(mistake)}
                    </p>

                    <p className="mt-1 text-xs text-slate-400">
                      {mistake.topic_name}
                    </p>
                  </div>

                  <span
                    className={`rounded-full px-3 py-1 text-xs ${getSeverityClass(
                      mistake.severity
                    )}`}
                  >
                    {mistake.severity || "Pending"}
                  </span>

                </div>

              ))}

            </div>

          ) : (

            <p className="text-sm text-emerald-300">
              ✓ All recorded mistakes have been resolved.
            </p>

          )}

        </div>

      </div>

      {/* ====================================== */}
      {/* ASSESSMENT HISTORY */}
      {/* ====================================== */}

      <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/60 p-5">

        <h3 className="text-lg font-semibold text-white">
          Assessment History
        </h3>

        <p className="text-sm text-slate-400">
          Review your previous assessment attempts and scores.
        </p>

        {attempts.length === 0 ? (

          <p className="text-sm text-slate-400">
            No previous attempts found.
          </p>

        ) : (

          <div className="space-y-3">

            {attempts.map((attempt) => (

              <div
                key={attempt.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-800/70 p-4"
              >

                <div>

                  <p className="font-medium text-white">
                    {attempt.title || "Assessment"}
                  </p>

                  <p className="text-xs text-slate-400">
                    {attempt.topic_name || "General"} ·{" "}
                    {attempt.created_at || ""}
                  </p>

                </div>

                <span className="font-semibold text-indigo-300">
                  {formatScore(attempt.score)}
                </span>

              </div>

            ))}

          </div>

        )}

      </div>

    </div>
  );
}
