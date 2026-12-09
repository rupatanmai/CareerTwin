import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { io } from "socket.io-client";
import {
  apiClient,
  getSessionToken,
  getTabId,
  setSessionToken,
} from "./api/client.js";
import Sidebar from "./components/Sidebar.jsx";
import LoadingSpinner from "./components/LoadingSpinner.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import OnboardingPage from "./pages/OnboardingPage.jsx";
import RoutineMissionsPage from "./pages/RoutineMissionsPage.jsx";
import AssessmentPage from "./pages/AssessmentPage.jsx";
import RetentionTracker from "./pages/RetentionTracker.jsx";
import CompanionPage from "./pages/CompanionPage.jsx";
import CareerPlacementPage from "./pages/CareerPlacementPage.jsx";

const ROUTE_ACTIVITY_MAP = {
  "/": { module: "dashboard", activity: "Viewing Behaviour Hub" },
  "/routine": { module: "routine", activity: "Working on Adaptive Routine" },
  "/assessments": {
    module: "assessments",
    activity: "Taking a Practical Assessment",
  },
  "/retention": {
    module: "retention",
    activity: "Reviewing Retention Topics",
  },
  "/companion": {
    module: "companion",
    activity: "Using AI Learning Companion",
  },
  "/career": { module: "career", activity: "Working on Career Roadmap" },
  "/career/roadmap": { module: "career", activity: "Working on Career Roadmap" },
  "/setup": { module: "setup", activity: "Updating Student Setup" },
};

function RouteActivityTracker({ socketRef, socketConnected, authenticated }) {
  const location = useLocation();

  useEffect(() => {
    if (!authenticated) return;
    const mapped =
      ROUTE_ACTIVITY_MAP[location.pathname] || ROUTE_ACTIVITY_MAP["/"];
    if (socketRef.current && socketConnected) {
      socketRef.current.emit("presence:activity", {
        tab_id: getTabId(),
        module: mapped.module,
        activity: mapped.activity,
      });
    } else {
      apiClient
        .updatePresenceActivity(mapped.module, mapped.activity)
        .catch(() => {});
    }
  }, [location.pathname, socketConnected, authenticated, socketRef]);

  return null;
}

export default function App() {
  const [studentId, setStudentId] = useState(null);
  const [students, setStudents] = useState([]);
  const [apiConnected, setApiConnected] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [socketConnected, setSocketConnected] = useState(false);
  const [behaviourData, setBehaviourData] = useState(null);
  const [loading, setLoading] = useState(true);
  const socketRef = useRef(null);

  const loadAuthenticatedApp = useCallback(async (targetId) => {
    try {
      await apiClient.getHealth();
      setApiConnected(true);

      const studentsRes = await apiClient.getStudents();
      setStudents(studentsRes.students || []);

      const data = await apiClient.getBehaviourDashboard(targetId);
      setBehaviourData(data);
    } catch {
      setApiConnected(false);
    }
  }, []);

  // Verify existing session on initial boot / browser refresh
  useEffect(() => {
    let mounted = true;
    async function restoreSession() {
      const token = getSessionToken();
      if (!token) {
        if (mounted) {
          setAuthenticated(false);
          setLoading(false);
        }
        return;
      }

      try {
        const res = await apiClient.verifySession();
        if (!mounted) return;
        const sid = res.student.id;
        setStudentId(sid);
        localStorage.setItem("careertwin_student_id", String(sid));
        setAuthenticated(true);
        await loadAuthenticatedApp(sid);
      } catch {
        setSessionToken("");
        if (mounted) {
          setAuthenticated(false);
        }
      } finally {
        if (mounted) setLoading(false);
      }
    }
    restoreSession();
    return () => {
      mounted = false;
    };
  }, [loadAuthenticatedApp]);

  // Authenticated Socket.IO connection + heartbeat + beacon offline on tab close
  useEffect(() => {
    if (!authenticated || !studentId) return;
    const token = getSessionToken();
    if (!token) return;

    const socket = io(apiClient.socketOrigin, {
      auth: { token, tab_id: getTabId() },
      transports: ["websocket", "polling"],
      reconnection: true,
      reconnectionDelay: 3000,
      reconnectionDelayMax: 15000,
      reconnectionAttempts: 5,
      timeout: 10000,
    });
    socketRef.current = socket;

    socket.on("connect", () => setSocketConnected(true));
    socket.on("disconnect", () => setSocketConnected(false));

    const heartbeatTimer = setInterval(() => {
      if (socket.connected) {
        socket.emit("presence:heartbeat", { tab_id: getTabId() });
      } else {
        apiClient.sendPresenceHeartbeat().catch(() => {});
      }
    }, 25000);

    const handleUnload = () => {
      apiClient.sendOfflineBeacon();
    };
    window.addEventListener("pagehide", handleUnload);
    window.addEventListener("beforeunload", handleUnload);

    return () => {
      clearInterval(heartbeatTimer);
      window.removeEventListener("pagehide", handleUnload);
      window.removeEventListener("beforeunload", handleUnload);
      socket.disconnect();
      socketRef.current = null;
      setSocketConnected(false);
    };
  }, [authenticated, studentId]);

  async function handleAuthenticated(student) {
    const sid = student.id;
    setStudentId(sid);
    localStorage.setItem("careertwin_student_id", String(sid));
    setAuthenticated(true);
    setLoading(true);
    await loadAuthenticatedApp(sid);
    setLoading(false);
  }

  async function handleSelectStudent(newId) {
    try {
      const res = await apiClient.createSession({ student_id: newId });
      await handleAuthenticated(res.student);
    } catch {
      // Ignore
    }
  }

  async function handleLogout() {
    if (socketRef.current) {
      socketRef.current.disconnect();
      socketRef.current = null;
    }
    await apiClient.logoutSession(true);
    setAuthenticated(false);
    setStudentId(null);
    setBehaviourData(null);
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center">
        <LoadingSpinner label="Loading CareerTwin..." />
      </div>
    );
  }

  if (!authenticated || !studentId) {
    return (
      <BrowserRouter>
        <Routes>
          <Route
            path="*"
            element={<LoginPage onAuthenticated={handleAuthenticated} />}
          />
        </Routes>
      </BrowserRouter>
    );
  }

  const activeStudent =
    behaviourData?.central_behaviour_profile?.student ||
    students.find((s) => s.id === studentId) ||
    null;

  return (
    <BrowserRouter>
      <RouteActivityTracker
        socketRef={socketRef}
        socketConnected={socketConnected}
        authenticated={authenticated}
      />
      <div className="min-h-screen flex bg-slate-950 text-slate-100">
        <Sidebar
          apiConnected={apiConnected}
          activeStudent={activeStudent}
          onLogout={handleLogout}
        />
        <main className="flex-1 pt-20 md:pt-8 p-5 md:p-8 overflow-y-auto">
          <Routes>
            <Route
              path="/"
              element={
                <DashboardPage
                  studentId={studentId}
                  behaviourData={behaviourData}
                  onRefresh={() => loadAuthenticatedApp(studentId)}
                />
              }
            />
            <Route
              path="/routine"
              element={
                <RoutineMissionsPage
                  studentId={studentId}
                  onDataUpdated={() => loadAuthenticatedApp(studentId)}
                />
              }
            />
            <Route
              path="/assessments"
              element={
                <AssessmentPage
                  studentId={studentId}
                  onDataUpdated={() => loadAuthenticatedApp(studentId)}
                />
              }
            />
            <Route
              path="/retention"
              element={
                <RetentionTracker
                  studentId={studentId}
                  onDataUpdated={() => loadAuthenticatedApp(studentId)}
                />
              }
            />
            <Route
              path="/companion"
              element={
                <CompanionPage
                  studentId={studentId}
                  activeStudent={activeStudent}
                />
              }
            />
            <Route
              path="/career"
              element={<CareerPlacementPage studentId={studentId} />}
            />
            <Route
              path="/career/roadmap"
              element={
                <CareerPlacementPage
                  studentId={studentId}
                  focusSection="roadmap"
                />
              }
            />
            <Route
              path="/setup"
              element={
                <OnboardingPage
                  studentId={studentId}
                  students={students}
                  activeStudent={activeStudent}
                  onSelectStudent={handleSelectStudent}
                  onProfileSaved={(savedId) => loadAuthenticatedApp(savedId)}
                />
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
