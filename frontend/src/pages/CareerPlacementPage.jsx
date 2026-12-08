import React, { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Award,
  BookOpen,
  CheckCircle2,
  Clock,
  Compass,
  ExternalLink,
  Info,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Square,
  Target,
  X,
} from "lucide-react";
import { apiClient } from "../api/client.js";
import TaskVerificationModal from "../components/TaskVerificationModal.jsx";

const CANONICAL_PHASES = [
  "Phase 1: Core Remediation",
  "Phase 2: Applied Practice",
  "Phase 3: Interview Mastery",
];

function formatDurationSeconds(totalSec) {
  const sec = Math.max(0, Number(totalSec) || 0);
  const mins = Math.floor(sec / 60);
  const rem = sec % 60;
  if (mins === 0) return `${rem}s`;
  return `${mins}m ${rem}s`;
}

function resourceStatusStyle(status) {
  switch (status) {
    case "Quiz Passed":
      return "border-emerald-700/70 bg-emerald-950/50 text-emerald-300";
    case "Completed":
      return "border-cyan-700/70 bg-cyan-950/50 text-cyan-300";
    case "In Progress":
      return "border-indigo-700/70 bg-indigo-950/50 text-indigo-300";
    case "Opened":
      return "border-amber-700/70 bg-amber-950/50 text-amber-300";
    default:
      return "border-slate-700 bg-slate-900 text-slate-400";
  }
}

export default function CareerPlacementPage({
  studentId = 1,
  focusSection = "overview",
}) {
  const navigate = useNavigate();
  const roadmapSectionRef = useRef(null);

  const [career, setCareer] = useState(null);
  const [skillGapMeta, setSkillGapMeta] = useState(null);
  const [skills, setSkills] = useState([]);
  const [roadmapMeta, setRoadmapMeta] = useState(null);
  const [roadmap, setRoadmap] = useState([]);
  const [resources, setResources] = useState([]);
  const [resourceDashboard, setResourceDashboard] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [selectedRole, setSelectedRole] = useState("");
  const [openExplanation, setOpenExplanation] = useState({});
  const [generationInfo, setGenerationInfo] = useState(null);

  // Active reading session state
  const [activeReading, setActiveReading] = useState(null);
  const [tabVisible, setTabVisible] = useState(
    typeof document !== "undefined"
      ? document.visibilityState === "visible"
      : true
  );

  // Verification quiz modal state
  const [quizModal, setQuizModal] = useState(null);
  const [quizAnswers, setQuizAnswers] = useState([]);
  const [quizSubmitting, setQuizSubmitting] = useState(false);
  const [quizResult, setQuizResult] = useState(null);

  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [startingVerifyIdx, setStartingVerifyIdx] = useState(null);
  const [verifySession, setVerifySession] = useState(null);
  const [verifyHistory, setVerifyHistory] = useState([]);
  const [verifySubmitting, setVerifySubmitting] = useState(false);
  const [verifyResult, setVerifyResult] = useState(null);
  const [verifyError, setVerifyError] = useState("");
  const [refreshingQuestions, setRefreshingQuestions] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadCareerData = useCallback(
    async (roleOverride = "") => {
      setError("");
      try {
        const overviewData = await apiClient.getCareerOverview(studentId);
        const effectiveRole =
          roleOverride || overviewData.target_role || "Full Stack Developer";

        const [skillData, roadmapData, resourceData, questionData] =
          await Promise.all([
            apiClient.getCareerSkillGaps(studentId, effectiveRole),
            apiClient.getCareerRoadmap(studentId, effectiveRole),
            apiClient.getCareerResources(studentId, effectiveRole),
            apiClient.getInterviewQuestions(studentId, effectiveRole),
          ]);

        setCareer(overviewData);
        if (!roleOverride) {
          setSelectedRole(effectiveRole);
        }
        setSkillGapMeta(skillData);
        setSkills(skillData.skills || []);
        setRoadmapMeta(roadmapData.roadmap || null);
        setRoadmap(roadmapData.roadmap?.roadmap || []);
        setResources(resourceData.resources || []);
        setResourceDashboard(resourceData.resource_dashboard || null);
        setQuestions(questionData.questions || []);
      } catch (err) {
        setError(err.message || "Unable to load career information.");
      } finally {
        setLoading(false);
      }
    },
    [studentId]
  );

  useEffect(() => {
    setLoading(true);
    setGenerationInfo(null);
    loadCareerData("");
  }, [loadCareerData]);

  useEffect(() => {
    if (!loading && focusSection === "roadmap" && roadmapSectionRef.current) {
      roadmapSectionRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [loading, focusSection]);

  // Track browser tab visibility so hidden tabs never inflate reading time
  useEffect(() => {
    function onVisibilityChange() {
      setTabVisible(document.visibilityState === "visible");
    }
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () =>
      document.removeEventListener("visibilitychange", onVisibilityChange);
  }, []);

  // Active reading heartbeat every 10s (pauses crediting when tab hidden)
  useEffect(() => {
    if (!activeReading) return;
    const timer = setInterval(async () => {
      try {
        const visible = document.visibilityState === "visible";
        const res = await apiClient.pingLearningSession(
          studentId,
          activeReading.resource_id,
          activeReading.session_id,
          visible
        );
        if (res.success && res.resource) {
          setActiveReading((prev) =>
            prev
              ? {
                  ...prev,
                  total_time_seconds: res.resource.total_time_seconds,
                  status: res.resource.status,
                }
              : null
          );
        }
      } catch {
        // Non-fatal
      }
    }, 10000);

    return () => clearInterval(timer);
  }, [activeReading, studentId]);

  async function handleRoleChange(newRole) {
    setSelectedRole(newRole);
    setSuccess("");
    setGenerationInfo(null);
    await loadCareerData(newRole);
  }

  async function generateRoadmap(forceRegenerate = true) {
    setGenerating(true);
    setError("");
    setSuccess("");
    try {
      const result = await apiClient.generateCareerRoadmap(
        studentId,
        selectedRole,
        forceRegenerate
      );
      if (!result.success) {
        throw new Error(result.error || "Roadmap generation failed.");
      }
      setGenerationInfo({
        method: result.generation_method,
        reason: result.ai_fallback_reason,
      });
      setSuccess(
        result.generation_method === "groq_ai"
          ? `Personalized AI roadmap generated and saved for ${result.target_role}.`
          : `Personalized rule-based roadmap generated from your SQLite skill gaps for ${result.target_role}.`
      );
      await loadCareerData(selectedRole);
    } catch (err) {
      setError(err.message || "Unable to generate roadmap.");
    } finally {
      setGenerating(false);
    }
  }

  async function handleStartTaskVerification(taskIndex) {
    if (startingVerifyIdx !== null) return;
    try {
      setStartingVerifyIdx(taskIndex);
      setError("");
      setVerifyError("");
      setVerifyResult(null);
      const [sessionData, historyData] = await Promise.all([
        apiClient.startTaskVerification(studentId, taskIndex, selectedRole),
        apiClient
          .getTaskVerificationSubmissions(studentId, taskIndex, selectedRole)
          .catch(() => ({ submissions: [] })),
      ]);
      setVerifySession(sessionData);
      setVerifyHistory(historyData.submissions || []);
    } catch (err) {
      setError(err.message || "Unable to start task verification.");
    } finally {
      setStartingVerifyIdx(null);
    }
  }

  async function handleSubmitTaskVerification(payload) {
    if (!verifySession) return;
    try {
      setVerifySubmitting(true);
      setVerifyError("");
      const res = await apiClient.submitTaskVerification(
        studentId,
        verifySession.task_index,
        { ...payload, role: selectedRole }
      );
      setVerifyResult(res);
      if (res.roadmap) {
        setRoadmapMeta(res.roadmap);
        setRoadmap(res.roadmap.roadmap || []);
      }
      await loadCareerData(selectedRole);
    } catch (err) {
      setVerifyError(err.message || "Task verification submission failed.");
    } finally {
      setVerifySubmitting(false);
    }
  }

  async function handleOpenResource(resource) {
    if (!resource?.resource_id) {
      if (resource?.url) window.open(resource.url, "_blank", "noopener,noreferrer");
      return;
    }
    try {
      setError("");
      window.open(resource.url, "_blank", "noopener,noreferrer");
      const res = await apiClient.openLearningResource(
        studentId,
        resource.resource_id
      );
      setActiveReading({
        resource_id: resource.resource_id,
        title: resource.title,
        session_id: res.session_id,
        total_time_seconds: res.resource?.total_time_seconds ?? 0,
        status: res.resource?.status ?? "Opened",
      });
      await loadCareerData(selectedRole);
    } catch (err) {
      setError(err.message || "Unable to track resource open.");
    }
  }

  async function handleEndReadingSession() {
    if (!activeReading) return;
    try {
      await apiClient.closeLearningSession(
        studentId,
        activeReading.resource_id,
        activeReading.session_id,
        document.visibilityState === "visible"
      );
      setActiveReading(null);
      await loadCareerData(selectedRole);
    } catch (err) {
      setError(err.message || "Unable to close reading session.");
    }
  }

  async function handleMarkResourceCompleted(resourceId) {
    try {
      setError("");
      setSuccess("");
      if (activeReading?.resource_id === resourceId) {
        await apiClient.closeLearningSession(
          studentId,
          activeReading.resource_id,
          activeReading.session_id,
          document.visibilityState === "visible"
        );
        setActiveReading(null);
      }
      const res = await apiClient.completeLearningResource(
        studentId,
        resourceId
      );
      setSuccess(res.message || "Resource marked completed.");
      await loadCareerData(selectedRole);
    } catch (err) {
      setError(err.message || "Unable to mark resource completed.");
    }
  }

  async function handleStartQuiz(resource) {
    try {
      setError("");
      setQuizResult(null);
      const res = await apiClient.startResourceQuiz(
        studentId,
        resource.resource_id
      );
      setQuizModal(res);
      setQuizAnswers(new Array((res.questions || []).length).fill(null));
    } catch (err) {
      setError(err.message || "Unable to start verification quiz.");
    }
  }

  async function handleSubmitQuiz() {
    if (!quizModal) return;
    if (quizAnswers.some((a) => a === null)) {
      setError("Please select an answer for every question before submitting.");
      return;
    }
    try {
      setQuizSubmitting(true);
      setError("");
      const res = await apiClient.submitResourceQuiz(
        studentId,
        quizModal.resource_id,
        quizModal.quiz_id,
        quizAnswers
      );
      setQuizResult(res);
      await loadCareerData(selectedRole);
    } catch (err) {
      setError(err.message || "Unable to submit quiz.");
    } finally {
      setQuizSubmitting(false);
    }
  }

  async function handleRefreshQuestions() {
    try {
      setRefreshingQuestions(true);
      const qData = await apiClient.getInterviewQuestions(
        studentId,
        selectedRole
      );
      setQuestions(qData.questions || []);
      setOpenExplanation({});
    } catch (err) {
      setError(err.message || "Unable to refresh interview questions.");
    } finally {
      setRefreshingQuestions(false);
    }
  }

  if (loading) {
    return (
      <div className="text-center py-20 text-indigo-300">
        Loading Career Guidance, Resource Tracker & Placement Roadmap...
      </div>
    );
  }

  const overview = career || {};
  const readiness =
    skillGapMeta?.readiness_score ?? roadmapMeta?.readiness_score ?? 0;
  const readinessThreshold = skillGapMeta?.readiness_threshold ?? 75;
  const assessedSkills = skillGapMeta?.assessed_skills ?? 0;
  const targetRole =
    selectedRole || overview.target_role || "Full Stack Developer";
  const achievedSkillsCount = skills.filter(
    (s) => s.status === "target_reached"
  ).length;

  const completedMilestones =
    roadmapMeta?.progress?.completed_items ??
    roadmap.filter((r) => Boolean(r.completed)).length;
  const overallCompletionPct =
    roadmapMeta?.progress?.overall_completion_percentage ??
    (roadmap.length
      ? Math.round((completedMilestones / roadmap.length) * 100)
      : 0);
  const phaseProgress = roadmapMeta?.progress?.phase_progress || [];
  const resSummary = resourceDashboard?.summary;
  const topicProgress = resourceDashboard?.topic_progress || [];

  const priorityBadgeClass = (priority) => {
    if (priority === "High")
      return "border-red-800/60 bg-red-950/40 text-red-300";
    if (priority === "Medium")
      return "border-amber-800/60 bg-amber-950/40 text-amber-300";
    return "border-emerald-800/60 bg-emerald-950/40 text-emerald-300";
  };

  return (
    <div className="space-y-7">
      {/* HEADER + ROLE SELECTOR + FULL ROADMAP SHORTCUT */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-white">
            {focusSection === "roadmap"
              ? "Career Roadmap & Milestone Tracker"
              : "Career Guidance & Placement"}
          </h1>
          <p className="text-slate-400 mt-1">
            Skill readiness, phase-by-phase placement roadmaps, and verified
            learning resource tracking.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {focusSection === "roadmap" ? (
            <button
              type="button"
              onClick={() => navigate("/career")}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
            >
              Back to Career Overview
            </button>
          ) : (
            <button
              type="button"
              onClick={() => navigate("/career/roadmap")}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600/20 border border-indigo-500/50 px-3.5 py-2 text-xs font-semibold text-indigo-300 hover:bg-indigo-600/30"
            >
              <Compass className="w-4 h-4" />
              View Full Roadmap
            </button>
          )}

          <div className="flex items-center gap-2">
            <label className="text-xs text-slate-400">Explore Role:</label>
            <select
              value={targetRole}
              onChange={(e) => handleRoleChange(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white outline-none focus:border-indigo-500"
            >
              {(overview.available_roles || []).map((role) => (
                <option key={role.id} value={role.role_name}>
                  {role.role_name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {error && (
        <div className="bg-red-950/40 border border-red-800 rounded-xl p-4 text-red-300 text-sm">
          {error}
        </div>
      )}
      {success && (
        <div className="bg-emerald-950/40 border border-emerald-800 rounded-xl p-4 text-emerald-300 text-sm">
          {success}
        </div>
      )}

      {/* ACTIVE READING SESSION BANNER */}
      {activeReading && (
        <div className="rounded-xl border border-cyan-700/60 bg-cyan-950/30 p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <BookOpen className="w-5 h-5 text-cyan-300 shrink-0" />
            <div>
              <p className="text-sm font-semibold text-white">
                Studying: {activeReading.title}
              </p>
              <p className="text-xs text-cyan-200/80">
                Active time logged:{" "}
                {formatDurationSeconds(activeReading.total_time_seconds)} •{" "}
                {tabVisible
                  ? "Timer active (tab visible)"
                  : "Timer paused (tab inactive)"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() =>
                handleMarkResourceCompleted(activeReading.resource_id)
              }
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              Mark Completed
            </button>
            <button
              type="button"
              onClick={handleEndReadingSession}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-800"
            >
              <Square className="w-3 h-3" />
              End Session
            </button>
          </div>
        </div>
      )}

      {/* CAREER OVERVIEW + SEPARATE METRICS */}
      {focusSection !== "roadmap" && (
        <>
          <section className="bg-slate-900 border border-slate-800 rounded-xl p-6">
            <h2 className="text-lg font-semibold text-white mb-3">
              Career Readiness Dashboard
            </h2>

            <p className="text-slate-400 text-sm">Target Role</p>
            <h3 className="text-2xl font-bold text-indigo-300 mt-1">
              {targetRole}
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-5">
              {[
                {
                  label: "Skill Mastery Readiness",
                  value: `${readiness}%`,
                  sub: `${assessedSkills}/${skills.length} skills assessed`,
                },
                {
                  label: "Target Mastery Achieved",
                  value: `${achievedSkillsCount} / ${skills.length}`,
                  sub: "From practical assessments",
                },
                {
                  label: "Resource Reading Progress",
                  value: resSummary
                    ? `${resSummary.completed} / ${resSummary.total_resources}`
                    : "0 / 0",
                  sub: `Quiz pass rate: ${resSummary?.quiz_pass_rate ?? 0}%`,
                },
                {
                  label: "Roadmap Task Completion",
                  value: roadmap.length
                    ? `${overallCompletionPct}% (${completedMilestones}/${roadmap.length})`
                    : "Not generated",
                  sub: "Explicit roadmap tasks",
                },
              ].map((item, index) => (
                <div key={index} className="bg-slate-950 rounded-lg p-4">
                  <p className="text-xs text-slate-400">{item.label}</p>
                  <p className="text-2xl font-bold text-white mt-2">
                    {item.value}
                  </p>
                  <p className="text-[11px] text-slate-500 mt-1">{item.sub}</p>
                </div>
              ))}
            </div>

            <div className="mt-6">
              <div className="flex justify-between mb-2">
                <span className="text-sm text-slate-400">
                  Overall Readiness (Target: {readinessThreshold}%)
                </span>
                <span className="text-indigo-300 font-bold">{readiness}%</span>
              </div>
              <div className="w-full bg-slate-800 rounded-full h-3">
                <div
                  className="bg-indigo-500 h-3 rounded-full transition-all"
                  style={{
                    width: `${Math.min(100, Math.max(0, readiness))}%`,
                  }}
                />
              </div>
              <p className="text-xs text-slate-400 mt-3">
                {assessedSkills === 0
                  ? "No role-specific skills assessed yet. Complete Practical Skill Assessments to measure true readiness."
                  : readiness >= readinessThreshold
                  ? "You have reached the placement readiness threshold for this role!"
                  : `Continue improving unassessed and below-target skills to reach ${readinessThreshold}%.`}
              </p>
            </div>
          </section>

          {/* SKILL GAP ANALYSIS */}
          <section className="space-y-4">
            <h2 className="text-xl font-bold text-white">
              Smart Skill Gap Analysis
            </h2>

            {skills.length > 0 && (
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
                <p className="text-xs text-slate-400 mb-3">
                  Current Mastery vs Required Target (%)
                </p>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={skills.map((s) => ({
                        name: s.topic.split(" ")[0],
                        current: s.current_mastery ?? 0,
                        target: s.target_mastery,
                      }))}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                      <YAxis
                        domain={[0, 100]}
                        stroke="#94a3b8"
                        fontSize={12}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0f172a",
                          borderColor: "#334155",
                          color: "#f8fafc",
                        }}
                      />
                      <Legend />
                      <Bar
                        dataKey="current"
                        name="Current Mastery %"
                        fill="#6366f1"
                        radius={[4, 4, 0, 0]}
                      />
                      <Bar
                        dataKey="target"
                        name="Target Benchmark %"
                        fill="#10b981"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {skills.map((skill, index) => (
                <div
                  key={index}
                  className="bg-slate-900 border border-slate-800 rounded-xl p-5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-semibold text-white">{skill.topic}</h3>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                        skill.status === "target_reached"
                          ? "bg-emerald-950 text-emerald-300"
                          : skill.status === "not_assessed"
                          ? "bg-slate-800 text-slate-300"
                          : "bg-amber-950 text-amber-300"
                      }`}
                    >
                      {skill.status.replace("_", " ")}
                    </span>
                  </div>

                  <div className="flex justify-between text-sm mt-4">
                    <span className="text-slate-400">Current Mastery</span>
                    <span className="text-indigo-300">
                      {skill.current_mastery == null
                        ? "Not Assessed"
                        : `${skill.current_mastery}%`}
                    </span>
                  </div>

                  <div className="flex justify-between text-sm mt-1.5">
                    <span className="text-slate-400">Target Mastery</span>
                    <span className="text-emerald-400">
                      {skill.target_mastery}% (Gap: {skill.gap}%)
                    </span>
                  </div>

                  <div className="w-full bg-slate-800 rounded-full h-2 mt-4">
                    <div
                      className="bg-indigo-500 h-2 rounded-full"
                      style={{
                        width: `${Math.min(
                          100,
                          Math.max(0, skill.current_mastery || 0)
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </section>
        </>
      )}

      {/* PERSONALIZED CAREER ROADMAP (ORGANIZED BY 3 PHASES) */}
      <section
        ref={roadmapSectionRef}
        id="career-roadmap"
        className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-6"
      >
        <div className="flex flex-wrap justify-between items-center gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-xl font-bold text-white">
                Personalized Career Roadmap
              </h2>
              {generationInfo?.method && (
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                    generationInfo.method === "groq_ai"
                      ? "bg-indigo-950 text-indigo-300 border border-indigo-700/60"
                      : "bg-amber-950 text-amber-300 border border-amber-700/60"
                  }`}
                >
                  {generationInfo.method === "groq_ai"
                    ? "Generated by Groq AI"
                    : "Rule-Based Fallback"}
                </span>
              )}
            </div>
            <p className="text-sm text-slate-400 mt-1">
              Organized into Core Remediation, Applied Practice, and Interview
              Mastery. Task completion is tracked independently from skill
              mastery.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {focusSection !== "roadmap" && (
              <button
                type="button"
                onClick={() => navigate("/career/roadmap")}
                className="inline-flex items-center gap-1.5 border border-slate-700 hover:bg-slate-800 text-slate-200 px-3.5 py-2.5 rounded-lg text-xs font-semibold"
              >
                <Compass className="w-4 h-4 text-indigo-400" />
                View Full Roadmap
              </button>
            )}
            <button
              type="button"
              onClick={() => generateRoadmap(true)}
              disabled={generating}
              className="inline-flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white px-5 py-2.5 rounded-lg text-sm font-semibold"
            >
              <Sparkles className="w-4 h-4" />
              {generating
                ? "Generating Roadmap..."
                : roadmap.length > 0
                ? "Regenerate Roadmap"
                : "Generate Roadmap"}
            </button>
          </div>
        </div>

        {/* Overall & Phase-wise Progress Bars */}
        {roadmap.length > 0 && (
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-4">
            <div>
              <div className="flex justify-between text-sm mb-1.5">
                <span className="font-medium text-white">
                  Overall Roadmap Task Completion ({completedMilestones} of{" "}
                  {roadmap.length} tasks)
                </span>
                <span className="font-bold text-indigo-300">
                  {overallCompletionPct}%
                </span>
              </div>
              <div className="h-2.5 w-full rounded-full bg-slate-800 overflow-hidden">
                <div
                  className="h-full rounded-full bg-indigo-500 transition-all duration-300"
                  style={{ width: `${overallCompletionPct}%` }}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2 border-t border-slate-800">
              {phaseProgress.map((p, i) => (
                <div key={i} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-300 truncate pr-2">
                      {p.phase}
                    </span>
                    <span className="text-emerald-300 font-semibold shrink-0">
                      {p.completed}/{p.total} ({p.percentage}%)
                    </span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-emerald-500 transition-all duration-300"
                      style={{ width: `${p.percentage}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Phase-by-Phase Roadmap Cards */}
        {roadmap.length === 0 ? (
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-5 text-sm text-slate-400">
            No roadmap generated yet for{" "}
            <span className="text-white font-medium">{targetRole}</span>. Click{" "}
            <span className="text-indigo-300 font-medium">
              Generate Roadmap
            </span>{" "}
            to build your personalized plan.
          </div>
        ) : (
          <div className="space-y-6">
            {CANONICAL_PHASES.map((phaseName) => {
              const phaseItems = roadmap
                .map((item, idx) => ({
                  ...item,
                  _itemIndex: item.index ?? idx,
                }))
                .filter((item) => item.phase === phaseName);
              const phaseMeta = phaseProgress.find(
                (p) => p.phase === phaseName
              ) || { completed: 0, total: 0, percentage: 0 };

              if (phaseItems.length === 0) return null;

              return (
                <div
                  key={phaseName}
                  className="rounded-xl border border-slate-800 bg-slate-950/40 p-5 space-y-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
                    <div>
                      <h3 className="text-base font-bold text-indigo-300">
                        {phaseName}
                      </h3>
                      <p className="text-xs text-slate-400">
                        {phaseMeta.completed} of {phaseMeta.total} task(s)
                        completed
                      </p>
                    </div>
                    <div className="flex items-center gap-3 w-full sm:w-56">
                      <div className="flex-1 h-2 rounded-full bg-slate-800 overflow-hidden">
                        <div
                          className="h-full rounded-full bg-emerald-500 transition-all"
                          style={{ width: `${phaseMeta.percentage}%` }}
                        />
                      </div>
                      <span className="text-xs font-semibold text-emerald-300 w-10 text-right">
                        {phaseMeta.percentage}%
                      </span>
                    </div>
                  </div>

                  <div className="space-y-4">
                    {phaseItems.map((item) => (
                      <div
                        key={item._itemIndex}
                        className={`border rounded-xl p-5 space-y-4 ${
                          item.completed
                            ? "bg-emerald-950/15 border-emerald-800/50"
                            : "bg-slate-950 border-slate-800"
                        }`}
                      >
                        <div className="flex flex-wrap justify-between items-start gap-3">
                          <div>
                            <h4 className="text-lg font-semibold text-white">
                              {item._itemIndex + 1}. {item.skill || item.topic}
                            </h4>
                            <p className="text-xs text-slate-400 mt-0.5">
                              Current Skill Mastery:{" "}
                              {item.current_mastery == null
                                ? "Not assessed"
                                : `${item.current_mastery}%`}{" "}
                              • Target: {item.target_mastery}%
                            </p>
                          </div>

                          <div className="flex flex-wrap items-center gap-2">
                            {item.estimated_duration && (
                              <span className="inline-flex items-center gap-1 rounded-full border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-300">
                                <Clock className="w-3 h-3 text-cyan-400" />
                                {item.estimated_duration}
                              </span>
                            )}
                            <span
                              className={`rounded-full border px-2.5 py-1 text-xs font-medium ${priorityBadgeClass(
                                item.priority
                              )}`}
                            >
                              {item.priority} Priority
                            </span>
                            {(() => {
                              const vStatus =
                                item.verification?.status ||
                                (item.completed ? "Verified Completed" : "Not Started");
                              const statusCls =
                                vStatus === "Verified Completed"
                                  ? "border-emerald-700/70 bg-emerald-950/50 text-emerald-300"
                                  : vStatus === "In Progress"
                                  ? "border-amber-700/70 bg-amber-950/50 text-amber-300"
                                  : "border-slate-700 bg-slate-900 text-slate-300";
                              return (
                                <span
                                  className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${statusCls}`}
                                >
                                  {vStatus}
                                </span>
                              );
                            })()}
                            <button
                              type="button"
                              disabled={startingVerifyIdx !== null}
                              onClick={() =>
                                handleStartTaskVerification(item._itemIndex)
                              }
                              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                            >
                              <ShieldCheck className="w-3.5 h-3.5" />
                              {startingVerifyIdx === item._itemIndex
                                ? "Preparing..."
                                : "Verify Task Completion"}
                            </button>
                          </div>
                        </div>

                        {/* Verification Telemetry Summary */}
                        {item.verification && (
                          <div className="rounded-lg border border-slate-800/80 bg-slate-900/60 p-3 text-xs space-y-1.5">
                            <div className="flex flex-wrap items-center justify-between gap-2 text-slate-300">
                              <span>
                                Attempts: <strong>{item.verification.attempts_count}</strong>
                                {item.verification.latest_score != null &&
                                  ` • Latest Score: ${item.verification.latest_score}%`}
                                {item.verification.best_score != null &&
                                  ` • Best: ${item.verification.best_score}%`}
                              </span>
                              <span className="text-indigo-300">
                                Completed Reqs:{" "}
                                {item.verification.completed_requirements?.length || 0}{" "}
                                • Pending:{" "}
                                {item.verification.pending_requirements?.length || 0}
                              </span>
                            </div>
                            {item.verification.latest_feedback && (
                              <p className="text-slate-400">
                                AI Feedback: {item.verification.latest_feedback}
                              </p>
                            )}
                            {item.verification.pending_requirements?.length > 0 && (
                              <p className="text-amber-300/90">
                                Pending:{" "}
                                {item.verification.pending_requirements.join(" • ")}
                              </p>
                            )}
                          </div>
                        )}

                        {item.action && (
                          <p className="text-sm text-slate-300">{item.action}</p>
                        )}

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                          {item.subtopics?.length > 0 && (
                            <div className="rounded-lg bg-slate-900/70 p-3 space-y-1.5">
                              <p className="font-semibold text-slate-200">
                                Topics & Subtopics
                              </p>
                              <ul className="list-disc list-inside text-slate-400 space-y-1">
                                {item.subtopics.map((sub, i) => (
                                  <li key={i}>{sub}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {item.learning_objectives?.length > 0 && (
                            <div className="rounded-lg bg-slate-900/70 p-3 space-y-1.5">
                              <p className="font-semibold text-slate-200">
                                Learning Objectives
                              </p>
                              <ul className="list-disc list-inside text-slate-400 space-y-1">
                                {item.learning_objectives.map((obj, i) => (
                                  <li key={i}>{obj}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {item.practical_exercises?.length > 0 && (
                            <div className="rounded-lg bg-slate-900/70 p-3 space-y-1.5">
                              <p className="font-semibold text-slate-200">
                                Practical Exercises
                              </p>
                              <ul className="list-disc list-inside text-slate-400 space-y-1">
                                {item.practical_exercises.map((ex, i) => (
                                  <li key={i}>{ex}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          <div className="rounded-lg bg-slate-900/70 p-3 space-y-2">
                            {(item.mini_project || item.project) && (
                              <div>
                                <p className="font-semibold text-cyan-300">
                                  Mini Project
                                </p>
                                <p className="text-slate-300 mt-0.5">
                                  {item.mini_project || item.project}
                                </p>
                              </div>
                            )}
                            {(item.completion_criteria || item.milestone) && (
                              <div>
                                <p className="font-semibold text-emerald-300 flex items-center gap-1">
                                  <Target className="w-3.5 h-3.5" />
                                  Completion Criteria
                                </p>
                                <p className="text-slate-300 mt-0.5">
                                  {item.completion_criteria || item.milestone}
                                </p>
                              </div>
                            )}
                          </div>
                        </div>

                        {item.resources?.length > 0 && (
                          <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-800/80 text-xs">
                            <span className="text-slate-400 font-medium">
                              Resources:
                            </span>
                            {item.resources.map((res, rIdx) => (
                              <button
                                key={rIdx}
                                type="button"
                                onClick={() => handleOpenResource(res)}
                                className="inline-flex items-center gap-1 text-indigo-300 hover:text-indigo-200 underline"
                              >
                                {res.title}
                                <ExternalLink className="w-3 h-3" />
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* LEARNING RESOURCE READING & UNDERSTANDING TRACKER */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-bold text-white">
              Learning Resource Reading & Understanding Tracker
            </h2>
            <p className="text-sm text-slate-400 mt-1">
              Track resource opens, active reading time, completion
              confirmations, and knowledge verification quizzes.
            </p>
          </div>
        </div>

        {/* Transparency Callout */}
        {resourceDashboard?.transparency_note && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5 flex items-start gap-2.5 text-xs text-slate-300">
            <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
            <span>{resourceDashboard.transparency_note}</span>
          </div>
        )}

        {/* Resource Tracker Dashboard KPIs */}
        {resSummary && (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            {[
              { label: "Total Resources", value: resSummary.total_resources },
              { label: "Not Started", value: resSummary.not_started },
              { label: "In Progress", value: resSummary.in_progress },
              { label: "Completed / Passed", value: resSummary.completed },
              { label: "Quiz Pass Rate", value: `${resSummary.quiz_pass_rate}%` },
              {
                label: "Total Learning Time",
                value: formatDurationSeconds(resSummary.total_learning_seconds),
              },
            ].map((card, i) => (
              <div
                key={i}
                className="rounded-xl border border-slate-800 bg-slate-900 p-4"
              >
                <p className="text-[11px] uppercase tracking-wider text-slate-400">
                  {card.label}
                </p>
                <p className="text-xl font-bold text-white mt-1">
                  {card.value}
                </p>
              </div>
            ))}
          </div>
        )}

        {/* Topic-wise Learning Progress */}
        {topicProgress.length > 0 && (
          <div className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white">
              Topic-Wise Resource Progress
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {topicProgress.map((tp) => (
                <div
                  key={tp.topic}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 space-y-1.5"
                >
                  <div className="flex justify-between text-xs">
                    <span className="font-medium text-slate-200">
                      {tp.topic}
                    </span>
                    <span className="text-indigo-300 font-semibold">
                      {tp.completed_or_passed}/{tp.total} completed (
                      {tp.progress_percentage}%) •{" "}
                      {formatDurationSeconds(tp.total_time_seconds)}
                    </span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-indigo-500 transition-all"
                      style={{ width: `${tp.progress_percentage}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tracked Resource Cards by Topic */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {resources.map((item, index) => (
            <div
              key={index}
              className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4"
            >
              <div>
                <h3 className="font-semibold text-white">{item.topic}</h3>
                <p className="text-xs text-slate-400 mt-1">
                  Skill Status: {item.status.replace("_", " ")}
                </p>
              </div>

              <div className="space-y-3">
                {item.resources?.map((resource) => {
                  const resId = resource.resource_id;
                  const canComplete =
                    (resource.visit_count || 0) > 0 &&
                    resource.status !== "Completed" &&
                    resource.status !== "Quiz Passed";
                  const progressPct =
                    resource.status === "Quiz Passed"
                      ? 100
                      : resource.status === "Completed"
                      ? 80
                      : resource.status === "In Progress"
                      ? 50
                      : resource.status === "Opened"
                      ? 25
                      : 0;

                  return (
                    <div
                      key={resId || resource.url}
                      className="rounded-lg border border-slate-800 bg-slate-950/70 p-3.5 space-y-2.5"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-medium text-white">
                            {resource.title}
                          </p>
                          <p className="text-[11px] text-slate-400 mt-0.5">
                            Visits: {resource.visit_count ?? 0} • Time:{" "}
                            {formatDurationSeconds(
                              resource.total_time_seconds ?? 0
                            )}
                            {resource.latest_quiz_score != null &&
                              ` • Quiz: ${resource.latest_quiz_score}%`}
                          </p>
                        </div>

                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${resourceStatusStyle(
                            resource.status
                          )}`}
                        >
                          {resource.status || "Not Started"}
                        </span>
                      </div>

                      <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                        <div
                          className="h-full rounded-full bg-cyan-500 transition-all"
                          style={{ width: `${progressPct}%` }}
                        />
                      </div>

                      <div className="flex flex-wrap gap-2 pt-1">
                        <button
                          type="button"
                          onClick={() => handleOpenResource(resource)}
                          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
                        >
                          <Play className="w-3 h-3" />
                          Open & Study
                        </button>

                        {resId && (
                          <>
                            <button
                              type="button"
                              disabled={!canComplete}
                              onClick={() => handleMarkResourceCompleted(resId)}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-40"
                              title={
                                (resource.visit_count || 0) === 0
                                  ? "Open the resource first before marking completed"
                                  : "Confirm you finished studying this resource"
                              }
                            >
                              <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                              Mark Completed
                            </button>

                            <button
                              type="button"
                              onClick={() => handleStartQuiz(resource)}
                              className="inline-flex items-center gap-1 rounded-lg border border-cyan-700/60 bg-cyan-950/30 px-2.5 py-1.5 text-xs font-medium text-cyan-300 hover:bg-cyan-950/60"
                            >
                              <Award className="w-3 h-3" />
                              {resource.quiz_passed ? "Retake Quiz" : "Take Quiz"}
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>

              {item.semantic_tips?.length > 0 && (
                <div className="pt-2 border-t border-slate-800 space-y-1.5">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500">
                    FAISS Study Notes
                  </p>
                  {item.semantic_tips.map((tip, i) => (
                    <p key={i} className="text-xs text-slate-300">
                      • <span className="font-medium">{tip.title}:</span>{" "}
                      {tip.content}
                    </p>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* INTERVIEW QUESTIONS */}
      {focusSection !== "roadmap" && (
        <section className="bg-slate-900 border border-slate-800 rounded-xl p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-xl font-bold text-white">
                AI Interview Preparation
              </h2>
              <p className="text-sm text-slate-400 mt-1">
                Role-specific technical interview questions with answer guidance
                for {targetRole}.
              </p>
            </div>
            <button
              type="button"
              disabled={refreshingQuestions}
              onClick={handleRefreshQuestions}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-2 text-xs text-indigo-300 hover:bg-slate-800 disabled:opacity-50"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              {refreshingQuestions ? "Refreshing..." : "New Questions"}
            </button>
          </div>

          <div className="space-y-4 mt-5">
            {questions.map((item, index) => {
              const isOpen = Boolean(openExplanation[index]);
              return (
                <div
                  key={index}
                  className="bg-slate-950 border border-slate-800 rounded-lg p-5"
                >
                  <div className="flex flex-wrap justify-between gap-2">
                    <span className="text-indigo-300 text-sm font-semibold">
                      {item.topic}
                    </span>
                    <span className="text-xs text-slate-400">
                      {item.difficulty}
                    </span>
                  </div>

                  <p className="text-white mt-3 text-sm">
                    {index + 1}. {item.question}
                  </p>

                  {item.explanation && (
                    <div className="mt-3">
                      <button
                        type="button"
                        onClick={() =>
                          setOpenExplanation((prev) => ({
                            ...prev,
                            [index]: !prev[index],
                          }))
                        }
                        className="text-xs text-cyan-300 hover:underline"
                      >
                        {isOpen ? "Hide Answer Guide" : "Show Answer Guide"}
                      </button>
                      {isOpen && (
                        <p className="mt-2 rounded-lg bg-slate-900 p-3 text-xs text-slate-300 leading-relaxed">
                          {item.explanation}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* KNOWLEDGE VERIFICATION QUIZ MODAL */}
      {quizModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
          <div className="max-w-2xl w-full max-h-[90vh] overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 p-6 space-y-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-lg font-bold text-white">
                  Knowledge Verification Quiz: {quizModal.resource_title}
                </h3>
                <p className="text-xs text-slate-400 mt-1">
                  Topic: {quizModal.topic} • Passing threshold:{" "}
                  {quizModal.passing_threshold}% • Method:{" "}
                  {quizModal.generation_method}
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setQuizModal(null);
                  setQuizResult(null);
                }}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {quizResult ? (
              <div className="space-y-4">
                <div
                  className={`rounded-xl border p-4 ${
                    quizResult.passed
                      ? "border-emerald-700 bg-emerald-950/30 text-emerald-200"
                      : "border-amber-700 bg-amber-950/30 text-amber-200"
                  }`}
                >
                  <p className="text-lg font-bold">
                    Score: {quizResult.score}% ({quizResult.correct_count}/
                    {quizResult.total_questions} correct)
                  </p>
                  <p className="text-xs mt-1">{quizResult.message}</p>
                </div>

                <div className="space-y-3">
                  {(quizResult.results || []).map((r, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs space-y-1"
                    >
                      <p className="font-semibold text-white">
                        {idx + 1}. {r.question}
                      </p>
                      <p
                        className={
                          r.is_correct ? "text-emerald-300" : "text-red-300"
                        }
                      >
                        {r.is_correct ? "✓ Correct" : "✗ Incorrect"}
                      </p>
                      {r.explanation && (
                        <p className="text-slate-400">{r.explanation}</p>
                      )}
                    </div>
                  ))}
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setQuizModal(null);
                    setQuizResult(null);
                  }}
                  className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500"
                >
                  Done
                </button>
              </div>
            ) : (
              <div className="space-y-5">
                {(quizModal.questions || []).map((q, qIdx) => (
                  <div
                    key={qIdx}
                    className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-2.5"
                  >
                    <p className="text-sm font-medium text-white">
                      {qIdx + 1}. {q.question}
                    </p>
                    <div className="space-y-2">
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
                            className={`w-full text-left rounded-lg border px-3 py-2 text-xs transition ${
                              selected
                                ? "border-indigo-500 bg-indigo-950/50 text-white"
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

                <button
                  type="button"
                  disabled={quizSubmitting}
                  onClick={handleSubmitQuiz}
                  className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                >
                  {quizSubmitting ? "Grading Quiz..." : "Submit Quiz Answers"}
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* AI-VERIFIED TASK COMPLETION MODAL */}
      {verifySession && (
        <TaskVerificationModal
          session={verifySession}
          onSubmit={handleSubmitTaskVerification}
          onClose={() => {
            setVerifySession(null);
            setVerifyResult(null);
            setVerifyError("");
          }}
          submitting={verifySubmitting}
          result={verifyResult}
          history={verifyHistory}
          error={verifyError}
        />
      )}
    </div>
  );
}
