import React, { useEffect, useState } from "react";
import { UserCheck, UserPlus, Save, Shield, Eye, EyeOff, Activity } from "lucide-react";
import { apiClient } from "../api/client.js";

const TARGET_ROLES = [
  "Full Stack Developer",
  "Backend Python Engineer",
  "AI Application Developer",
];

const EXPERIENCE_LEVELS = ["Beginner", "Intermediate", "Advanced"];

const LEARNING_PREFERENCES = [
  "Hands-on Practice",
  "Visual & Conceptual",
  "Project-Based Learning",
  "Structured Daily Revision",
];

export default function OnboardingPage({
  studentId,
  students = [],
  activeStudent,
  onSelectStudent,
  onProfileSaved,
}) {
  const [mode, setMode] = useState("edit");
  const [form, setForm] = useState({
    name: "",
    email: "",
    target_role: "Full Stack Developer",
    experience_level: "Beginner",
    daily_study_minutes: 60,
    academic_details: "",
    technical_skills: "",
    learning_preferences: "Hands-on Practice",
    career_interests: "",
  });
  const [saving, setSaving] = useState(false);
  const [privacy, setPrivacy] = useState({
    show_online_status: true,
    show_current_activity: true,
  });
  const [savingPrivacy, setSavingPrivacy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    apiClient
      .getPresencePrivacy()
      .then((res) => {
        setPrivacy({
          show_online_status: Boolean(res.show_online_status),
          show_current_activity: Boolean(res.show_current_activity),
        });
      })
      .catch(() => {});
  }, [studentId]);

  async function handleTogglePrivacy(field) {
    if (savingPrivacy) return;
    const payload = {
      show_online_status:
        field === "show_online_status"
          ? !privacy.show_online_status
          : privacy.show_online_status,
      show_current_activity:
        field === "show_current_activity"
          ? !privacy.show_current_activity
          : privacy.show_current_activity,
    };
    try {
      setSavingPrivacy(true);
      setError("");
      const res = await apiClient.updatePresencePrivacy(payload);
      setPrivacy({
        show_online_status: Boolean(res.show_online_status),
        show_current_activity: Boolean(res.show_current_activity),
      });
      setSuccess("Community presence privacy settings updated.");
    } catch (err) {
      setError(err.message || "Unable to update privacy settings.");
    } finally {
      setSavingPrivacy(false);
    }
  }

  useEffect(() => {
    if (mode === "edit" && activeStudent) {
      setForm({
        name: activeStudent.name || "",
        email: activeStudent.email || "",
        target_role: activeStudent.target_role || "Full Stack Developer",
        experience_level: activeStudent.experience_level || "Beginner",
        daily_study_minutes: activeStudent.daily_study_minutes ?? 60,
        academic_details: activeStudent.academic_details || "",
        technical_skills: Array.isArray(activeStudent.technical_skills)
          ? activeStudent.technical_skills.join(", ")
          : "",
        learning_preferences:
          activeStudent.learning_preferences || "Hands-on Practice",
        career_interests: activeStudent.career_interests || "",
      });
    } else if (mode === "create") {
      setForm({
        name: "",
        email: "",
        target_role: "Full Stack Developer",
        experience_level: "Beginner",
        daily_study_minutes: 60,
        academic_details: "",
        technical_skills: "",
        learning_preferences: "Hands-on Practice",
        career_interests: "",
      });
    }
  }, [mode, activeStudent]);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");

    if (!form.name.trim() || form.name.trim().length < 2) {
      setError("Please enter a name with at least 2 characters.");
      return;
    }
    if (!form.email.trim() || !form.email.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }
    const mins = Number(form.daily_study_minutes);
    if (!Number.isFinite(mins) || mins < 10 || mins > 720) {
      setError("Daily study minutes must be between 10 and 720.");
      return;
    }

    const payload = {
      ...form,
      name: form.name.trim(),
      email: form.email.trim().toLowerCase(),
      daily_study_minutes: Math.round(mins),
      technical_skills: form.technical_skills
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    };

    try {
      setSaving(true);
      let res;
      if (mode === "edit" && studentId) {
        res = await apiClient.updateStudent(studentId, payload);
      } else {
        res = await apiClient.saveOnboarding(payload);
      }
      setSuccess(res.message || "Student profile saved successfully.");
      if (res.student?.id && onProfileSaved) {
        onProfileSaved(res.student.id);
      }
      setMode("edit");
    } catch (err) {
      setError(err.message || "Unable to save student profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">
            Student Setup & Profile Management
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Personalize your academic background, technical skills, learning
            preferences, and target career role across all CareerTwin modules.
          </p>
        </div>

        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => {
              setMode("edit");
              setError("");
              setSuccess("");
            }}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              mode === "edit"
                ? "bg-indigo-600 text-white"
                : "border border-slate-700 text-slate-300 hover:bg-slate-800"
            }`}
          >
            <UserCheck className="w-4 h-4" />
            Edit Active Profile
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("create");
              setError("");
              setSuccess("");
            }}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              mode === "create"
                ? "bg-indigo-600 text-white"
                : "border border-slate-700 text-slate-300 hover:bg-slate-800"
            }`}
          >
            <UserPlus className="w-4 h-4" />
            New Student
          </button>
        </div>
      </div>

      {/* Switch Active Student */}
      {students.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
            Registered Student Profiles ({students.length})
          </p>
          <div className="flex flex-wrap gap-2">
            {students.map((stu) => {
              const isSelected = stu.id === studentId;
              return (
                <button
                  key={stu.id}
                  type="button"
                  onClick={() => {
                    onSelectStudent(stu.id);
                    setMode("edit");
                    setSuccess("");
                    setError("");
                  }}
                  className={`rounded-lg border px-3 py-2 text-left text-xs transition ${
                    isSelected
                      ? "border-indigo-500 bg-indigo-950/60 text-white"
                      : "border-slate-800 bg-slate-950/60 text-slate-300 hover:border-slate-700"
                  }`}
                >
                  <p className="font-semibold">{stu.name}</p>
                  <p className="text-[11px] text-slate-400">
                    {stu.target_role} • {stu.xp} XP
                  </p>
                </button>
              );
            })}
          </div>
        </div>
      )}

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

      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-5"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Full Name *
            </label>
            <input
              type="text"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g. Alex Learner"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Email Address *
            </label>
            <input
              type="email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="alex@example.com"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Target Career Role
            </label>
            <select
              value={form.target_role}
              onChange={(e) => setForm({ ...form, target_role: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
            >
              {TARGET_ROLES.map((role) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Experience Level
            </label>
            <select
              value={form.experience_level}
              onChange={(e) =>
                setForm({ ...form, experience_level: e.target.value })
              }
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
            >
              {EXPERIENCE_LEVELS.map((lvl) => (
                <option key={lvl} value={lvl}>
                  {lvl}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Daily Study Goal (minutes)
            </label>
            <input
              type="number"
              min={10}
              max={720}
              value={form.daily_study_minutes}
              onChange={(e) =>
                setForm({ ...form, daily_study_minutes: e.target.value })
              }
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Learning Preference
            </label>
            <select
              value={form.learning_preferences}
              onChange={(e) =>
                setForm({ ...form, learning_preferences: e.target.value })
              }
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
            >
              {LEARNING_PREFERENCES.map((pref) => (
                <option key={pref} value={pref}>
                  {pref}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">
            Academic Details
          </label>
          <input
            type="text"
            value={form.academic_details}
            onChange={(e) =>
              setForm({ ...form, academic_details: e.target.value })
            }
            placeholder="e.g. B.Tech Computer Science, 3rd Year"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">
            Technical Skills (comma-separated)
          </label>
          <input
            type="text"
            value={form.technical_skills}
            onChange={(e) =>
              setForm({ ...form, technical_skills: e.target.value })
            }
            placeholder="e.g. Python, HTML, CSS, SQL, React"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">
            Career Interests
          </label>
          <textarea
            rows={2}
            value={form.career_interests}
            onChange={(e) =>
              setForm({ ...form, career_interests: e.target.value })
            }
            placeholder="e.g. Building scalable web products and AI-assisted developer tools"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
        >
          <Save className="w-4 h-4" />
          {saving
            ? "Saving Profile..."
            : mode === "edit"
            ? "Save Profile Changes"
            : "Create Student Profile"}
        </button>
      </form>

      {/* Live Community Presence Privacy Controls */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-3">
        <div className="flex items-center gap-2">
          <Shield className="w-4 h-4 text-indigo-400" />
          <h3 className="text-sm font-semibold text-white">
            Community Presence Privacy Settings
          </h3>
        </div>
        <p className="text-xs text-slate-400">
          Control whether your online status and current learning activity
          appear in the public Live Learning Community section on the Login Page.
        </p>
        <div className="flex flex-wrap gap-3 pt-1">
          <button
            type="button"
            disabled={savingPrivacy}
            onClick={() => handleTogglePrivacy("show_online_status")}
            className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-medium transition ${
              privacy.show_online_status
                ? "border-emerald-700/60 bg-emerald-950/30 text-emerald-300"
                : "border-slate-700 bg-slate-950 text-slate-300"
            }`}
          >
            {privacy.show_online_status ? (
              <Eye className="w-4 h-4" />
            ) : (
              <EyeOff className="w-4 h-4" />
            )}
            Online Status:{" "}
            {privacy.show_online_status ? "Visible" : "Hidden"}
          </button>

          <button
            type="button"
            disabled={savingPrivacy}
            onClick={() => handleTogglePrivacy("show_current_activity")}
            className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-medium transition ${
              privacy.show_current_activity
                ? "border-indigo-700/60 bg-indigo-950/30 text-indigo-300"
                : "border-slate-700 bg-slate-950 text-slate-300"
            }`}
          >
            <Activity className="w-4 h-4" />
            Current Activity:{" "}
            {privacy.show_current_activity ? "Shared" : "Private"}
          </button>
        </div>
      </div>
    </div>
  );
}
