import React, { useState } from "react";
import { Brain, LogIn, UserPlus } from "lucide-react";
import { apiClient } from "../api/client.js";
import LiveUsersPreview from "../components/LiveUsersPreview.jsx";

const TARGET_ROLES = [
  "Full Stack Developer",
  "Backend Python Engineer",
  "AI Application Developer",
];

const EXPERIENCE_LEVELS = ["Beginner", "Intermediate", "Advanced"];

export default function LoginPage({ onAuthenticated }) {
  const [tab, setTab] = useState("login");
  const [email, setEmail] = useState(
    () => localStorage.getItem("careertwin_last_email") || ""
  );
  const [signupForm, setSignupForm] = useState({
    name: "",
    email: "",
    target_role: "Full Stack Developer",
    experience_level: "Beginner",
    daily_study_minutes: 60,
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleLoginSubmit(e) {
    e.preventDefault();
    setError("");
    const cleanedEmail = email.trim().toLowerCase();
    if (!cleanedEmail || !cleanedEmail.includes("@")) {
      setError("Please enter your registered email address.");
      return;
    }

    try {
      setSubmitting(true);
      const res = await apiClient.createSession({ email: cleanedEmail });
      localStorage.setItem("careertwin_last_email", cleanedEmail);
      onAuthenticated(res.student);
    } catch (err) {
      setError(
        err.message ||
          "No student account found with this email. Switch to Create Student Account to register."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSignupSubmit(e) {
    e.preventDefault();
    setError("");
    if (signupForm.name.trim().length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }
    const cleanedEmail = signupForm.email.trim().toLowerCase();
    if (!cleanedEmail || !cleanedEmail.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }

    try {
      setSubmitting(true);
      const res = await apiClient.saveOnboarding({
        ...signupForm,
        name: signupForm.name.trim(),
        email: cleanedEmail,
        daily_study_minutes: Number(signupForm.daily_study_minutes) || 60,
      });
      localStorage.setItem("careertwin_last_email", cleanedEmail);
      onAuthenticated(res.student);
    } catch (err) {
      setError(err.message || "Unable to create student account.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col items-center justify-center p-5 md:p-8">
      <div className="w-full max-w-lg space-y-6">
        {/* LIVE USERS COUNT AT THE VERY TOP */}
        <LiveUsersPreview />

        {/* CAREERTWIN LOGO & TITLE */}
        <div className="flex flex-col items-center text-center space-y-2">
          <div className="h-12 w-12 rounded-xl bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
            <Brain className="w-7 h-7" />
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            CareerTwin
          </h1>
          <p className="text-xs text-slate-400">
            Agentic AI Adaptive Learning & Placement Platform
          </p>
        </div>

        {/* SIGN IN / CREATE STUDENT ACCOUNT CARD */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/85 p-6 md:p-7 space-y-5 shadow-xl">
          <div className="grid grid-cols-2 gap-2 border-b border-slate-800 pb-4">
            <button
              type="button"
              onClick={() => {
                setTab("login");
                setError("");
              }}
              className={`inline-flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                tab === "login"
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-700 text-slate-300 hover:bg-slate-800"
              }`}
            >
              <LogIn className="w-4 h-4" />
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setTab("signup");
                setError("");
              }}
              className={`inline-flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                tab === "signup"
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-700 text-slate-300 hover:bg-slate-800"
              }`}
            >
              <UserPlus className="w-4 h-4" />
              Create Student Account
            </button>
          </div>

          {error && (
            <div className="rounded-lg border border-red-800 bg-red-950/40 p-3 text-xs text-red-300">
              {error}
            </div>
          )}

          {tab === "login" ? (
            <form onSubmit={handleLoginSubmit} className="space-y-4">
              <div>
                <h2 className="text-lg font-semibold text-white">
                  Sign In
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Enter your student email to continue learning.
                </p>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Student Email
                </label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your registered email"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-white outline-none focus:border-indigo-500"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
              >
                {submitting ? "Signing In..." : "Sign In to CareerTwin"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleSignupSubmit} className="space-y-4">
              <div>
                <h2 className="text-lg font-semibold text-white">
                  Create Student Account
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Set up your personalized learning profile.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">
                    Full Name *
                  </label>
                  <input
                    type="text"
                    value={signupForm.name}
                    onChange={(e) =>
                      setSignupForm({ ...signupForm, name: e.target.value })
                    }
                    placeholder="e.g. Tejaswini"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white outline-none focus:border-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">
                    Email Address *
                  </label>
                  <input
                    type="email"
                    value={signupForm.email}
                    onChange={(e) =>
                      setSignupForm({ ...signupForm, email: e.target.value })
                    }
                    placeholder="you@example.com"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white outline-none focus:border-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">
                    Target Role
                  </label>
                  <select
                    value={signupForm.target_role}
                    onChange={(e) =>
                      setSignupForm({
                        ...signupForm,
                        target_role: e.target.value,
                      })
                    }
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-indigo-500"
                  >
                    {TARGET_ROLES.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">
                    Experience Level
                  </label>
                  <select
                    value={signupForm.experience_level}
                    onChange={(e) =>
                      setSignupForm({
                        ...signupForm,
                        experience_level: e.target.value,
                      })
                    }
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-indigo-500"
                  >
                    {EXPERIENCE_LEVELS.map((lvl) => (
                      <option key={lvl} value={lvl}>
                        {lvl}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Daily Study Goal (minutes)
                </label>
                <input
                  type="number"
                  min={10}
                  max={720}
                  value={signupForm.daily_study_minutes}
                  onChange={(e) =>
                    setSignupForm({
                      ...signupForm,
                      daily_study_minutes: e.target.value,
                    })
                  }
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white outline-none focus:border-indigo-500"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
              >
                {submitting ? "Creating Account..." : "Create Account & Start"}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
