import React, { useState } from "react";
import {
  CheckCircle2,
  Code2,
  FolderGit2,
  ShieldCheck,
  X,
  AlertCircle,
} from "lucide-react";

export default function TaskVerificationModal({
  session,
  onSubmit,
  onClose,
  submitting,
  result,
  history = [],
  error = "",
}) {
  const [quizAnswers, setQuizAnswers] = useState(
    () => new Array((session?.questions || []).length).fill(null)
  );
  const [submittedCode, setSubmittedCode] = useState(
    () => session?.coding_challenge?.starter_code || ""
  );
  const [practicalText, setPracticalText] = useState("");
  const [projectUrl, setProjectUrl] = useState("");
  const [projectNotes, setProjectNotes] = useState("");
  const [explanationAnswer, setExplanationAnswer] = useState("");
  const [localError, setLocalError] = useState("");

  if (!session) return null;

  const isCoding = session.task_method === "coding" && session.coding_challenge;
  const requiresProject = Boolean(session.rubric?.requires_project_url);

  function handleFormSubmit(e) {
    e.preventDefault();
    setLocalError("");

    if (quizAnswers.some((a) => a === null)) {
      setLocalError("Please answer all topic assessment questions.");
      return;
    }
    if (practicalText.trim().length < 25) {
      setLocalError(
        "Please describe your practical exercise solution (at least 25 characters)."
      );
      return;
    }
    if (isCoding && !submittedCode.trim()) {
      setLocalError("Please submit your Python code solution.");
      return;
    }
    if (requiresProject && !projectUrl.trim().startsWith("http")) {
      setLocalError(
        "Please provide a valid https:// project or GitHub repository URL."
      );
      return;
    }
    if (explanationAnswer.trim().length < 20) {
      setLocalError(
        "Please provide a clear short explanation (at least 20 characters)."
      );
      return;
    }

    onSubmit({
      quiz_id: session.quiz_id,
      quiz_answers: quizAnswers,
      submitted_code: submittedCode,
      practical_exercise_text: practicalText.trim(),
      project_url: projectUrl.trim(),
      project_notes: projectNotes.trim(),
      explanation_answer: explanationAnswer.trim(),
    });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4">
      <div className="max-w-3xl w-full max-h-[92vh] overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 p-6 space-y-5 shadow-2xl">
        {/* Modal Header */}
        <div className="flex items-start justify-between gap-3 border-b border-slate-800 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-indigo-400" />
              <h3 className="text-lg font-bold text-white">
                Verify Task Completion: {session.topic}
              </h3>
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Method:{" "}
              <span className="text-indigo-300 font-semibold uppercase">
                {session.task_method}
              </span>{" "}
              • Quiz Pass Threshold: {session.passing_threshold}% • Questions:{" "}
              {session.generation_method}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Close verification modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {(localError || error) && (
          <div className="rounded-lg border border-red-800 bg-red-950/40 p-3 text-xs text-red-300 flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{localError || error}</span>
          </div>
        )}

        {/* RESULT VIEW */}
        {result ? (
          <div className="space-y-4">
            <div
              className={`rounded-xl border p-4 ${
                result.passed
                  ? "border-emerald-700 bg-emerald-950/30 text-emerald-200"
                  : "border-amber-700 bg-amber-950/30 text-amber-200"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-lg font-bold">
                  Status: {result.status} — Overall Score: {result.overall_score}%
                </p>
                <span className="text-xs font-semibold">
                  Quiz: {result.quiz_score}% • Explanation: {result.explanation_score}%
                </span>
              </div>
              <p className="text-xs mt-1.5">{result.message}</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-1.5">
              <p className="text-xs font-semibold text-indigo-300">AI Feedback</p>
              <p className="text-xs text-slate-200 leading-relaxed">
                {result.ai_feedback}
              </p>
            </div>

            {/* Coding Test Breakdown */}
            {result.code_test_results?.cases?.length > 0 && (
              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-2">
                <p className="text-xs font-semibold text-white">
                  Isolated Sandbox Coding Tests (
                  {result.code_test_results.passed_count}/
                  {result.code_test_results.total_count} passed)
                </p>
                <div className="space-y-1.5">
                  {result.code_test_results.cases.map((tc) => (
                    <div
                      key={tc.case}
                      className={`rounded-lg px-3 py-2 text-xs flex justify-between ${
                        tc.passed
                          ? "bg-emerald-950/30 text-emerald-300"
                          : "bg-red-950/30 text-red-300"
                      }`}
                    >
                      <span>
                        Test Case #{tc.case}: {tc.passed ? "✓ Passed" : "✗ Failed"}
                      </span>
                      <span>
                        {tc.error
                          ? tc.error
                          : `Expected: ${JSON.stringify(tc.expected)} | Got: ${JSON.stringify(tc.actual)}`}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Requirements Checklist */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl border border-emerald-900/50 bg-emerald-950/15 p-3.5 space-y-1.5">
                <p className="font-semibold text-emerald-300">
                  Completed Requirements ({result.completed_requirements?.length || 0})
                </p>
                {result.completed_requirements?.length ? (
                  <ul className="space-y-1 text-slate-300">
                    {result.completed_requirements.map((r, i) => (
                      <li key={i}>✓ {r}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-slate-500">None yet</p>
                )}
              </div>

              <div className="rounded-xl border border-amber-900/50 bg-amber-950/15 p-3.5 space-y-1.5">
                <p className="font-semibold text-amber-300">
                  Pending Requirements ({result.pending_requirements?.length || 0})
                </p>
                {result.pending_requirements?.length ? (
                  <ul className="space-y-1 text-slate-300">
                    {result.pending_requirements.map((r, i) => (
                      <li key={i}>• {r}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-emerald-300">All requirements satisfied!</p>
                )}
              </div>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500"
            >
              Return to Career Roadmap
            </button>
          </div>
        ) : (
          /* SUBMISSION FORM */
          <form onSubmit={handleFormSubmit} className="space-y-5">
            {/* 1. Topic Assessment MCQs */}
            <div className="space-y-3">
              <h4 className="text-sm font-semibold text-white">
                1. Topic Assessment ({session.questions?.length || 0} Questions)
              </h4>
              {(session.questions || []).map((q, qIdx) => (
                <div
                  key={qIdx}
                  className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-2.5"
                >
                  <p className="text-xs font-medium text-white">
                    {qIdx + 1}. {q.question}
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {(q.options || []).map((opt, optIdx) => {
                      const selected = quizAnswers[qIdx] === optIdx;
                      return (
                        <button
                          key={optIdx}
                          type="button"
                          onClick={() =>
                            setQuizAnswers((prev) =>
                              prev.map((v, i) => (i === qIdx ? optIdx : v))
                            )
                          }
                          className={`text-left rounded-lg border px-3 py-2 text-xs transition ${
                            selected
                              ? "border-indigo-500 bg-indigo-950/60 text-white"
                              : "border-slate-800 bg-slate-900 text-slate-300 hover:border-slate-700"
                          }`}
                        >
                          {opt}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>

            {/* 2. Coding Sandbox OR Project / GitHub Submission */}
            {isCoding && (
              <div className="rounded-xl border border-indigo-800/40 bg-slate-950/70 p-4 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-300">
                    <Code2 className="w-4 h-4" />
                    2. Automated Coding Verification:{" "}
                    {session.coding_challenge.title}
                  </span>
                  <span className="text-[11px] text-slate-400">
                    {session.coding_challenge.test_count} automated test cases
                  </span>
                </div>
                <p className="text-xs text-slate-300">
                  {session.coding_challenge.prompt}
                </p>
                <textarea
                  rows={7}
                  value={submittedCode}
                  onChange={(e) => setSubmittedCode(e.target.value)}
                  className="w-full font-mono rounded-lg border border-slate-700 bg-slate-900 p-3 text-xs text-emerald-200 outline-none focus:border-indigo-500"
                />
              </div>
            )}

            {requiresProject && (
              <div className="rounded-xl border border-cyan-800/40 bg-slate-950/70 p-4 space-y-3">
                <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-cyan-300">
                  <FolderGit2 className="w-4 h-4" />
                  2. Mini Project / GitHub Evidence
                </span>
                <p className="text-xs text-slate-400">
                  Target Project:{" "}
                  {session.task?.mini_project || session.task?.project}
                </p>
                <input
                  type="url"
                  value={projectUrl}
                  onChange={(e) => setProjectUrl(e.target.value)}
                  placeholder="https://github.com/username/project-repo"
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs text-white outline-none focus:border-indigo-500"
                />
                <input
                  type="text"
                  value={projectNotes}
                  onChange={(e) => setProjectNotes(e.target.value)}
                  placeholder="Optional summary of files/features implemented"
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs text-white outline-none focus:border-indigo-500"
                />
              </div>
            )}

            {/* 3. Practical Exercise Submission */}
            <div className="space-y-1.5">
              <label className="block text-sm font-semibold text-white">
                3. Practical Exercise Submission
              </label>
              <p className="text-xs text-slate-400">
                Describe or paste the solution you built for:{" "}
                {session.task?.practical_exercises?.[0] || session.task?.action}
              </p>
              <textarea
                rows={3}
                value={practicalText}
                onChange={(e) => setPracticalText(e.target.value)}
                placeholder="Summarize your practical implementation, commands/queries, or code snippets..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-xs text-white outline-none focus:border-indigo-500"
              />
            </div>

            {/* 4. Short AI-Evaluated Explanation */}
            <div className="space-y-1.5">
              <label className="block text-sm font-semibold text-white">
                4. Short Concept Explanation (AI-Evaluated)
              </label>
              <p className="text-xs text-indigo-300">
                {session.explanation_prompt}
              </p>
              <textarea
                rows={3}
                value={explanationAnswer}
                onChange={(e) => setExplanationAnswer(e.target.value)}
                placeholder="Write a clear explanation in your own words..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-xs text-white outline-none focus:border-indigo-500"
              />
            </div>

            {history.length > 0 && (
              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs space-y-1">
                <p className="font-semibold text-slate-300">
                  Previous Attempts ({history.length})
                </p>
                {history.slice(0, 3).map((h) => (
                  <p key={h.id} className="text-slate-400">
                    • Score: {h.overall_score}% (Quiz: {h.quiz_score}%) —{" "}
                    {h.passed ? "Passed" : "In Progress"}
                  </p>
                ))}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              <CheckCircle2 className="w-4 h-4" />
              {submitting
                ? "Verifying Evidence & Running AI Evaluation..."
                : "Submit for AI Verification"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
