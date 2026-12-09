/**
 * CareerTwin - Central API Client
 * Handles communication between React frontend and Flask backend,
 * including signed session tokens and per-tab identifiers.
 */

function normalizeApiBaseUrl(rawUrl) {
  const trimmed = String(rawUrl || "").trim().replace(/\/+$/, "");
  if (!trimmed) return "http://localhost:5000/api";
  return trimmed.endsWith("/api") ? trimmed : `${trimmed}/api`;
}

const API_BASE_URL = normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL);
const SOCKET_ORIGIN = API_BASE_URL.replace(/\/api$/, "");

const TOKEN_STORAGE_KEY = "careertwin_session_token";
const TAB_STORAGE_KEY = "careertwin_tab_id";

export function getTabId() {
  let tabId = sessionStorage.getItem(TAB_STORAGE_KEY);
  if (!tabId) {
    tabId =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `tab_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    sessionStorage.setItem(TAB_STORAGE_KEY, tabId);
  }
  return tabId;
}

export function getSessionToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || "";
}

export function setSessionToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request(endpoint, options = {}) {
  const token = getSessionToken();
  const { timeoutMs = 25000, headers: customHeaders, ...fetchOptions } = options;
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer = controller && timeoutMs > 0
    ? setTimeout(() => controller.abort(), timeoutMs)
    : null;

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...fetchOptions,
      signal: controller ? controller.signal : undefined,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(customHeaders || {}),
      },
    });
  } catch (err) {
    if (err && err.name === "AbortError") {
      throw new Error(
        "Request timed out waiting for the backend server. Please retry in a few seconds."
      );
    }
    throw err;
  } finally {
    if (timer) clearTimeout(timer);
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));

    throw new Error(
      errorData.message ||
        errorData.error ||
        `Request failed (${response.status})`
    );
  }

  return response.json();
}

export const apiClient = {
  baseUrl: API_BASE_URL,
  socketOrigin: SOCKET_ORIGIN,

  // HEALTH CHECK
  getHealth: () => request("/health"),

  // STUDENT SETUP, SESSION AUTH & PROFILE MANAGEMENT
  getStudents: () => request("/auth/students"),

  getStudent: (studentId) => request(`/auth/students/${studentId}`),

  createSession: async (payload) => {
    const res = await request("/auth/session", {
      method: "POST",
      body: JSON.stringify({ ...payload, tab_id: getTabId() }),
    });
    if (res.token) setSessionToken(res.token);
    return res;
  },

  verifySession: () => request("/auth/verify"),

  logoutSession: async (allTabs = true) => {
    try {
      await request("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ tab_id: getTabId(), all_tabs: allTabs }),
      });
    } finally {
      setSessionToken("");
    }
  },

  updateStudent: async (studentId, payload) => {
    const res = await request(`/auth/students/${studentId}`, {
      method: "PUT",
      body: JSON.stringify({ ...payload, tab_id: getTabId() }),
    });
    if (res.token) setSessionToken(res.token);
    return res;
  },

  saveOnboarding: async (payload) => {
    const res = await request("/auth/onboarding", {
      method: "POST",
      body: JSON.stringify({ ...payload, tab_id: getTabId() }),
    });
    if (res.token) setSessionToken(res.token);
    return res;
  },

  // LEARNER BEHAVIOUR ANALYSIS (CENTRAL)
  getBehaviourDashboard: (studentId) => request(`/behaviour/${studentId}`),

  // ADAPTIVE LEARNING ROUTINE
  getRoutine: (studentId) => request(`/learning/routine/${studentId}`),

  generateRoutine: (studentId) =>
    request(`/learning/routine/${studentId}/generate`, {
      method: "POST",
    }),

  completeRoutineTask: (studentId, taskId) =>
    request(`/learning/routine/${studentId}/complete/${taskId}`, {
      method: "POST",
    }),

  // DAILY MISSION & MOTIVATION SYSTEM
  getMissions: (studentId) => request(`/learning/missions/${studentId}`),

  completeMission: (studentId, missionId) =>
    request(`/learning/missions/${studentId}/complete/${missionId}`, {
      method: "POST",
    }),

  // SMART STUDY CONSISTENCY MONITOR
  getConsistency: (studentId) => request(`/learning/consistency/${studentId}`),

  logStudySession: (studentId, payload) =>
    request(`/learning/consistency/${studentId}/log`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // KNOWLEDGE RETENTION TRACKER
  getRetention: (studentId) => request(`/learning/retention/${studentId}`),

  reviewRetention: (studentId, retentionId) =>
    request(`/learning/retention/${studentId}/review/${retentionId}`, {
      method: "POST",
    }),

  // PRACTICAL SKILL ASSESSMENT
  getAssessments: () => request("/assessments/"),

  getAssessmentAttempts: (studentId) =>
    request(`/assessments/attempts/${studentId}`),

  submitAssessment: (assessmentId, payload) =>
    request(`/assessments/${assessmentId}/submit`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // SMART WEAKNESS DETECTOR
  getWeaknesses: (studentId) =>
    request(`/assessments/weaknesses/${studentId}`),

  // AI LEARNING COMPANION
  getCompanionStatus: () => request("/companion/status"),

  getCompanionHistory: (studentId) =>
    request(`/companion/history/${studentId}`),

  sendCompanionMessage: (studentId, message) =>
    request(`/companion/chat/${studentId}`, {
      method: "POST",
      body: JSON.stringify({ message }),
    }),

  // CAREER & PLACEMENT ASSISTANT
  getCareerOverview: (studentId) => request(`/career/overview/${studentId}`),

  getCareerSkillGaps: (studentId, role = "") =>
    request(
      `/career/skill-gaps/${studentId}${
        role ? `?role=${encodeURIComponent(role)}` : ""
      }`
    ),

  getCareerRoadmap: (studentId, role = "") =>
    request(
      `/career/roadmap/${studentId}${
        role ? `?role=${encodeURIComponent(role)}` : ""
      }`
    ),

  generateCareerRoadmap: (studentId, role = "", force = false) =>
    request(`/career/roadmap/${studentId}/generate`, {
      method: "POST",
      body: JSON.stringify({ ...(role ? { role } : {}), force }),
    }),

  startTaskVerification: (studentId, taskIndex, role = "") =>
    request(`/career/roadmap/${studentId}/tasks/${taskIndex}/verify/start`, {
      method: "POST",
      body: JSON.stringify(role ? { role } : {}),
    }),

  submitTaskVerification: (studentId, taskIndex, payload) =>
    request(`/career/roadmap/${studentId}/tasks/${taskIndex}/verify/submit`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getTaskVerificationSubmissions: (studentId, taskIndex, role = "") =>
    request(
      `/career/roadmap/${studentId}/tasks/${taskIndex}/submissions${
        role ? `?role=${encodeURIComponent(role)}` : ""
      }`
    ),

  getCareerResources: (studentId, role = "") =>
    request(
      `/career/resources/${studentId}${
        role ? `?role=${encodeURIComponent(role)}` : ""
      }`
    ),

  openLearningResource: (studentId, resourceId) =>
    request(`/career/resources/${studentId}/open`, {
      method: "POST",
      body: JSON.stringify({ resource_id: resourceId, tab_id: getTabId() }),
    }),

  pingLearningSession: (studentId, resourceId, sessionId, isTabVisible = true) =>
    request(`/career/resources/${studentId}/session/ping`, {
      method: "POST",
      body: JSON.stringify({
        resource_id: resourceId,
        session_id: sessionId,
        tab_id: getTabId(),
        is_tab_visible: isTabVisible,
      }),
    }),

  closeLearningSession: (studentId, resourceId, sessionId, isTabVisible = true) =>
    request(`/career/resources/${studentId}/session/close`, {
      method: "POST",
      body: JSON.stringify({
        resource_id: resourceId,
        session_id: sessionId,
        tab_id: getTabId(),
        is_tab_visible: isTabVisible,
      }),
    }),

  completeLearningResource: (studentId, resourceId) =>
    request(`/career/resources/${studentId}/complete`, {
      method: "POST",
      body: JSON.stringify({ resource_id: resourceId }),
    }),

  startResourceQuiz: (studentId, resourceId) =>
    request(`/career/resources/${studentId}/quiz/start`, {
      method: "POST",
      body: JSON.stringify({ resource_id: resourceId }),
    }),

  submitResourceQuiz: (studentId, resourceId, quizId, answers) =>
    request(`/career/resources/${studentId}/quiz/submit`, {
      method: "POST",
      body: JSON.stringify({
        resource_id: resourceId,
        quiz_id: quizId,
        answers,
      }),
    }),

  getInterviewQuestions: (studentId, role = "") =>
    request(
      `/career/interview-questions/${studentId}${
        role ? `?role=${encodeURIComponent(role)}` : ""
      }`
    ),

  // LIVE USERS PRESENCE & ACTIVITY TRACKING
  getPublicLiveUsers: (timeoutMs = 10000) =>
    request("/presence/public", { timeoutMs }),

  getLiveUsers: () => request("/presence/live"),

  sendPresenceHeartbeat: (module, activity) =>
    request("/presence/heartbeat", {
      method: "POST",
      body: JSON.stringify({ tab_id: getTabId(), module, activity }),
    }),

  updatePresenceActivity: (module, activity) =>
    request("/presence/activity", {
      method: "POST",
      body: JSON.stringify({ tab_id: getTabId(), module, activity }),
    }),

  markPresenceOffline: (allTabs = false) =>
    request("/presence/offline", {
      method: "POST",
      body: JSON.stringify({ tab_id: getTabId(), all_tabs: allTabs }),
    }),

  sendOfflineBeacon: () => {
    const token = getSessionToken();
    if (!token || typeof navigator === "undefined" || !navigator.sendBeacon) {
      return;
    }
    const payload = JSON.stringify({ token, tab_id: getTabId() });
    const blob = new Blob([payload], { type: "application/json" });
    navigator.sendBeacon(`${API_BASE_URL}/presence/offline`, blob);
  },

  getPresencePrivacy: () => request("/presence/privacy"),

  updatePresencePrivacy: (payload) =>
    request("/presence/privacy", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
};
